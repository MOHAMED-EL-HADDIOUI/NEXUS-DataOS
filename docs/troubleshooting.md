# Troubleshooting

| Symptom | Cause → fix |
|---|---|
| `ask` returns 429 | per-user rate limit; wait 60s or raise `RATE_PER_MINUTE` |
| `failed_safely: budget` | token/cost/call cap hit; see `budget_state`, raise caps in `models.yaml` |
| approval 409 on decide | replay / payload swap / self-approval / expired — request a fresh approval |
| clarify loops | max 2 rounds by design; re-ask with an explicit time range |
| eval POST crashes/hangs | use `run_suite_async` path (fixed); real runs need keys (`preflight` exits 2 otherwise) |
| `asyncio.run() cannot be called` | never call sync `run_suite` inside a loop; use `run_suite_async` |
| sandbox `unreachable` in quality report | `SANDBOX_URL` unset or runner down; `docker compose up -d sandbox-runner` |
| Alembic "multiple heads" | merge heads with `alembic merge`, never edit landed migrations |
| Seed counts differ from docs | seed is deterministic per `--seed`; docs pin seed 42 |
| Frontend blank page | API down (`/health`); check `NEXT_PUBLIC_API_URL` at build time |
| CORS errors in browser | set `CORS_ORIGINS` to the served origin |
| `import-linter` finds no config | use v2 CLI `import-linter lint` (legacy `lint-imports` alias is broken upstream) |
