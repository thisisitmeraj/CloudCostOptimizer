"""Durable approval-first workflow records.

The historical baseline uses create_all against current metadata. A fresh database
may already have these tables after revision 0001, so each creation is conditional.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "0003_workflows"
down_revision = "0002_optimization_actions"
branch_labels = None
depends_on = None


def _create(name, *columns, indexes=(), constraints=()):
    if sa.inspect(op.get_bind()).has_table(name):
        return
    op.create_table(name, *columns, *constraints)
    for index_name, fields in indexes:
        op.create_index(index_name, name, fields)


def upgrade():
    ident = lambda: sa.Column("id", UUID(as_uuid=True), primary_key=True)
    run_ref = lambda: sa.Column("run_id", UUID(as_uuid=True), sa.ForeignKey("workflow_runs.id"), nullable=False)
    stamped = lambda: sa.Column("created_at", sa.DateTime(timezone=True), nullable=False)
    _create(
        "workflow_runs", ident(),
        sa.Column("subscription_id", UUID(as_uuid=True), sa.ForeignKey("azure_subscriptions.id"), nullable=False),
        sa.Column("created_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("goal", sa.String(100), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("stage", sa.String(40), nullable=False),
        sa.Column("plan_version", sa.Integer, nullable=False),
        sa.Column("plan_json", JSONB, nullable=False),
        sa.Column("idempotency_key", sa.String(100), nullable=False),
        stamped(), sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        constraints=(sa.UniqueConstraint("subscription_id", "idempotency_key", name="uq_workflow_run_idempotency"),),
        indexes=(("ix_workflow_runs_subscription_id", ["subscription_id"]),),
    )
    _create(
        "agent_outputs", ident(), run_ref(),
        sa.Column("agent", sa.String(40), nullable=False),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("attempt", sa.Integer, nullable=False),
        sa.Column("output_json", JSONB, nullable=False),
        sa.Column("error_code", sa.String(80)),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        constraints=(sa.UniqueConstraint("run_id", "agent", "attempt", name="uq_agent_output_attempt"),),
        indexes=(("ix_agent_outputs_run_id", ["run_id"]),),
    )
    _create("workflow_checkpoints", ident(), run_ref(),
            sa.Column("stage", sa.String(40), nullable=False),
            sa.Column("snapshot_json", JSONB, nullable=False), stamped(),
            indexes=(("ix_workflow_checkpoints_run_id", ["run_id"]),))
    _create("workflow_events", ident(), run_ref(),
            sa.Column("kind", sa.String(60), nullable=False),
            sa.Column("detail_json", JSONB, nullable=False), stamped(),
            indexes=(("ix_workflow_events_run_id", ["run_id"]),))
    _create(
        "workflow_approvals", ident(), run_ref(),
        sa.Column("plan_version", sa.Integer, nullable=False),
        sa.Column("plan_digest", sa.String(64), nullable=False),
        sa.Column("action_digest", sa.String(64), nullable=False),
        sa.Column("approved_by", UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("decision", sa.String(20), nullable=False), stamped(),
        constraints=(sa.UniqueConstraint("run_id", "plan_version", "action_digest", name="uq_workflow_approval_plan_action"),),
        indexes=(("ix_workflow_approvals_run_id", ["run_id"]),),
    )


def downgrade():
    raise RuntimeError("Downgrading workflow records would delete approval and audit history")
