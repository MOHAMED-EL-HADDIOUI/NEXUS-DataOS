# Architecture (spec §5)

```
Web UI (Next.js: /ask, /runs/[id], /approvals, /connections, /catalog,
                /semantic, /eval, /audit, /pipelines)
  │ REST + SSE (/runs/{id}/events)
FastAPI (api/main.py) ── Auth (JWT, demo users; DB users in prod) ── rate limit
  │  RunService (services/run_service.py, in-process; LangGraph optional)
Agent path (all deterministic gates before/after LLM):
  question_risk gate → plan (ModelGateway) → clarify gate → plan-cache
  (permission fingerprint) → generate → validate (repair ≤ max_attempts)
  → policy (risk → ALLOW/REQUIRE_APPROVAL/DENY) → approval interrupt
  → execute (PostgresConnector; SQLite demo fallback computes real rows)
  → result-validate (one re-analysis if suspicious) → facts → verified
  explain → provenance + audit + cache-put
ToolGateway (governance/tool_gateway.py): agents only know names+schemas;
  credentials live in db/vault.py + execution services only.
Data: Postgres meta (db/models.py §19 set) + demo source (separate);
  Redis (plan cache, rate limits); pgvector embeddings (hash fallback offline).
```

Layering (import-linter): domain ← ports ← adapters/services ← agents ← api.
Forbidden: agents→DB drivers; LLM outside ModelGateway; SQL exec outside
sql_safety.executor; credential access outside vault/connectors.

## Failure analysis (from real runs, not theory)

Mock-LLM full golden (100 cases, 100 measurable): execution 0.70,
behavior 1.0. Remaining failures are joins/multi-source (need real LLM),
bad-schema legacy probes, schema-change, and genuinely ambiguous scope —
documented per-case in the result files. Measured ablation: semantic-first
off → 0.34 (contribution +0.36). No fabricated answers: validator +
verifier fall back to table-only or failed_safely (see eval scores
verifier_pass).
