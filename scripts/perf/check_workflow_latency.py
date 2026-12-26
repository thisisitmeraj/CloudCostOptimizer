"""Small isolated follow-up for the six-request workflow latency sample."""
import os
import time
from uuid import uuid4

import httpx


def main():
    password = os.environ.get("E2E_TEST_PASSWORD")
    if not password:
        raise SystemExit("E2E_TEST_PASSWORD is required")
    scope = "10000000-0000-0000-0000-000000000001"
    samples = []
    with httpx.Client(base_url="http://127.0.0.1:3100/api/v1", timeout=60, trust_env=False) as client:
        login = client.post("/auth/login", json={"email": "e2e-alice@example.com", "password": password})
        login.raise_for_status()
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        for _ in range(3):
            start = time.perf_counter()
            created = client.post("/workflows", json={"subscription_id": scope,
                "goal": "investigate_spending", "idempotency_key": "latency-" + uuid4().hex})
            elapsed = (time.perf_counter() - start) * 1000
            if created.status_code != 201:
                raise SystemExit(f"Workflow create failed: {created.status_code}")
            samples.append(round(elapsed, 2))
            start = time.perf_counter()
            result = client.post(f"/workflows/{created.json()['id']}/start", params={"subscription_id": scope})
            elapsed = (time.perf_counter() - start) * 1000
            if result.status_code != 200:
                raise SystemExit(f"Workflow start failed: {result.status_code}")
            samples.append(round(elapsed, 2))
    print({"requests": len(samples), "errors": 0, "samples_ms": samples,
           "p50_ms": sorted(samples)[2], "max_ms": max(samples)})


if __name__ == "__main__":
    main()
