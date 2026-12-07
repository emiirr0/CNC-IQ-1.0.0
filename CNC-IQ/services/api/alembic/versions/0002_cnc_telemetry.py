"""Add CNC machine telemetry fields while preserving existing records."""

from alembic import op
import sqlalchemy as sa

revision = "0002_cnc_telemetry"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    existing = {column["name"] for column in inspector.get_columns("telemetry_samples")}
    fields = (
        ("spindle_rpm", sa.Float(), "0"), ("feed_rate", sa.Float(), "0"),
        ("x_position_mm", sa.Float(), "0"), ("y_position_mm", sa.Float(), "0"),
        ("z_position_mm", sa.Float(), "0"), ("spindle_load_pct", sa.Float(), "0"),
        ("tool_life_min", sa.Integer(), "0"), ("cycle_time_s", sa.Float(), "0"),
        ("machine_status", sa.Integer(), "0"), ("vibration_mm_s", sa.Float(), "0"),
        ("coolant_temp_c", sa.Float(), "0"), ("production_counter", sa.Integer(), "0"),
    )
    for name, type_, default in fields:
        if name not in existing:
            op.add_column("telemetry_samples", sa.Column(name, type_, nullable=False, server_default=default))
    legacy = {"zone_temp_0": sa.Float(), "zone_temp_1": sa.Float(), "zone_temp_2": sa.Float(),
              "zone_temp_3": sa.Float(), "injection_pressure": sa.Float(), "screw_position": sa.Float()}
    present_legacy = [name for name in legacy if name in existing]
    if present_legacy:
        with op.batch_alter_table("telemetry_samples") as batch:
            for name in present_legacy:
                batch.alter_column(name, existing_type=legacy[name], nullable=True)
    op.execute(sa.text("UPDATE machines SET name='CNC Milling Center 01', provider_type='simulation' WHERE id=1"))
    op.execute(sa.text("UPDATE telemetry_samples SET source='legacy' WHERE source='openplc'"))


def downgrade() -> None:
    for name in ("production_counter", "coolant_temp_c", "vibration_mm_s", "machine_status",
                 "cycle_time_s", "tool_life_min", "spindle_load_pct", "z_position_mm",
                 "y_position_mm", "x_position_mm", "feed_rate", "spindle_rpm"):
        op.drop_column("telemetry_samples", name)
