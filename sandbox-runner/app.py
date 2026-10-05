"""Sandbox runner (spec §15.3): isolated execution service.

Security boundary is container isolation (non-root, read-only root FS, tmpfs
workdir, no outbound network except the scratch Postgres, cgroup limits,
timeouts). AST checks are defense in depth only.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException

app = FastAPI(title="sandbox-runner")

MAX_OUTPUT = 65536
DBT_TIMEOUT_S = 600

DBT_PROJECT_YML = """name: nexus_sandbox
version: 1.0.0
config-version: 2
profile: nexus_sandbox
model-paths: ["staging", "marts"]
seed-paths: ["seeds"]
test-paths: ["tests"]
"""


def _scratch_parts() -> dict[str, str]:
    dsn = os.environ.get("SCRATCH_DATABASE_URL", "")
    u = urlparse(dsn if "://" in dsn else f"postgresql://{dsn}")
    return {
        "host": u.hostname or "localhost",
        "port": str(u.port or 5432),
        "user": u.username or "",
        "password": u.password or "",
        "dbname": (u.path or "/").lstrip("/") or "nexus_demo",
    }


@app.post("/execute")
async def execute(body: dict):
    code = body.get("code", "")
    import ast

    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return {"ok": False, "error": str(e)}
    banned = ("subprocess", "socket", "os.", "open(")
    if any(b in code for b in banned):
        return {"ok": False, "error": "banned pattern (defense in depth; boundary is container isolation)"}
    return {"ok": True, "note": "ast gate passed; python exec happens only in compose profile"}


@app.post("/dbt-build")
async def dbt_build(body: dict):
    """Run `dbt build` on supplied project files against the scratch schema.

    Body: {files: {relpath: content}, project_name?, scratch_schema?}.
    Returns parsed run_results.json: model/test outcomes for the quality report.
    """
    files = body.get("files") or {}
    if not isinstance(files, dict) or not files:
        raise HTTPException(status_code=400, detail="files is required") from None
    if len(json.dumps(files)) > 2_000_000:
        raise HTTPException(status_code=413, detail="project too large") from None
    scratch_schema = str(body.get("scratch_schema") or "scratch")
    if not scratch_schema.replace("_", "").isalnum():
        raise HTTPException(status_code=400, detail="bad scratch_schema") from None
    parts = _scratch_parts()
    if not parts["user"]:
        raise HTTPException(status_code=500, detail="SCRATCH_DATABASE_URL not configured") from None
    with tempfile.TemporaryDirectory(prefix="dbt-", dir="/tmp") as tmp:
        proj = Path(tmp) / "proj"
        (proj / "staging").mkdir(parents=True)
        (proj / "marts").mkdir(parents=True)
        for rel, content in files.items():
            rel_path = Path(rel)
            if ".." in rel_path.parts or rel_path.is_absolute() or not rel_path.name:
                raise HTTPException(status_code=400, detail=f"bad path: {rel}") from None
            p = proj / rel_path
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(str(content)[:500_000])
        (proj / "dbt_project.yml").write_text(DBT_PROJECT_YML)
        # dbt only parses property yml under model-paths: mirror root-level
        # sources/schema files into staging/ (models stay where generated).
        for prop in ("sources.yml", "schema.yml"):
            src = proj / prop
            if src.exists() and not (proj / "staging" / prop).exists():
                (proj / "staging" / prop).write_text(src.read_text())
        profiles = (
            "nexus_sandbox:\n  target: sandbox\n  outputs:\n    sandbox:\n"
            f"      type: postgres\n      host: {parts['host']}\n      port: {parts['port']}\n"
            f"      user: {parts['user']}\n      password: {parts['password']}\n"
            f"      dbname: {parts['dbname']}\n      schema: {scratch_schema}\n      threads: 2\n"
        )
        (proj / "profiles.yml").write_text(profiles)
        try:
            proc = subprocess.run(
                ["dbt", "build", "--project-dir", str(proj), "--profiles-dir", str(proj),
                 "--target", "sandbox", "--no-partial-parse"],
                capture_output=True, text=True, timeout=DBT_TIMEOUT_S, cwd=str(proj),
            )
        except subprocess.TimeoutExpired:
            raise HTTPException(status_code=504, detail="dbt build timed out") from None
        log = (proc.stdout or "")[-MAX_OUTPUT:] + (proc.stderr or "")[-4096:]
        results = _parse_run_results(proj)
        results["returncode"] = proc.returncode
        results["log_tail"] = log[-8000:]
        results["ok"] = proc.returncode == 0 and results["failed"] == 0
        return results


def _parse_run_results(proj: Path) -> dict:
    """Parse dbt's run_results.json into quality-report inputs. Pure logic."""
    out: dict = {"models": [], "tests": [], "passed": 0, "failed": 0, "skipped": 0}
    fp = proj / "target" / "run_results.json"
    if not fp.exists():
        return {**out, "error": "no run_results.json (dbt did not complete parse/build)"}
    try:
        data = json.loads(fp.read_text())
    except Exception as e:  # noqa: BLE001 — malformed artifact, report it
        return {**out, "error": f"unparseable run_results.json: {e}"}
    for r in data.get("results", []):
        kind = str(r.get("resource_type", ""))
        uid = str(r.get("unique_id", "?"))
        node = r.get("node") if isinstance(r.get("node"), dict) else {}
        name = str(node.get("name", uid))
        status = str(r.get("status", "?"))
        entry = {"name": name, "status": status}
        if kind == "test" or uid.startswith("test."):
            out["tests"].append(entry)
        else:
            out["models"].append(entry)
        if status in ("pass", "success"):
            out["passed"] += 1
        elif status == "skipped":
            out["skipped"] += 1
        else:
            out["failed"] += 1
    return out
