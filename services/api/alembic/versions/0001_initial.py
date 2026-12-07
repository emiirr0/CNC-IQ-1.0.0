"""Create initial CNC-IQ telemetry schema."""

from alembic import op

from cnciq_api.db import Base
from cnciq_api import models  # noqa: F401 - registers tables on metadata

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    Base.metadata.create_all(bind=op.get_bind())


def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
