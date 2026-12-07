"""Persist attributable, append-only operator and AI audit records."""

from alembic import op
import sqlalchemy as sa

revision = "0005_audit_events"
down_revision = "0004_reconcile_simulation_cycles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "audit_events" not in tables:
        op.create_table(
            "audit_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("actor_sub", sa.String(length=160), nullable=False),
            sa.Column("action", sa.String(length=64), nullable=False),
            sa.Column("resource_type", sa.String(length=64), nullable=False),
            sa.Column("resource_id", sa.String(length=120), nullable=False),
            sa.Column("details", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_audit_created", "audit_events", ["created_at"])


def downgrade() -> None:
    tables = set(sa.inspect(op.get_bind()).get_table_names())
    if "audit_events" in tables:
        op.drop_index("ix_audit_created", table_name="audit_events")
        op.drop_table("audit_events")
