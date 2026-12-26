"""Bounded authenticated benchmark for the disposable M7D E2E database only."""
import argparse
import asyncio
import json
import math
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx

ALPHA = "10000000-0000-0000-0000-000000000001"
FOREIGN = "10000000-0000-0000-0000-000000000003"
ENDPOINTS = {
    "cost_summary": "/costs/summary",
    "cost_records": "/costs/records?page=1&page_size=20",
    "cost_trend": "/costs/daily-trend",
    "forecast_evaluation": "/forecast/evaluation",
    "recommendations": "/recommendations/summary",
    "waste_evidence": "/finops/waste-evidence",
}
DASHBOARD = (
    "/costs/summary", "/costs/daily-trend", "/forecast/monthly",
    "/finops/budget-outlook", "/intelligence/anomalies",
    "/intelligence/attribution", "/workflows", "/recommendations/summary",
)


def summarize(samples: list[float], errors: int, seconds: float, requests: int) -> dict:
    ordered = sorted(samples)
    def percentile(p: int) -> float:
        return round(ordered[math.ceil(len(ordered) * p / 100) - 1], 2)
    return {"samples": len(samples), "requests": requests, "errors": errors,
            "error_rate": round(errors / requests, 4),
            "throughput_rps": round(requests / seconds, 2),
            "p50_ms": percentile(50), "p95_ms": percentile(95), "p99_ms": percentile(99)}


async def run(args: argparse.Namespace) -> dict:
    password = os.environ.get("E2E_TEST_PASSWORD")
    if not password or args.base_url.rstrip("/") != "http://127.0.0.1:3100":
        raise RuntimeError("Only the isolated E2E proxy and E2E_TEST_PASSWORD are supported")
    limits = httpx.Limits(max_connections=args.concurrency, max_keepalive_connections=args.concurrency)
    async with httpx.AsyncClient(base_url=args.base_url + "/api/v1", timeout=60,
                                 limits=limits, trust_env=False) as client:
        login_body = {"email": "e2e-alice@example.com", "password": password}
        login = await client.post("/auth/login", json=login_body)
        if login.status_code != 200:
            raise RuntimeError(f"Isolated login failed: {login.status_code}")
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        denied = await client.get("/costs/summary", params={"subscription_id": FOREIGN})
        if denied.status_code != 403:
            raise RuntimeError("Cross-subscription denial did not hold")
        generated = await client.post("/forecast/generate", params={"subscription_id": ALPHA})
        if generated.status_code != 200:
            raise RuntimeError(f"Synthetic forecast setup failed: {generated.status_code}")
        for _ in range(2):
            if (await client.get("/health/ready")).status_code != 200:
                raise RuntimeError("Isolated backend is not ready")

        metrics: dict[str, dict] = {}
        total_requests = total_errors = 0
        all_start = time.perf_counter()
        semaphore = asyncio.Semaphore(args.concurrency)

        async def one(method: str, path: str, body: dict | None = None) -> tuple[float, bool]:
            async with semaphore:
                started = time.perf_counter()
                try:
                    response = await client.request(method, path, json=body)
                    expected = 201 if path == "/workflows" else 200
                    return (time.perf_counter() - started) * 1000, response.status_code != expected
                except httpx.HTTPError:
                    return (time.perf_counter() - started) * 1000, True

        async def batch(name: str, method: str, path: str, count: int, body: dict | None = None) -> None:
            nonlocal total_requests, total_errors
            started = time.perf_counter()
            results = await asyncio.gather(*(one(method, path, body) for _ in range(count)))
            errors = sum(failed for _, failed in results)
            metrics[name] = summarize([ms for ms, _ in results], errors,
                                      time.perf_counter() - started, count)
            total_requests += count
            total_errors += errors

        await batch("auth_login", "POST", "/auth/login", max(4, args.iterations // 2), login_body)
        scope = f"subscription_id={ALPHA}"

        async def dashboard_once() -> tuple[float, int]:
            started = time.perf_counter()
            results = await asyncio.gather(*(one("GET", path + ("&" if "?" in path else "?") + scope)
                                             for path in DASHBOARD))
            return (time.perf_counter() - started) * 1000, sum(failed for _, failed in results)

        started = time.perf_counter()
        dashboards = await asyncio.gather(*(dashboard_once() for _ in range(max(4, args.iterations // 2))))
        dashboard_requests = len(dashboards) * len(DASHBOARD)
        errors = sum(failed for _, failed in dashboards)
        metrics["dashboard"] = summarize([ms for ms, _ in dashboards], errors,
                                         time.perf_counter() - started, dashboard_requests)
        total_requests += dashboard_requests
        total_errors += errors
        for name, path in ENDPOINTS.items():
            await batch(name, "GET", path + ("&" if "?" in path else "?") + scope, args.iterations)

        workflow_samples = []
        workflow_errors = 0
        workflow_requests = 0
        started = time.perf_counter()
        for _ in range(3):
            began = time.perf_counter()
            try:
                created = await client.post("/workflows", json={
                    "subscription_id": ALPHA, "goal": "investigate_spending",
                    "idempotency_key": "perf-" + uuid4().hex})
            except httpx.HTTPError:
                workflow_requests += 1
                workflow_errors += 1
                workflow_samples.append((time.perf_counter() - began) * 1000)
                continue
            workflow_requests += 1
            workflow_samples.append((time.perf_counter() - began) * 1000)
            if created.status_code != 201:
                workflow_errors += 1
                continue
            try:
                run_id = created.json()["id"]
            except (ValueError, KeyError):
                workflow_errors += 1
                continue
            began = time.perf_counter()
            try:
                result = await client.post(f"/workflows/{run_id}/start",
                                           params={"subscription_id": ALPHA})
                failed = result.status_code != 200
            except httpx.HTTPError:
                failed = True
            workflow_requests += 1
            workflow_samples.append((time.perf_counter() - began) * 1000)
            workflow_errors += failed
        metrics["workflow_create_start"] = summarize(workflow_samples, workflow_errors,
                                                     time.perf_counter() - started, workflow_requests)
        total_requests += workflow_requests
        total_errors += workflow_errors
        return {"recorded_at_utc": datetime.now(timezone.utc).isoformat(),
                "base_url": args.base_url, "synthetic_only": True,
                "workload": {"iterations": args.iterations, "concurrency": args.concurrency,
                             "dashboard_endpoints": len(DASHBOARD)},
                "tenant_isolation_status": denied.status_code, "results": metrics,
                "overall": {"requests": total_requests, "errors": total_errors,
                            "error_rate": round(total_errors / total_requests, 4),
                            "throughput_rps": round(total_requests / (time.perf_counter() - all_start), 2)}}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:3100")
    parser.add_argument("--iterations", type=int, default=20)
    parser.add_argument("--concurrency", type=int, default=2)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 4 <= args.iterations <= 30 or not 1 <= args.concurrency <= 3:
        parser.error("Use 4-30 iterations and 1-3 concurrent requests")
    result = asyncio.run(run(args))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    for name, data in result["results"].items():
        print(name, json.dumps(data, sort_keys=True))
    print("overall", json.dumps(result["overall"], sort_keys=True))
    if result["overall"]["errors"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
