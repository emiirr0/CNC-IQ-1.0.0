"""Tag historic cycles so legacy records cannot be mistaken for CNC cycles."""

from alembic import op
import sqlalchemy as sa

revision = "0003_cycle_provenance"
down_revision = "0002_cnc_telemetry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("production_cycles")}
    if "source" not in existing:
        op.add_column("production_cycles", sa.Column(
            "source", sa.String(length=24), nullable=False, server_default="legacy"
        ))


def downgrade() -> None:
    existing = {column["name"] for column in sa.inspect(op.get_bind()).get_columns("production_cycles")}
    if "source" in existing:
        op.drop_column("production_cycles", "source")
