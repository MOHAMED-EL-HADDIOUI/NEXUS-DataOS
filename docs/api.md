# API reference (generated 2026-10-03 from the running app — no hand-typed routes)

Full interactive docs: `GET /docs` (Swagger), `GET /redoc`, schema at `GET /openapi.json`.
Auth: Bearer JWT (`POST /auth/login`); anonymous = viewer-only. Errors are typed
`{detail}` with 400 validation / 401 auth / 403 policy / 404 missing / 409 conflict /
429 rate-limited / 502 upstream. Idempotency-Key header supported on `POST /ask`.
Every response carries `X-Request-ID`.

| Method & path | Purpose |
|---|---|
| POST /auth/login | local login → JWT + roles |
| GET/POST /connections · POST /connections/{cid}/discover | list, create, discover |
| POST /connections/csv · POST /connections/rest | CSV / REST ingestion + registry |
| GET /catalog/tables · PATCH /catalog/columns/{cid} | catalog; edit descriptions/synonyms/PII |
| GET/PUT /semantic/metrics | metric versions (PUT bumps + clears plan cache) |
| POST /ask | ask → `{run_id, status}` |
| GET /runs/{id} · GET /runs/{id}/trace · GET /runs/{id}/lineage | status/answer/evidence |
| GET /runs/{id}/events | SSE: node progress, status, done |
| POST /runs/{id}/clarify | answer clarification (max 2 rounds) |
| GET /approvals · POST /approvals/{aid}/decision | hash-bound approve/reject |
| POST /pipelines/generate · GET /pipelines/{pid} · POST /pipelines/{pid}/deploy | dbt flow |
| POST /eval/runs · GET /eval/runs/{rid} · GET /eval/compare | run/list/inspect evals |
| GET /audit | append-only trail with policy_version |
| GET /health · GET /metrics | liveness; runs/latency/tokens/cost/cache/audit/approvals |
