"""Exercise natural goals and disabled-provider fallback through the frontend proxy."""
import os
from uuid import uuid4

from check_local_demo import ROOT, request


def main():
    password = os.getenv("SMOKE_PASSWORD") or os.getenv("DEMO_PASSWORD")
    if not password:
        password = next(line.partition("=")[2].strip().strip("\"'") for line in
            (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
            if line.startswith("DEMO_PASSWORD="))
    token = request("/auth/login", body={"email": os.getenv("SMOKE_EMAIL", "demo@example.com"), "password": password})["access_token"]
    sub = next(item for item in request("/subscriptions", token=token)
               if item["data_source"] == os.getenv("SMOKE_SOURCE", "demo"))
    scope = "?subscription_id=" + sub["id"]
    status = request("/workflows/llm-status" + scope, token=token)
    assert status["configured"] is False and status["connectivity_verified"] is False
    run = request("/workflows", token=token, expected=201, body={
        "subscription_id": sub["id"], "goal_text": "Please reduce monthly cloud spending",
        "reasoning_mode": "llm_assisted", "idempotency_key": str(uuid4())})
    assert run["goal"] == "reduce_monthly_cost"
    started = request(f"/workflows/{run['id']}/start" + scope, token=token, body={})
    detail = request(f"/workflows/{run['id']}" + scope, token=token)
    assert started["plan_json"]["reasoning"]["mode"] == "fallback"
    assert detail["source"] == "fallback" and len(detail["outputs"]) == 6
    assert detail["checkpoints"] and started["plan_json"]["approval_required"] is True
    request("/workflows/llm-status?subscription_id=" + str(uuid4()), token=token, expected=403)
    print("Passed natural goal, disabled-provider fallback, six deterministic outputs, checkpoint and scope denial.")


if __name__ == "__main__":
    main()
