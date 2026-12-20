"""Shared Standard vs EVer comparison built from optimizer ledger rows."""
from __future__ import annotations


def fleet_totals(result: dict) -> dict[str, float]:
    routes = result.get("routes") or []
    summary = {}
    for key, route_key in (("total_inr", "total_inr"), ("relative_wear_score", "relative_wear_score"),
                           ("duration_minutes", "duration_minutes"), ("energy_kwh", "estimated_kwh"),
                           ("distance_km", "distance_km"), ("co2_g", "co2_g")):
        values = []
        for route in routes:
            exact=(route.get("_comparison_unrounded") or {}).get(key)
            if exact is not None:
                values.append(float(exact))
                continue
            if key in ("total_inr", "co2_g"):
                value = (route.get("ledger") or {}).get(route_key)
            elif key == "relative_wear_score":
                value = (route.get("battery_life") or {}).get(route_key)
            elif key in ("duration_minutes", "distance_km"):
                value = (route.get("route") or {}).get(route_key)
            else:
                value = (route.get("energy") or {}).get(route_key)
            if value is not None:
                values.append(float(value))
        summary[key] = sum(values)
    return summary


def compare_fleets(standard: dict, evision: dict) -> dict:
    """Positive values mean EVer is higher; values are rounded only at response construction."""
    a, b = fleet_totals(standard), fleet_totals(evision)
    changed = sorted({int(r["vehicle_id"]) for r in standard.get("routes", [])} |
                     {int(r["vehicle_id"]) for r in evision.get("routes", [])})
    std_assign = {int(r["vehicle_id"]): sorted(r.get("delivery_ids", [])) for r in standard.get("routes", [])}
    ev_assign = {int(r["vehicle_id"]): sorted(r.get("delivery_ids", [])) for r in evision.get("routes", [])}
    changed = [vid for vid in changed if std_assign.get(vid) != ev_assign.get(vid)]
    d = {key: b[key] - a[key] for key in a}
    explanation = ["same assignment: no difference for this input"] if not changed else [
        "Standard and EVer were scored from the same route ledger; EVer uses its wear-aware assignment objective."]
    return {
        "delta_total_inr": round(d["total_inr"], 2),
        "delta_relative_wear": round(d["relative_wear_score"], 2),
        "delta_minutes": round(d["duration_minutes"], 2),
        "changed_vehicle_ids": changed,
        "explanations": explanation,
        "totals": {key: {"standard": a[key], "evision": b[key], "delta": d[key]} for key in a},
    }
