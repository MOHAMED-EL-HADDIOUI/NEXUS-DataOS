# Database

Two separate Postgres 16 instances: `postgres-meta` (catalog, runs, provenance,
audit, evals) and `postgres-demo` (source data + `scratch` + `nexus_workspace`).
Every metadata table carries `workspace_id` (multi-tenancy stays deferred per
§3.2, but the column is there from day one).

Migrations: `backend/alembic/` (`alembic upgrade head`; baseline 0001, full
schema 0002). Models in `db/models.py`; sessions in `db/session.py`; credentials
only via `db/vault.py`. Key indexes: message/thread ids, dates, emails,
`(campaign_id, contact_id)` idempotency, audit `(run_id, ts)`. Demo seed is
deterministic (`seed_demo --seed 42`); sandbox role is least-privilege
(SELECT on public, CREATE only in `scratch`). Backups/retention: compose volumes;
define a pg_dump cron before any shared deployment (not yet automated).
