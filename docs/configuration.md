# Configuration & environment

All knobs (see `.env.example`; never commit `.env`):

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL_META` / `DATABASE_URL_DEMO_ASYNC` | metadata / demo Postgres (separate instances) | compose service DSNs |
| `NEXUS_DEMO_DSN` | sync DSN for cost-gated demo execution | unset → SQLite fallback |
| `REDIS_URL` | rate limits (else memory fallback) | unset → memory |
| `JWT_SECRET` / `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES` | auth | must set secret |
| `*_API_KEY` (ANTHROPIC/OPENAI/GEMINI/DEEPSEEK/QWEN) | provider keys, env only | unset |
| `OLLAMA_BASE_URL` | local tier | localhost:11434 |
| `NEXUS_MOCK_LLM` | 1 = deterministic fixtures (CI-safe) | 1 |
| `NEXUS_EVAL_PROVIDER` / `NEXUS_EVAL_MODEL` / `NEXUS_EVAL_BASE_URL` | eval overrides | unset |
| `NEXUS_STRICT_LLM` | 1 = provider errors raise (eval truth) | 0 |
| `CORS_ORIGINS` | browser allowlist, comma-separated | localhost:3000 |
| `SANDBOX_URL` | sandbox-runner for `dbt build` | compose sets it |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OTLP export (Langfuse/Phoenix) | unset → no-op |

`config/models.yaml`: tiers, task routing, budgets, **versioned pricing**.
`config/policies.yaml`: policy rules + version. `config/limits.yaml`: SQL/agent/
validator/cache/rate limits. Change config → rerun eval gate before merging.
