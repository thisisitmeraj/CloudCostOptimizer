"""Add revocable authentication sessions."""
from alembic import op
import sqlalchemy as sa


revision = "0004_auth_sessions"
down_revision = "0003_workflows"
branch_labels = None
depends_on = None


def upgrade():
    # The original baseline creates tables from current model metadata. Fresh
    # installations can therefore have this table before reaching revision 0004.
    if not sa.inspect(op.get_bind()).has_table("auth_sessions"):
        op.create_table(
            "auth_sessions",
            sa.Column("id", sa.Uuid(), primary_key=True),
            sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
            sa.Column("refresh_id", sa.Uuid(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
        op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])


def downgrade():
    op.drop_table("auth_sessions")
