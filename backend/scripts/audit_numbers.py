"""Reproducible number sanity audit against a fresh demo reset using TestClient."""
import math
import os
import tempfile
from pathlib import Path
import sys
sys.stdout.reconfigure(encoding="utf-8")

_temp_db = Path(tempfile.mkdtemp(prefix="ever_number_audit_")) / "audit.sqlite"
os.environ["EVER_DATABASE_URL"] = f"sqlite:///{_temp_db.as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("JWT_SECRET", "number-audit-local-secret")

from fastapi.testclient import TestClient
from app.main import app
from app.config import load_config


def check(name, condition, detail):
    print(f"{'PASS' if condition else 'FAIL'} | {name} | {detail}")
    return bool(condition)


def main():
    failures = 0
    with TestClient(app) as client:
        login = client.post("/api/auth/login", json={"email": "demo@ever.app", "password": "demo1234"})
        if login.status_code != 200:
            raise SystemExit(f"FAIL | demo login | HTTP {login.status_code}")
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        client.post("/api/admin/reset", headers=headers).raise_for_status()
        deliveries = client.get("/api/deliveries", headers=headers).json()["items"]
        ids = [row["id"] for row in deliveries]
        request = {"depot": {"latitude": 23.1815, "longitude": 79.9864, "label": "Depot"},
                   "delivery_ids": ids, "mode": "compare", "objective": "balanced", "allow_charging_stops": True}
        result = client.post("/api/optimize", headers=headers, json=request)
        if result.status_code != 200:
            raise SystemExit(f"FAIL | optimize | HTTP {result.status_code}: {result.text}")
        result = result.json()
        standard, evision = result["results"]["standard"], result["results"]["ever"]
        for name, fleet in (("standard", standard), ("evision", evision)):
            routes = fleet["routes"]
            summary = fleet["summary"]
            for field, row_key in (("distance_km", "distance_km"), ("energy_kwh", "estimated_kwh"),
                                   ("duration_minutes", "duration_minutes"), ("relative_wear_score", "relative_wear_score"),
                                   ("co2_g", "co2_g"), ("total_inr", "total_inr")):
                source = "ledger" if field in ("co2_g", "total_inr") else "battery_life" if field == "relative_wear_score" else "route" if field in ("distance_km", "duration_minutes") else "energy"
                route_sum = sum(float((r.get(source) or {}).get(row_key) or 0) for r in routes)
                ok = math.isclose(float(summary.get(field) or 0), route_sum, rel_tol=.01, abs_tol=.02)
                failures += not check(f"{name} summary {field} equals route sum", ok, f"summary={summary.get(field)} routes={route_sum}")
            for route in routes:
                ledger = route.get("ledger") or {}
                expected = sum(float(ledger.get(k) or 0) for k in ("energy_inr", "wear_inr", "time_inr", "late_penalty_inr"))
                actual = float(ledger.get("total_inr") or 0)
                failures += not check(f"{name} vehicle {route['vehicle_id']} ledger balances", math.isclose(actual, expected, abs_tol=1e-9), f"total={actual} components={expected}")
                soc = (route.get("energy") or {}).get("arrival_soc_percent")
                failures += not check(f"{name} vehicle {route['vehicle_id']} arrival SoC bounds", soc is None or 0 <= float(soc) <= 100, f"arrival_soc={soc}")
                finite_values=[value for block in (route.get("ledger"),route.get("energy"),route.get("route"),route.get("battery_life")) if block for value in block.values() if isinstance(value,(int,float))]
                failures += not check(f"{name} vehicle {route['vehicle_id']} finite nonnegative metrics", all(math.isfinite(float(v)) and float(v)>=0 for v in finite_values), f"numeric_values={len(finite_values)}")
        comparison = result["comparison"]
        for field, sum_key in (("delta_total_inr", "total_inr"), ("delta_relative_wear", "relative_wear_score"), ("delta_minutes", "duration_minutes")):
            exact=comparison["totals"][sum_key]
            expected = round(float(exact["evision"])-float(exact["standard"]), 2)
            failures += not check(f"comparison {field}=EVer−Standard", math.isclose(float(comparison[field]), expected, abs_tol=.001), f"actual={comparison[field]} expected={expected}")
        schedule_body = {"optimization_id": None, "window_start_at": "2026-12-20T18:00:00+05:30", "window_end_at": "2026-12-21T06:00:00+05:30", "charger_count": 2, "charger_kw": 7.4, "site_power_limit_kw": 20, "target_soc_percent": 85, "slot_minutes": 15, "mode": "compare"}
        schedule = client.post("/api/charging/schedule", headers=headers, json=schedule_body)
        failures += not check("default charging schedule accepted", schedule.status_code == 200, f"HTTP={schedule.status_code} fields={schedule.json().get('error', {}).get('fields')}")
        if schedule.status_code == 200:
            body = schedule.json()
            analytics = client.get("/api/analytics/fleet", headers=headers).json()
            sessions = body["results"]["coordinated"]["sessions"]
            scheduled_kwh = sum(float(x["energy_kwh"]) for x in sessions)
            need_kwh = sum(float(x.get("energy_needed_kwh") or 0) for x in body.get("vehicle_plans", [])) if body.get("vehicle_plans") else scheduled_kwh
            depot_kwh=analytics["charging_efficiency"]["energy_by_method"]["depot_kwh"]
            failures += not check("schedule energy equals analytics depot energy", math.isclose(scheduled_kwh,float(depot_kwh),abs_tol=.01), f"sessions_kwh={scheduled_kwh}; analytics_depot_kwh={depot_kwh}; plan need={need_kwh}")
            cfg=load_config()
            tariff_checks=[]
            for session in sessions:
                hour=__import__("datetime").datetime.fromisoformat(session["start_at"].replace("Z","+00:00")).hour
                hours=cfg.get("tariff_hours",{}); tariff=cfg.get("tariff_inr_per_kwh",{}).get("offpeak",6.0) if (hour>=hours.get("offpeak",[22,6])[0] or hour<hours.get("offpeak",[22,6])[1]) else cfg.get("tariff_inr_per_kwh",{}).get("standard",8.0)
                tariff_checks.append(math.isclose(float(session["cost_inr"]),float(session["energy_kwh"])*float(tariff),abs_tol=.02))
            failures += not check("charging session cost matches time-of-use tariff", all(tariff_checks), f"sessions_checked={len(tariff_checks)}")
            rows_sum = sum(float(x["kwh"]) for x in analytics["energy"]["by_vehicle"])
            failures += not check("analytics energy equals row sum", math.isclose(rows_sum, analytics["energy"]["total_kwh"], abs_tol=.02), f"total={analytics['energy']['total_kwh']} rows={rows_sum}")
    print(f"AUDIT RESULT | {'FAIL' if failures else 'PASS'} | failed_checks={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
