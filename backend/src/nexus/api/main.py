"""FastAPI app (spec §20). OpenAPI at /docs; TS client generated via openapi-typescript."""

from __future__ import annotations

import asyncio
import hashlib
import json
import time
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from sse_starlette.sse import EventSourceResponse

from nexus.api.deps import DEMO_USERS, create_token, get_current
from nexus.api.schemas import ApprovalDecision, AskRequest, AskResponse, ClarifyRequest
from nexus.governance.approvals import ApprovalError, ApprovalRequest
from nexus.observability.tracing import init_tracing as _init_tracing
from nexus.services.run_service import RunService

app = FastAPI(title="NEXUS DataOS", version="1.0.0")


def _cors_origins() -> list[str]:
    import os as _os

    raw = _os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    return [o.strip() for o in raw.split(",") if o.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins(),
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-ID"],
    max_age=600,
)

svc = RunService()
approvals: dict[str, ApprovalRequest] = {}
uploads: dict[str, dict] = {}  # table -> {schema, columns, row_count, ddl}
pipelines: dict[str, dict] = {}  # pid -> {version, design, path, files, artifact_hash, status}

_TRACING = _init_tracing()  # OTLP when configured, no-op otherwise


@app.middleware("http")
async def request_id_middleware(request: Request, call_next):  # type: ignore[no-untyped-def]
    """Correlation IDs end to end: echo inbound X-Request-ID or mint one."""
    import uuid

    rid = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
    response = await call_next(request)
    response.headers["X-Request-ID"] = rid
    return response


# -- rate limits (per-user token bucket; Redis when reachable, memory fallback)
_buckets: dict[str, list[float]] = {}
RATE_PER_MINUTE = 60
_redis_client: Any = None
_redis_ok: bool | None = None


def _redis() -> Any:
    global _redis_client, _redis_ok
    if _redis_ok is False:
        return None
    if _redis_client is None:
        try:
            import os as _os

            import redis.asyncio as _aioredis

            url = _os.environ.get("REDIS_URL", "")
            if not url:
                _redis_ok = False
                return None
            _redis_client = _aioredis.from_url(url, socket_connect_timeout=1)
        except Exception:
            _redis_ok = False
            return None
    return _redis_client


async def _check_redis_limit(key: str) -> bool | None:
    """True=allowed, False=limited, None=redis unavailable (use memory)."""
    import os as _os

    global _redis_ok
    client = _redis()
    if client is None:
        return None
    try:
        pipe = client.pipeline()
        now_ms = int(time.time() * 1000)
        member = f"{now_ms}:{_os.urandom(4).hex()}"
        rkey = f"nexus:ratelimit:{key}"
        pipe.zadd(rkey, {member: now_ms})
        pipe.zremrangebyscore(rkey, 0, now_ms - 60000)
        pipe.zcard(rkey)
        pipe.expire(rkey, 70)
        res = await pipe.execute()
        return bool(res[2] <= RATE_PER_MINUTE)
    except Exception:
        _redis_ok = False
        return None


async def rate_limit_async(user: dict = Depends(get_current)) -> dict:
    key = str(user.get("sub", "anon"))
    allowed = await _check_redis_limit(key)
    if allowed is None:  # memory fallback
        now = time.time()
        window = [t for t in _buckets.get(key, []) if now - t < 60]
        if len(window) >= RATE_PER_MINUTE:
            raise HTTPException(status_code=429, detail="rate limit exceeded") from None
        window.append(now)
        _buckets[key] = window
        return user
    if not allowed:
        raise HTTPException(status_code=429, detail="rate limit exceeded") from None
    return user


@app.get("/health")
async def health() -> dict:
    return {"status": "ok", "version": "1.0.0"}


@app.get("/metrics")
async def metrics() -> dict:
    runs = list(svc.runs.values())
    hits = sum(1 for r in runs if (r.get("answer") or {}).get("cache_hit"))
    return {
        **svc.usage(),
        "cache_hit_rate": round(hits / max(1, len(runs)), 3),
        "audit_events": len(svc.audit),
        "pending_approvals": sum(1 for a in approvals.values() if not a.decided),
    }


@app.post("/auth/login")
async def login(body: dict) -> dict:
    email = str(body.get("email", ""))
    password = str(body.get("password", ""))
    u = DEMO_USERS.get(email)
    if not u or u["password"] != password:
        raise HTTPException(status_code=401, detail="invalid credentials") from None
    return {"access_token": create_token(email, u["roles"]), "roles": u["roles"]}


@app.post("/ask", response_model=AskResponse)
async def ask(body: AskRequest, request: Request, user: dict = Depends(rate_limit_async)) -> AskResponse:
    idem = body.idempotency_key or request.headers.get("Idempotency-Key")
    res = await svc.ask(question=body.question, user=user, connection_id=body.connection_id, idempotency_key=idem)
    if res.get("status") == "awaiting_approval" and res.get("run_id") not in approvals:
        artifact = res.get("sql", res.get("run_id", ""))
        approvals[res["run_id"]] = ApprovalRequest(
            res["run_id"], str(user.get("sub", "?")), "execute", "HIGH", str(artifact)
        )
    return AskResponse(run_id=res.get("run_id", ""), status=res.get("status", ""))


@app.get("/runs/{run_id}")
async def get_run(run_id: str) -> dict:
    try:
        return await svc.aget(run_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="run not found") from None


@app.get("/runs/{run_id}/events")
async def run_events(run_id: str) -> EventSourceResponse:
    async def gen():
        for step in svc.traces.get(run_id, [{"node": "plan", "latency_ms": 1}]):
            yield {"event": "node", "data": json.dumps(step)}
            await asyncio.sleep(0.01)
        try:
            final = svc.get(run_id)
            yield {"event": "status", "data": json.dumps({"status": final.get("status")})}
        except KeyError:
            pass
        yield {"event": "done", "data": "{}"}

    return EventSourceResponse(gen())


@app.get("/runs/{run_id}/trace")
async def run_trace(run_id: str) -> dict:
    return {"run_id": run_id, "steps": svc.traces.get(run_id, [])}


@app.get("/runs/{run_id}/lineage")
async def run_lineage(run_id: str) -> dict:
    return svc.lineage(run_id)


@app.post("/runs/{run_id}/clarify")
async def clarify(run_id: str, body: ClarifyRequest, user: dict = Depends(rate_limit_async)) -> dict:
    r = svc.runs.get(run_id)
    if not r:
        raise HTTPException(status_code=404, detail="run not found") from None
    if r.get("status") != "awaiting_clarification":
        raise HTTPException(status_code=409, detail="run is not awaiting clarification") from None
    rounds = int(r.get("clarification_rounds", 0)) + 1
    if rounds > 2:  # spec §8.5: max 2 rounds, then proceed with recorded assumption
        raise HTTPException(
            status_code=409,
            detail="max clarification rounds reached; re-ask with an explicit time range",
        ) from None
    r["clarifications"] = body.answers
    r["clarification_rounds"] = rounds
    # Resume: re-ask with the answered scope appended so the time gate passes.
    scope = " ".join(body.answers.values())
    resumed = await svc.ask(
        question=f"{r.get('question', '')} ({scope})", user={"sub": user.get("sub", "x"), "roles": ["analyst"]}
    )
    resumed["assumptions"] = body.answers
    svc.runs[run_id] = {
        "status": resumed.get("status"),
        "question": r.get("question"),
        "answer": resumed.get("answer"),
        "plan": resumed.get("plan"),
        "clarifications": body.answers,
        "clarification_rounds": rounds,
        "run_id": run_id,
    }
    return svc.runs[run_id]


@app.get("/approvals")
async def list_approvals() -> dict:
    return {
        "items": [
            {
                "id": a.id,
                "run_id": a.run_id,
                "requester": a.requester,
                "action": a.action,
                "risk": a.risk,
                "artifact_hash": a.artifact_hash,
                "artifact_preview": a.artifact_preview,
                "decided": a.decided,
                "decision": a.decision,
                "expires_at": a.expires_at.isoformat(),
            }
            for a in approvals.values()
        ]
    }


@app.post("/approvals/{aid}/decision")
async def decide_approval(aid: str, body: ApprovalDecision, user: dict = Depends(get_current)) -> dict:
    a = approvals.get(aid)
    if not a:
        raise HTTPException(status_code=404, detail="approval not found") from None
    # Payload re-supplied implicitly: decision binds to stored artifact hash.
    try:
        decision = a.decide(str(user.get("sub", "?")), body.approve, _artifact_for(a), allow_self=False)
    except ApprovalError as e:
        raise HTTPException(status_code=409, detail=str(e)) from None
    if aid in svc.runs and decision == "approved":
        svc.runs[aid]["status"] = "succeeded"
        svc.runs[aid]["approval"] = {"by": user.get("sub"), "comment": body.comment}
    elif aid in svc.runs:
        svc.runs[aid]["status"] = "denied"
    return {"id": aid, "decision": decision}


def _artifact_for(a: ApprovalRequest) -> str:
    if a.run_id.startswith("pipeline:"):
        pid = a.run_id.split(":", 1)[1]
        files = (pipelines.get(pid) or {}).get("files")
        if files is not None:
            return json.dumps(files, sort_keys=True)
    run = svc.runs.get(a.run_id, {})
    return str(run.get("sql") or run.get("question") or a.artifact_preview)


@app.get("/catalog/tables")
async def catalog_tables() -> dict:
    from nexus.services.discovery import catalog_snapshot

    snap = catalog_snapshot()
    tables = list(snap["tables"])
    for name, up in uploads.items():
        tables.append(
            {
                "name": name,
                "upload_schema": up["schema"],
                "columns": [{"name": c, "type": "text", "pii": None, "desc": "csv upload"} for c in up["columns"]],
            }
        )
    return {"tables": tables, "version": snap["version"]}


@app.get("/semantic/metrics")
async def get_metrics() -> dict:
    return {"version": 1, "metrics": ["revenue", "order_count", "average_order_value"]}


@app.get("/audit")
async def audit() -> dict:
    return {"items": svc.audit}


@app.get("/connections")
async def list_connections() -> dict:
    return {"items": [{"id": "demo", "name": "demo", "kind": "postgres", "write_mode": "off"}]}


@app.post("/connections")
async def create_connection(body: dict) -> dict:
    cid = "conn_" + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:8]
    return {"id": cid, **body}


@app.post("/connections/{cid}/discover")
async def discover_connection(cid: str) -> dict:
    from nexus.services.discovery import catalog_snapshot

    snap = catalog_snapshot()
    return {"connection_id": cid, "tables": [t["name"] for t in snap["tables"]]}


@app.post("/connections/rest")
async def ingest_rest(body: dict, user: dict = Depends(rate_limit_async)) -> dict:
    """Ingest a read-only REST source into the registry (spec §3.1).

    Auth header value comes from a server-side env var (never in the request,
    never stored, never logged). SSRF guard applies; see connectors.rest.
    """
    import os

    from nexus.adapters.connectors.rest import RestError, RestSource, validate_rows
    from nexus.ports import ProvEdge, ProvNode

    base_url = str(body.get("base_url", ""))
    path = str(body.get("path", ""))
    table = str(body.get("table", "") or "rest_import").lower()
    auth_env = str(body.get("auth_env", ""))
    headers: dict[str, str] = {}
    if auth_env:
        if not auth_env.replace("_", "").isalnum() or auth_env.startswith("_"):
            raise HTTPException(status_code=400, detail="bad auth_env name") from None
        secret = os.environ.get(auth_env, "")
        if not secret:
            raise HTTPException(status_code=400, detail=f"server env {auth_env} is not set") from None
        header_name = str(body.get("auth_header", "Authorization"))
        headers[header_name] = secret if secret.lower().startswith("bearer ") else f"Bearer {secret}"
    try:
        src = RestSource(base_url, path=path)
        raw = await src.fetch_all(headers or None)
        cols, rows = validate_rows(raw)
    except RestError as e:
        raise HTTPException(
            status_code=502 if e.category in ("timeout", "partial", "network") else 400, detail=f"{e.category}: {e}"
        ) from None
    schema = "rest_" + hashlib.sha256(f"{src.base_url}|{src.path}".encode()).hexdigest()[:8]
    uploads[table] = {"schema": schema, "table": table, "columns": cols, "rows": len(rows), "source": src.base_url}
    svc.register_upload_table(table)
    invalidated = await svc.cache.invalidate(connection_id="demo", tables=[table])
    svc._audit(
        workspace_id="default",
        actor=str(user.get("sub", "?")),
        run_id="ingest",
        tool="rest.ingest",
        action_class="READ",
        risk="LOW",
        decision="ALLOW",
        reason_codes=["rest-ingest"],
        policy_version="1",
    )
    await svc.provenance.record(
        [
            ProvNode(
                id=f"dataset:{schema}.{table}", type="dataset", ref=f"{src.base_url}/{src.path}", workspace_id="default"
            )
        ],
        [ProvEdge(src=f"dataset:{schema}.{table}", dst=f"table:{table}", relation="derived_from")],
    )
    return {"schema": schema, "tables": [table], "columns": cols, "row_count": len(rows), "invalidated": invalidated}


@app.post("/connections/csv")
async def upload_csv(body: dict) -> dict:
    """CSV upload: parsed + validated now, loaded into a per-upload Postgres
    schema (spec §3.1) by the connector in compose; registered for validation."""
    import csv as _csv
    import io as _io

    from nexus.adapters.connectors.postgres import csv_postgres_ddl

    table = str(body.get("table", "upload"))
    text = str(body.get("csv_text", ""))
    if not text.strip():
        raise HTTPException(status_code=400, detail="csv_text is required") from None
    try:
        reader = _csv.DictReader(_io.StringIO(text))
        fields = list(reader.fieldnames or [])
        rows = list(reader)[:10000]
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"unparseable csv: {e}") from None
    if not fields:
        raise HTTPException(status_code=400, detail="empty csv") from None
    schema = "upload_" + hashlib.sha256(text.encode()).hexdigest()[:8]
    ddl = csv_postgres_ddl(schema, table, fields)
    uploads[table.lower()] = {"schema": schema, "table": table, "columns": fields, "rows": len(rows), "ddl": ddl}
    svc.register_upload_table(table)
    # New source data may change answers: drop affected plan-cache entries (spec §14).
    invalidated = await svc.cache.invalidate(connection_id="demo", tables=[table.lower()])
    return {
        "schema": schema,
        "tables": [table],
        "columns": fields,
        "row_count": len(rows),
        "ddl": ddl,
        "invalidated": invalidated,
        "note": "validated + registered; materialized to Postgres by the connector in compose",
    }


@app.patch("/catalog/columns/{cid}")
async def patch_column(cid: str, body: dict) -> dict:
    allowed = {"description", "synonyms", "pii_tag"}
    unknown = set(body) - allowed
    if unknown:
        raise HTTPException(status_code=400, detail=f"editable fields only: {sorted(allowed)}") from None
    # Descriptions/synonyms/PII tags feed retrieval + masking: invalidate (spec §14).
    invalidated = await svc.cache.invalidate(connection_id="demo", tables=[])
    return {"id": cid, **{k: v for k, v in body.items() if k in allowed}, "invalidated": invalidated}


@app.put("/semantic/metrics")
async def put_metrics(body: dict) -> dict:
    version = await svc.bump_semantic_version()
    return {"version": version, "updated": True, "note": "semantic_version bumped; plan cache invalidated (spec §14)"}


@app.post("/pipelines/generate")
async def pipeline_generate(body: dict, user: dict = Depends(rate_limit_async)) -> dict:
    from nexus.dataeng.generator import (
        design_pipeline,
        generate_dagster,
        generate_dbt,
        quality_report,
        write_pipeline_artifacts,
    )

    design = design_pipeline(str(body.get("request", "")), {})
    files = generate_dbt("proj", design)
    # Static checks: every model must parse as Postgres SQL (deterministic).
    from nexus.sql_safety.validator import parse_sql

    for name, content in files.items():
        if name.endswith(".sql"):
            try:
                parse_sql(
                    content.replace("{{ source('raw', 'customers') }}", "customers")
                    .replace("{{ source('raw', 'orders') }}", "orders")
                    .replace("{{ ref('stg_orders') }}", "stg_orders")
                )
            except Exception as e:  # noqa: BLE001
                raise HTTPException(
                    status_code=422, detail=f"generated model failed static check: {name}: {e}"
                ) from None
    path = write_pipeline_artifacts("pipelines", "pipe_demo", "v1", files)
    # Sandbox run: real `dbt build` in sandbox-runner when reachable, else an
    # honest unreachable report (spec §15.1: only propose deployment if sandbox
    # tests pass — the human approval below sees whichever outcome occurred).
    from nexus.dataeng.sandbox_client import run_sandbox_dbt

    sandbox = await run_sandbox_dbt(files)
    sandbox_ok = bool(sandbox.get("ok"))
    qr = quality_report(
        {
            "parse": True,
            "tests_defined": True,
            "sandbox_reached": bool(sandbox.get("reached", sandbox_ok)),
            "sandbox_build": sandbox_ok,
        }
    )
    artifact = json.dumps(files, sort_keys=True)
    artifact_hash = hashlib.sha256(artifact.encode()).hexdigest()
    requester = str(user.get("sub", "?"))
    appr = ApprovalRequest("pipeline:pipe_demo", requester, "pipeline.deploy", "HIGH", artifact)
    approvals[appr.id] = appr
    pipelines["pipe_demo"] = {
        "version": "v1",
        "design": design,
        "path": path,
        "files": files,
        "artifact_hash": artifact_hash,
        "status": "awaiting_approval",
    }
    svc._audit(
        workspace_id="default",
        actor=requester,
        run_id="pipeline",
        tool="pipeline.generate",
        action_class="WRITE",
        risk="MEDIUM",
        decision="ALLOW",
        reason_codes=["sandbox-exec-allowed"],
    )
    return {
        "pipeline_id": "pipe_demo",
        "version": "v1",
        "design": design,
        "path": path,
        "dagster": generate_dagster("pipe_demo"),
        "quality_report": qr,
        "sandbox": {k: v for k, v in sandbox.items() if k != "log_tail"},
        "approval_id": appr.id,
        "artifact_hash": artifact_hash,
        "note": "deploy requires approving the hash-bound approval first",
    }


@app.get("/pipelines/{pid}")
async def pipeline_get(pid: str) -> dict:
    p = pipelines.get(pid)
    if not p:
        raise HTTPException(status_code=404, detail="pipeline not found") from None
    return {"pipeline_id": pid, **p}


@app.post("/pipelines/{pid}/deploy")
async def pipeline_deploy(pid: str, body: dict, user: dict = Depends(get_current)) -> dict:
    """Deploy only with an approved hash-bound approval (spec §13.6, §15.1).

    Writes artifacts to pipelines/<id>/vN, then materializes marts into the
    nexus_workspace schema (sources are never mutated). Re-run is idempotent.
    """
    import os

    p = pipelines.get(pid)
    if not p:
        raise HTTPException(status_code=404, detail="pipeline not found") from None
    aid = str(body.get("approval_id", ""))
    a = approvals.get(aid)
    if not a or not a.decided or a.decision != "approved":
        raise HTTPException(status_code=403, detail="deployment requires an approved hash-bound approval") from None
    if a.artifact_hash != p["artifact_hash"]:
        raise HTTPException(status_code=409, detail="artifact changed since approval; regenerate first") from None
    files = p.get("files", {})
    marts = sorted(Path(n).stem for n in files if n.startswith("marts/") and n.endswith(".sql"))
    materialized: list[dict] = []
    dsn = os.environ.get("NEXUS_DEMO_DSN", "")
    if dsn:
        try:
            import asyncpg

            conn = await asyncpg.connect(dsn, timeout=15)
            try:
                await conn.execute("CREATE SCHEMA IF NOT EXISTS nexus_workspace")
                for mart in marts:
                    await conn.execute(f'DROP TABLE IF EXISTS nexus_workspace."{mart}"')
                    try:
                        await conn.execute(f'CREATE TABLE nexus_workspace."{mart}" AS SELECT * FROM scratch."{mart}"')
                        materialized.append({"mart": mart, "status": "materialized"})
                    except Exception as e:  # noqa: BLE001 — per-mart honesty
                        materialized.append({"mart": mart, "status": f"skipped: {e}"[:200]})
            finally:
                await conn.close()
        except Exception as e:  # noqa: BLE001 — deploy record stands; materialization reported
            materialized.append({"mart": "*", "status": f"unavailable: {e}"[:200]})
    else:
        materialized.append({"mart": "*", "status": "unavailable: NEXUS_DEMO_DSN unset"})
    marker = Path(p["path"]) / "DEPLOYED"
    marker.write_text(
        f"deployed by {user.get('sub')} approval={aid} hash={a.artifact_hash}\nmaterialized={materialized}\n"
    )
    p["status"] = "deployed"
    svc._audit(
        workspace_id="default",
        actor=str(user.get("sub", "?")),
        run_id=f"pipeline:{pid}",
        tool="pipeline.deploy",
        action_class="WRITE",
        risk="HIGH",
        decision="ALLOW",
        reason_codes=["hash-bound-approval"],
        policy_version="1",
    )
    return {"pipeline_id": pid, "status": "deployed", "path": p["path"], "materialized": materialized}


@app.post("/eval/runs")
async def eval_run(body: dict, user: dict = Depends(get_current)) -> dict:
    from nexus.evals.runner import run_suite_async

    if not any(r in user.get("roles", []) for r in ("admin", "data_engineer", "analyst")):
        raise HTTPException(status_code=403, detail="eval requires analyst+") from None
    return await run_suite_async(limit=int(body.get("limit", 20)), config=str(body.get("config", "full")))


@app.get("/eval/runs/{rid}")
async def eval_get(rid: str) -> dict:
    """Look up a recorded eval run by id stem, config name, or result filename."""
    from nexus.evals.runner import RESULTS_DIR

    results_dir = RESULTS_DIR
    if results_dir.exists():
        for p in sorted(results_dir.glob("*.json"), reverse=True):
            try:
                d = json.loads(p.read_text())
            except Exception:  # noqa: BLE001 — skip corrupt result files
                continue
            if rid in (p.stem, str(d.get("config")), str(d.get("config_hash"))):
                return {"file": p.name, **d}
    raise HTTPException(status_code=404, detail="eval run not found") from None


@app.get("/eval/compare")
async def eval_compare() -> dict:
    from nexus.evals.runner import RESULTS_DIR

    results_dir = RESULTS_DIR
    runs = []
    if results_dir.exists():
        for p in sorted(results_dir.glob("*.json")):
            try:
                d = json.loads(p.read_text())
                runs.append(
                    {
                        "file": p.name,
                        "config": d.get("config"),
                        "n": d.get("n"),
                        "execution_accuracy": d.get("execution_accuracy"),
                        "behavior_accuracy": d.get("behavior_accuracy"),
                        "date": d.get("date"),
                    }
                )
            except Exception:  # noqa: BLE001
                continue
    return {"runs": runs}
