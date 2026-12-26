"""Index subscription-scoped cost history and paginated records."""
from alembic import op
import sqlalchemy as sa


revision = "0005_cost_scope_date_index"
down_revision = "0004_auth_sessions"
branch_labels = None
depends_on = None


def upgrade():
    # Revision 0001 uses current model metadata on fresh installations.
    indexes = sa.inspect(op.get_bind()).get_indexes("cost_records")
    if not any(index["name"] == "ix_cost_records_subscription_date" for index in indexes):
        op.create_index("ix_cost_records_subscription_date", "cost_records",
                        ["subscription_id", "usage_date"])


def downgrade():
    op.drop_index("ix_cost_records_subscription_date", table_name="cost_records")
