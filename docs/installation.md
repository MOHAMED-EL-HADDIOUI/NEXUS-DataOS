# Installation

Prereqs: Docker 24+ with compose, Python 3.12 + `uv` (backend dev), Node 20+
(frontend dev), 4 GB free RAM, ports 3000/8000/5433/5434/6379 free.

```bash
git clone <repo> && cd nexus-dataos
cp .env.example .env
docker compose up -d --build
docker compose exec api alembic upgrade head
docker compose exec api python -m nexus.seed_demo --seed 42 \
  --postgres postgresql://nexus_demo:nexus_demo@postgres-demo:5432/nexus_demo
```

Verify: `curl localhost:8000/health` → `{"status":"ok"}`;
`docker compose ps` → 6 services Up (api, web, meta, demo, redis, sandbox).
Without Docker: backend needs Postgres 16 + Redis 7 reachable via
`DATABASE_URL_*`/`REDIS_URL`; run `pytest`, `ruff`, `mypy` per Makefile.
