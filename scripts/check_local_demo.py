"""Smoke-test the running local Compose stack. Generates one CSV for the demo."""
import json
import os
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
API = os.getenv("SMOKE_API_URL", "http://127.0.0.1:3000/api/v1")


def request(path, *, token=None, body=None, expected=200, raw=False):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = Request(API + path, headers=headers,
                  data=None if body is None else json.dumps(body).encode())
    try:
        response = urlopen(req, timeout=60)
    except HTTPError as error:
        response = error
    with response:
        if response.status != expected:
            raise RuntimeError(f"{path.split('?')[0]} returned {response.status}, expected {expected}")
        data = response.read()
    return data if raw else json.loads(data)


def main():
    password = os.getenv("DEMO_PASSWORD")
    if not password:
        for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("DEMO_PASSWORD="):
                password = line.partition("=")[2].strip().strip("\"'")
                break
    if not password:
        raise SystemExit("Set DEMO_PASSWORD or initialize the local .env.")
    assert request("/health/ready")["database"] == "connected"
    request("/auth/me", expected=401)
    tokens = request("/auth/login", body={"email": "demo@example.com", "password": password})
    token = request("/auth/refresh", body={"refresh_token": tokens["refresh_token"]})["access_token"]
    assert request("/auth/me", token=token)["role"] == "cloud_engineer"
    subscriptions = request("/subscriptions", token=token)
    sub = next(s for s in subscriptions if s["data_source"] == "demo")
    scope = "?subscription_id=" + sub["id"]
    for path in ("/costs/by-service", "/costs/daily-trend", "/costs/by-resource-group", "/costs/top-resources"):
        assert request(path + scope, token=token), path
    assert float(request("/costs/summary" + scope, token=token)["total_monthly_spend"]) > 0
    for path in ("/costs/records", "/waste/findings", "/recommendations"):
        assert request(path + scope, token=token)["meta"]["total"] > 0, path
    assert "Generated" in request("/forecast/generate" + scope, token=token, body={})["message"]
    for period in ("monthly", "quarterly", "annual"):
        assert float(request("/forecast/" + period + scope, token=token)["predicted_cost"]) > 0
    evaluation = request("/forecast/evaluation" + scope, token=token)
    assert evaluation["source"] == "demo" and evaluation["evaluation"]["evaluations"]
    anomalies = request("/intelligence/anomalies" + scope, token=token)
    assert anomalies["source"] == "demo" and anomalies["method"] == "seasonal_residuals"
    attribution = request("/intelligence/attribution" + scope, token=token)
    assert attribution["evidence"] == "observed_cost_records"
    for path in ("/finops/resources", "/finops/waste-evidence", "/finops/budget-outlook", "/finops/actions"):
        assert isinstance(request(path + scope, token=token), list), path
    resources = request("/finops/resources" + scope, token=token)
    if resources:
        scenario = {"subscription_id": sub["id"], "resource_id": resources[0]["id"],
                    "action": "schedule", "reduction_fraction": 0.4, "confidence": 0.7,
                    "operational_risk": "medium", "effort": "medium"}
        assert request("/finops/simulate", token=token, body=scenario)["read_only"] is True
        assert len(request("/finops/rank" + scope, token=token, body=[scenario, scenario])) == 1
    report = request("/reports/generate", token=token, expected=201,
                     body={"subscription_id": sub["id"], "format": "csv"})
    csv = request(f"/reports/{report['id']}/download", token=token, raw=True)
    assert b"Data source" in csv and b",demo" in csv
    print("Passed proxy readiness, login, refresh, access control, cost analytics, "
          "waste, recommendations, three forecasts, evaluation, anomalies, attribution, FinOps and CSV download.")


if __name__ == "__main__":
    main()
