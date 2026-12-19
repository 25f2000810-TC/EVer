import math
from datetime import datetime, timezone


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    radius_km = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius_km * math.asin(math.sqrt(a))


def speed_category(vehicle: dict) -> str:
    subtype = vehicle.get("subtype")
    if subtype in ("scooter", "motorcycle"):
        return "2W"
    if subtype == "cargo_two_wheeler":
        return "cargo2W"
    if vehicle.get("category") == "four_wheeler":
        return "4W"
    return "2W"


def speed_kmph(vehicle: dict, cfg: dict) -> float:
    speeds = cfg.get("speed_kmph", {})
    value = float(speeds.get(speed_category(vehicle), speeds.get("2W", 25)))
    return value if math.isfinite(value) and value > 0 else 25.0


def consumption_kwh_per_km(vehicle: dict) -> float:
    value = vehicle.get("consumption_kwh_per_km")
    if value is not None:
        value = float(value)
        if math.isfinite(value) and value > 0:
            return value
    capacity = float(vehicle.get("battery_capacity_kwh") or 0)
    range_km = vehicle.get("range_km")
    if range_km and range_km > 0 and capacity > 0:
        return capacity / float(range_km)
    subtype = vehicle.get("subtype")
    if subtype == "cargo_two_wheeler":
        return 0.063
    if vehicle.get("category") == "four_wheeler":
        return 0.19
    return 0.05


def load_factor(payload_kg: float, capacity_kg: float, cfg: dict) -> float:
    k = max(0.0, float(cfg.get("load_factor_k", 0.2)))
    if capacity_kg and capacity_kg > 0 and payload_kg > 0:
        # Do not extrapolate past rated payload; capacity violations are handled
        # by fleet feasibility checks rather than making energy unbounded.
        return 1.0 + k * min(1.0, payload_kg / capacity_kg)
    return 1.0


def usable_kwh(vehicle: dict) -> float:
    soh = vehicle.get("soh_percent")
    health = clamp(float(soh) / 100.0) if soh is not None else 1.0
    capacity = float(vehicle.get("battery_capacity_kwh") or 0)
    return max(0.0, capacity) * health


def energy_kwh(distance_km: float, vehicle: dict, payload_kg: float, cfg: dict) -> float:
    capacity = float(vehicle.get("payload_capacity_kg") or 0)
    distance = max(0.0, float(distance_km))
    return distance * consumption_kwh_per_km(vehicle) * load_factor(payload_kg, capacity, cfg)


def relative_wear_score(energy: float, vehicle: dict, cfg: dict) -> float:
    usable = usable_kwh(vehicle)
    if usable <= 0:
        return 0.0
    soh_pct = vehicle.get("soh_percent")
    soh = (float(soh_pct) / 100.0) if soh_pct is not None else 1.0
    dod = clamp(energy / usable, 0.0, 1.0)
    wear_cfg = cfg.get("wear", {})
    a = float(wear_cfg.get("a", 2.0))
    b = float(wear_cfg.get("b", 3.0))
    return energy * (1.0 + a * (1.0 - soh) + b * dod * dod)


def wear_cost_inr(wear_score: float, cfg: dict) -> float:
    pack_cost = float(cfg.get("pack_cost_inr_per_kwh", 12000))
    cycles = float(cfg.get("rated_equivalent_cycles", 1500))
    if not math.isfinite(cycles) or cycles <= 0:
        cycles = 1500.0
    return wear_score * (pack_cost / cycles)


def time_of_day_tariff(cfg: dict, hour: int | None = None) -> float:
    tariffs = cfg.get("tariff_inr_per_kwh", {})
    standard = float(tariffs.get("standard", 8.0))
    if hour is None:
        return standard
    hours = cfg.get("tariff_hours", {})
    peak = hours.get("peak", [18, 22])
    offpeak = hours.get("offpeak", [22, 6])
    if peak[0] <= hour < peak[1]:
        return float(tariffs.get("peak", standard))
    if hour >= offpeak[0] or hour < offpeak[1]:
        return float(tariffs.get("offpeak", standard))
    return standard


def carbon_g_per_kwh(cfg: dict, hour: int | None = None) -> float:
    carbon = cfg.get("carbon_g_per_kwh", {})
    if hour is not None and str(hour) in carbon:
        return float(carbon[str(hour)])
    return float(carbon.get("default", 700))


def ledger_values(energy: float, wear_score: float, duration_min: float, late_min: float, cfg: dict, hour: int | None = None) -> dict:
    energy_inr = energy * time_of_day_tariff(cfg, hour)
    wear_inr = wear_cost_inr(wear_score, cfg)
    time_inr = duration_min * float(cfg.get("c_time_inr_per_min", 2.0))
    late_penalty_inr = max(0.0, late_min) * float(cfg.get("late_penalty_inr_per_min", 10.0))
    # Ledger totals must reconcile exactly to the paise-rounded components users see.
    energy_inr = round(energy_inr, 2)
    wear_inr = round(wear_inr, 2)
    time_inr = round(time_inr, 2)
    late_penalty_inr = round(late_penalty_inr, 2)
    total = energy_inr + wear_inr + time_inr + late_penalty_inr
    return {
        "energy_inr": round(energy_inr, 2),
        "wear_inr": round(wear_inr, 2),
        "time_inr": round(time_inr, 2),
        "late_penalty_inr": round(late_penalty_inr, 2),
        "total_inr": round(total, 2),
        "co2_g": round(energy * carbon_g_per_kwh(cfg, hour), 2),
        "assumptions_version": str(cfg.get("config_version", "demo-0.1")),
    }


def parse_deadline(value) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def deadline_slack_minutes(deadline, duration_min: float, start: datetime | None = None) -> float | None:
    deadline_dt = parse_deadline(deadline)
    if deadline_dt is None:
        return None
    start_dt = start or datetime.now(timezone.utc)
    if start_dt.tzinfo is None:
        start_dt = start_dt.replace(tzinfo=timezone.utc)
    return (deadline_dt - start_dt).total_seconds() / 60.0 - duration_min


def line_geometry(points: list[tuple[float, float]]) -> dict | None:
    if len(points) < 2:
        return None
    return {"type": "LineString", "coordinates": [[lon, lat] for lat, lon in points]}
