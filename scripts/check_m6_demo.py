"""Authenticated offline workflow smoke test through the frontend proxy."""
import os
from uuid import uuid4

from check_local_demo import ROOT, request


def main():
    password = os.getenv("SMOKE_PASSWORD") or next(line.partition("=")[2].strip().strip("\"'") for line in
                    (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines()
                    if line.startswith("DEMO_PASSWORD="))
    token = request("/auth/login", body={"email": os.getenv("SMOKE_EMAIL", "demo@example.com"), "password": password})["access_token"]
    sub = next(item for item in request("/subscriptions", token=token)
               if item["data_source"] == os.getenv("SMOKE_SOURCE", "demo"))
    scope = "?subscription_id=" + sub["id"]
    run = request("/workflows", token=token, expected=201,
                  body={"subscription_id": sub["id"], "goal": "reduce_monthly_cost",
                        "idempotency_key": str(uuid4())})
    started = request(f"/workflows/{run['id']}/start" + scope, token=token, body={})
    detail = request(f"/workflows/{run['id']}" + scope, token=token)
    assert started["status"] == "awaiting_approval" and len(detail["outputs"]) == 6
    assert len(detail["events"]) >= 2 and detail["checkpoints"]
    approval = request(f"/workflows/{run['id']}/approve" + scope, token=token,
                       body={"plan_version": started["plan_version"]})
    result = request(f"/workflows/{run['id']}/execute" + scope, token=token,
                     body={"approval_id": approval["id"]})
    assert result["status"] == "simulated" and result["real_cloud_mutation"] is False
    assert result["observed_savings"] is None
    request(f"/workflows/{run['id']}/execute" + scope, token=token,
            body={"approval_id": approval["id"]}, expected=409)
    key = str(uuid4())
    body = {"subscription_id": sub["id"], "goal": "low_risk_savings", "idempotency_key": key}
    second = request("/workflows", token=token, expected=201, body=body)
    duplicate = request("/workflows", token=token, expected=201, body=body)
    assert duplicate["id"] == second["id"]
    second = request(f"/workflows/{second['id']}/start" + scope, token=token, body={})
    stale = request(f"/workflows/{second['id']}/approve" + scope, token=token,
                    body={"plan_version": second["plan_version"]})
    revised = request(f"/workflows/{second['id']}/revise" + scope, token=token,
                      body={"goal": "investigate_spending"})
    assert revised["plan_version"] == second["plan_version"] + 1
    request(f"/workflows/{second['id']}/execute" + scope, token=token,
            body={"approval_id": stale["id"]}, expected=409)
    recovered = request(f"/workflows/{second['id']}/start" + scope, token=token, body={})
    recovered_detail = request(f"/workflows/{second['id']}" + scope, token=token)
    assert recovered["plan_version"] == revised["plan_version"]
    assert len(recovered_detail["checkpoints"]) >= 2 and len(recovered_detail["outputs"]) >= 12
    print("Passed six agent outputs, checkpoints, restart, idempotency, approval, simulation, replay and stale-plan denial.")


if __name__ == "__main__":
    main()
