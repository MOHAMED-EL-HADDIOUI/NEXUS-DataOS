# Getting started

1. Copy env: `cp .env.example .env` (set `JWT_SECRET`; add provider keys for real LLM runs).
2. `docker compose up -d --build` — api :8000, web :3000, Postgres :5433/:5434, Redis :6379.
3. `make migrate && make seed` (or inside api: `alembic upgrade head`,
   `python -m nexus.seed_demo --seed 42 --postgres <demo-DSN>`).
4. Open http://localhost:3000/ask, ask "What was revenue in September 2025?".
5. Login page demo users: `analyst@nexus.local/analyst` etc. (see README).

See `installation.md` (prereqs), `configuration.md` + `environment.md` (every knob),
`troubleshooting.md` (when it breaks).
