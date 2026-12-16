"""Track proposed through verified optimization actions without cloud mutation."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, ENUM

revision = "0002_optimization_actions"
down_revision = "0001_baseline"
branch_labels = None
depends_on = None


def upgrade():
    status = ENUM("PROPOSED", "APPROVED", "IMPLEMENTED", "VERIFIED", name="actionstatus", create_type=False)
    status.create(op.get_bind(), checkfirst=True)
    op.create_table(
        "optimization_actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("subscription_id", UUID(as_uuid=True), sa.ForeignKey("azure_subscriptions.id"), nullable=False),
        sa.Column("resource_id", UUID(as_uuid=True), sa.ForeignKey("resource_inventory.id"), nullable=False),
        sa.Column("scenario", sa.String(30), nullable=False),
        sa.Column("status", status, nullable=False),
        sa.Column("projected_savings", sa.Numeric(18, 4), nullable=False),
        sa.Column("observed_savings", sa.Numeric(18, 4)),
        sa.Column("currency", sa.String(3), nullable=False),
        sa.Column("proposed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True)),
        sa.Column("implemented_at", sa.DateTime(timezone=True)),
        sa.Column("verified_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_optimization_actions_subscription_id", "optimization_actions", ["subscription_id"])


def downgrade():
    op.drop_index("ix_optimization_actions_subscription_id", table_name="optimization_actions")
    op.drop_table("optimization_actions")
    sa.Enum(name="actionstatus").drop(op.get_bind(), checkfirst=True)
