import unittest
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.api.v1.workflows import approval_is_valid
from app.services.agent_workflow import digest


class ApprovalPolicyTests(unittest.TestCase):
    def test_user_subscription_plan_expiry_and_replay_binding(self):
        now = datetime.now(timezone.utc)
        user = uuid4()
        plan = {"version": 1, "proposals": [{"resource_id": str(uuid4()), "action": "schedule", "expected": "10"}]}
        run = SimpleNamespace(id=uuid4(), subscription_id=uuid4(), status="approved",
                              plan_version=1, plan_json=plan)
        approval = SimpleNamespace(run_id=run.id, approved_by=user, plan_version=1,
                                   plan_digest=digest(plan), action_digest=digest(plan["proposals"][0]),
                                   expires_at=now + timedelta(minutes=1), consumed_at=None,
                                   decision="approved")
        self.assertTrue(approval_is_valid(run, approval, user, now))
        self.assertFalse(approval_is_valid(run, approval, uuid4(), now))
        run.plan_json = {**plan, "proposals": [{**plan["proposals"][0], "expected": "1000"}]}
        self.assertFalse(approval_is_valid(run, approval, user, now))
        run.plan_json = plan
        run.plan_version = 2
        self.assertFalse(approval_is_valid(run, approval, user, now))
        run.plan_version = 1
        self.assertFalse(approval_is_valid(run, approval, user, now + timedelta(minutes=2)))
        approval.consumed_at = now
        self.assertFalse(approval_is_valid(run, approval, user, now))
