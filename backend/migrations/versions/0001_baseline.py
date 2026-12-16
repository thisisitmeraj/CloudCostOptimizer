"""Initial schema for new installations.

Existing installations must validate their schema and stamp this revision.
"""
from alembic import op

from app.core.database import Base
import app.models  # noqa: F401

revision = "0001_baseline"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    Base.metadata.create_all(bind=op.get_bind(), tables=[
        table for table in Base.metadata.sorted_tables if table.name != "optimization_actions"
    ])


def downgrade():
    raise RuntimeError("Baseline downgrade would delete application data")
