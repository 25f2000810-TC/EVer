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


def audit_advisor_options(label, options, cfg):
    options = list(options)
    wear_rate = float(cfg.get("pack_cost_inr_per_kwh", 12000)) / max(1.0, float(cfg.get("rated_equivalent_cycles", 1500)))
    carbon = float(cfg.get("carbon_g_per_kwh", {}).get("default", 700))
    balanced, energy_ok, wear_ok, carbon_ok = True, True, True, True
    for option in options:
        components = sum(float(option.get(k) or 0) for k in ("energy_inr", "wear_inr", "time_inr", "late_penalty_inr"))
        total = option.get("total_inr")
        balanced &= total is not None and math.isclose(float(total), components, abs_tol=.01)
        energy = float(option.get("energy_kwh") or 0)
        tariff = float(option.get("tariff_inr_per_kwh") or cfg.get("tariff_inr_per_kwh", {}).get("standard", 8.0))
        energy_ok &= math.isclose(float(option.get("energy_inr") or 0), energy * tariff, abs_tol=.03)
        if option.get("relative_wear_score") is not None:
            wear_ok &= math.isclose(float(option.get("wear_inr") or 0), float(option["relative_wear_score"]) * wear_rate, abs_tol=.06)
        carbon_ok &= math.isclose(float(option.get("co2_g") or 0), energy * carbon, abs_tol=1.0)
    failures = sum((
        not check(f"{label} ledger totals balance", balanced, f"options={len(options)}"),
        not check(f"{label} energy formula units", energy_ok, f"options={len(options)}"),
        not check(f"{label} wear formula units", wear_ok, f"options={len(options)}; rate={wear_rate}"),
        not check(f"{label} CO2 formula units", carbon_ok, f"options={len(options)}; carbon_g_per_kwh={carbon}"),
    ))
    return failures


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
                cfg = load_config()
                energy_kwh = float((route.get("energy") or {}).get("estimated_kwh") or 0)
                tariff = float(cfg.get("tariff_inr_per_kwh", {}).get("standard", 8.0))
                carbon = float(cfg.get("carbon_g_per_kwh", {}).get("default", 700.0))
                failures += not check(f"{name} vehicle {route['vehicle_id']} energy ledger units", math.isclose(float(ledger.get("energy_inr") or 0), energy_kwh * tariff, abs_tol=.03), f"energy_kwh={energy_kwh}; tariff={tariff}; energy_inr={ledger.get('energy_inr')}")
                wear_score = float((route.get("battery_life") or {}).get("relative_wear_score") or 0)
                wear_rate = float(cfg.get("pack_cost_inr_per_kwh", 12000)) / max(1.0, float(cfg.get("rated_equivalent_cycles", 1500)))
                failures += not check(f"{name} vehicle {route['vehicle_id']} wear ledger units", math.isclose(float(ledger.get("wear_inr") or 0), wear_score * wear_rate, abs_tol=.05), f"relative_wear_score={wear_score}; wear_rate={wear_rate}; wear_inr={ledger.get('wear_inr')}")
                failures += not check(f"{name} vehicle {route['vehicle_id']} CO2 ledger units", math.isclose(float(ledger.get("co2_g") or 0), energy_kwh * carbon, abs_tol=1.0), f"energy_kwh={energy_kwh}; carbon_g_per_kwh={carbon}; co2_g={ledger.get('co2_g')}")
                soc = (route.get("energy") or {}).get("arrival_soc_percent")
                failures += not check(f"{name} vehicle {route['vehicle_id']} arrival SoC bounds", soc is None or 0 <= float(soc) <= 100, f"arrival_soc={soc}")
                finite_values=[value for block in (route.get("ledger"),route.get("energy"),route.get("route"),route.get("battery_life")) if block for value in block.values() if isinstance(value,(int,float))]
                failures += not check(f"{name} vehicle {route['vehicle_id']} finite nonnegative metrics", all(math.isfinite(float(v)) and float(v)>=0 for v in finite_values), f"numeric_values={len(finite_values)}")
        cfg = load_config()
        route_detail = client.post("/api/route/recommend", headers=headers, json={
            "origin": {"latitude": 23.1815, "longitude": 79.9864, "label": "Depot"},
            "destination": {"latitude": 23.66762, "longitude": 80.06462, "label": "Bahoriband"},
            "payload_kg": 150, "priority": "normal", "vehicle_ids": [1, 3, 4, 5],
            "mode": "ever", "allow_charging_stops": True})
        failures += not check("route detail ledger returned", route_detail.status_code == 200, f"HTTP={route_detail.status_code}")
        if route_detail.status_code == 200:
            detail = route_detail.json()
            tariff_standard = float(cfg.get("tariff_inr_per_kwh", {}).get("standard", 8.0))
            carbon_default = float(cfg.get("carbon_g_per_kwh", {}).get("default", 700.0))
            wear_rate = float(cfg.get("pack_cost_inr_per_kwh", 12000)) / max(1.0, float(cfg.get("rated_equivalent_cycles", 1500)))
            ledger_rows = [(f"vehicle ranking {x.get('vehicle_id')}", x, float(x.get("energy_kwh") or 0), x.get("relative_wear_score")) for x in detail.get("vehicle_rankings", [])]
            if detail.get("ledger"):
                ledger_rows.append(("selected route", detail["ledger"], float((detail.get("energy") or {}).get("estimated_kwh") or 0), (detail.get("battery_life") or {}).get("relative_wear_score")))
            for label, ledger, energy, wear_score in ledger_rows:
                components = sum(float(ledger.get(k) or 0) for k in ("energy_inr", "wear_cost_inr" if "wear_cost_inr" in ledger else "wear_inr", "time_inr", "late_penalty_inr"))
                total = ledger.get("total_inr")
                failures += not check(f"{label} total ledger exists and balances", total is not None and math.isclose(float(total), components, abs_tol=.01), f"total={total}; components={components}")
                wear_inr = float(ledger.get("wear_cost_inr", ledger.get("wear_inr", 0)) or 0)
                if wear_score is not None:
                    failures += not check(f"{label} wear formula units", math.isclose(wear_inr, float(wear_score) * wear_rate, abs_tol=.06), f"score={wear_score}; rate={wear_rate}; wear_inr={wear_inr}")
                energy_inr = float(ledger.get("energy_inr") or 0)
                failures += not check(f"{label} energy formula units", math.isclose(energy_inr, energy * tariff_standard, abs_tol=.03), f"energy_kwh={energy}; tariff={tariff_standard}; energy_inr={energy_inr}")
                if ledger.get("co2_g") is not None:
                    failures += not check(f"{label} CO2 formula units", math.isclose(float(ledger["co2_g"]), energy * carbon_default, abs_tol=1.0), f"energy_kwh={energy}; carbon={carbon_default}; co2_g={ledger['co2_g']}")
            failures += audit_advisor_options("route recommendation advisor", (detail.get("energy_advisor") or {}).get("options", []), cfg)
        scenarios = client.get("/api/scenarios", headers=headers).json().get("items", [])
        scenario_c = next((x for x in scenarios if x.get("id") == "C"), None)
        advisor_detail = client.post("/api/route/recommend", headers=headers, json=scenario_c["route_request"]) if scenario_c else None
        failures += not check("scenario C advisor route returned", advisor_detail is not None and advisor_detail.status_code == 200, f"HTTP={advisor_detail.status_code if advisor_detail is not None else 'missing scenario'}")
        if advisor_detail is not None and advisor_detail.status_code == 200:
            options = advisor_detail.json().get("energy_advisor", {}).get("options", [])
            failures += not check("scenario C advisor options returned", bool(options), f"option_types={[x.get('type') for x in options]}")
            failures += audit_advisor_options("scenario C advisor", options, cfg)
        for fleet_name, fleet in (("standard", standard), ("evision", evision)):
            advisor_options = []
            for route in fleet.get("routes", []):
                advisor_options.extend((route.get("energy_advisor") or {}).get("options", []))
            failures += audit_advisor_options(f"{fleet_name} advisor options", advisor_options, cfg)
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
