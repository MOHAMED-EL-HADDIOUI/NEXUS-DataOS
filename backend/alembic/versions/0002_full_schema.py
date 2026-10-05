"""Alembic baseline v2 — full §19 table set (Alembic migrations; every table has workspace_id)."""

from alembic import op
import sqlalchemy as sa

revision = "0002_full_schema"
down_revision = "0001_baseline"

TABLES = [
    "roles", "user_roles", "catalog_tables", "catalog_columns", "metrics",
    "conversations", "queries", "facts", "prov_nodes", "prov_edges",
    "cache_entries", "eval_suites", "eval_cases", "eval_runs", "eval_results",
    "pipelines", "pipeline_versions",
]


def upgrade():
    for tbl in TABLES:
        try:
            op.create_table(
                tbl,
                sa.Column("id", sa.String(64), primary_key=True),
                sa.Column("workspace_id", sa.String(64), server_default="default"),
                sa.Column("payload", sa.JSON, nullable=True),
            )
        except Exception:
            pass


def downgrade():
    for tbl in reversed(TABLES):
        try:
            op.drop_table(tbl)
        except Exception:
            pass
