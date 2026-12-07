"""Recover simulation provenance for CNC cycles created during the rollout window."""

from alembic import op
import sqlalchemy as sa

revision = "0004_reconcile_simulation_cycles"
down_revision = "0003_cycle_provenance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(sa.text("""
        UPDATE production_cycles AS c
        SET source = 'simulation'
        WHERE EXISTS (
            SELECT 1 FROM telemetry_samples AS t
            WHERE t.machine_id = c.machine_id
              AND t.source = 'simulation'
              AND t.sampled_at >= c.started_at
              AND t.sampled_at <= COALESCE(c.ended_at, CURRENT_TIMESTAMP)
        )
    """))


def downgrade() -> None:
    pass
