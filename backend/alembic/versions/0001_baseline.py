"""Alembic baseline (spec §19)."""
from alembic import op
import sqlalchemy as sa

revision = "0001_baseline"
down_revision = None

def upgrade():
    for tbl in ["workspaces","users","connections","runs","run_steps","approvals","audit_log"]:
        op.create_table(tbl, sa.Column("id", sa.String(64), primary_key=True),
                        sa.Column("workspace_id", sa.String(64), server_default="default"),
                        sa.Column("payload", sa.JSON, nullable=True))

def downgrade():
    for tbl in ["audit_log","approvals","run_steps","runs","connections","users","workspaces"]:
        op.drop_table(tbl)
