# Deployment

Compose is the supported path (`docker compose up -d --build`): api, web,
postgres-meta, postgres-demo, redis, sandbox-runner (+ dagster/observability
profiles). Steps: copy `.env` → `up` → `alembic upgrade head` (in api) →
`seed_demo --seed 42 --postgres <demo-DSN>`. Health: `:8000/health`, `:3000/ask`.

Rollback: images are stateless; data lives in `pgmeta`/`pgdemo` volumes
(`down -v` wipes them — dev only). Migrations are additive (0001→0002); no
downgrade path is tested — snapshot volumes before upgrading shared data.
Sandbox runner is replaceable independently. Kubernetes/Helm: deferred per §3.2.
Set `JWT_SECRET`, `CORS_ORIGINS`, provider keys, and `NEXUS_MOCK_LLM=0` for
production-like runs.
