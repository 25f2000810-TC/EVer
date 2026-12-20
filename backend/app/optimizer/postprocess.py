"""One-stop SoC post-pass for routes returned by RoutingModel."""
from datetime import datetime, timezone
from ..core.advisor import advise
from ..core.calc import (energy_kwh, haversine_km, ledger_values, relative_wear_score, speed_kmph,
                         time_of_day_tariff, wear_cost_inr, carbon_g_per_kwh)
from ..services.osrm import cached_distance_km


def _remaining_leg_stats(stops, start_idx, delivery_map, vd, cfg, road_km):
    remaining_stops = stops[start_idx + 1:]
    ids = [int(s["ref_id"]) for s in remaining_stops if s.get("type") == "delivery" and s.get("ref_id")]
    load = sum(delivery_map[i].payload_kg for i in ids if i in delivery_map)
    pos = (stops[start_idx]["latitude"], stops[start_idx]["longitude"])
    energy = 0.0
    distance = 0.0
    rem_load = load
    for s in remaining_stops:
        point = (s["latitude"], s["longitude"])
        dist = road_km(pos, point)
        distance += dist
        energy += energy_kwh(dist, vd, rem_load, cfg)
        if s.get("type") == "delivery" and s.get("ref_id"):
            d = delivery_map.get(int(s["ref_id"]))
            if d:
                rem_load = max(0.0, rem_load - d.payload_kg)
        pos = point
    return remaining_stops, ids, load, distance, energy


def _recompute_stop_timeline(stops, vehicle, delivery_map, cfg, road_km, charge_stop_idx, stop_minutes, soc_added_energy_kwh):
    usable = max(0.001, vehicle.battery_capacity_kwh * (vehicle.soh if vehicle.soh is not None else 1.0))
    vd = {
        "battery_capacity_kwh": vehicle.battery_capacity_kwh,
        "soh_percent": (vehicle.soh if vehicle.soh is not None else 1.0) * 100,
        "consumption_kwh_per_km": vehicle.consumption_kwh_per_km,
        "range_km": vehicle.range_km,
        "payload_capacity_kg": vehicle.payload_capacity_kg,
        "category": vehicle.category,
        "subtype": vehicle.subtype,
    }
    speed = speed_kmph(vd, cfg)
    delivery_ids = [int(s["ref_id"]) for s in stops if s.get("type") == "delivery" and s.get("ref_id")]
    rem_load = sum(delivery_map[i].payload_kg for i in delivery_ids if i in delivery_map)
    soc_now = float(vehicle.soc)
    total_dist = 0.0
    total_energy = 0.0
    elapsed = 0.0

    stops[0]["eta_minutes"] = 0.0
    stops[0]["soc_arrival_percent"] = round(soc_now * 100, 2)
    stops[0]["soc_departure_percent"] = round(soc_now * 100, 2)

    for i in range(1, len(stops)):
        prev = stops[i - 1]
        cur = stops[i]
        dist = road_km((prev["latitude"], prev["longitude"]), (cur["latitude"], cur["longitude"]))
        leg_energy = energy_kwh(dist, vd, rem_load, cfg)
        leg_minutes = dist / speed * 60.0
        total_dist += dist
        total_energy += leg_energy
        elapsed += leg_minutes
        soc_now = max(0.0, soc_now - leg_energy / usable)
        soc_arr_pct = round(soc_now * 100, 2)
        cur["soc_arrival_percent"] = soc_arr_pct

        if i == charge_stop_idx:
            elapsed += stop_minutes
            soc_now = min(1.0, soc_now + soc_added_energy_kwh / usable)
            cur["soc_departure_percent"] = round(soc_now * 100, 2)
            cur["eta_minutes"] = round(elapsed, 2)
        elif cur.get("type") == "delivery":
            d = delivery_map.get(int(cur["ref_id"])) if cur.get("ref_id") else None
            if d:
                elapsed += float(d.service_minutes or 0)
                rem_load = max(0.0, rem_load - d.payload_kg)
            cur["soc_departure_percent"] = soc_arr_pct
            cur["eta_minutes"] = round(elapsed, 2)
        else:
            cur["soc_departure_percent"] = None
            cur["eta_minutes"] = round(elapsed, 2)

    return total_dist, total_energy, elapsed


def postprocess_route(route, vehicle, delivery_map, depot, stations, cfg, reserve_fraction):
    """Insert one feasible charge/swap to resolve a reserve breach; return a delivery to drop if none."""
    reserve_pct = reserve_fraction * 100
    usable = vehicle.battery_capacity_kwh * (vehicle.soh if vehicle.soh is not None else 1.0)
    stops = route["stops"]
    breach = next(
        (
            i for i, s in enumerate(stops)
            if i > 0 and s.get("soc_arrival_percent") is not None and s["soc_arrival_percent"] < reserve_pct
        ),
        None,
    )
    if breach is None:
        final_soc = stops[-1].get("soc_arrival_percent") if stops else None
        if final_soc is not None:
            route["energy"]["arrival_soc_percent"] = round(final_soc, 2)
        route["energy"]["reserve_satisfied"] = all(
            s.get("soc_arrival_percent") is None or s["soc_arrival_percent"] >= reserve_pct
            for s in stops[1:]
        )
        return None

    factor = float(cfg.get("circuity_factor", 1.3))

    def road_km(a, b):
        cached = cached_distance_km(a, b)
        return cached if cached is not None else haversine_km(*a, *b) * factor

    base_vd = {
        "battery_capacity_kwh": vehicle.battery_capacity_kwh,
        "soh_percent": (vehicle.soh if vehicle.soh is not None else 1.0) * 100,
        "consumption_kwh_per_km": vehicle.consumption_kwh_per_km,
        "range_km": vehicle.range_km,
        "payload_capacity_kg": vehicle.payload_capacity_kg,
        "category": vehicle.category,
        "subtype": vehicle.subtype,
        "connector_type": vehicle.connector_type,
        "charging_power_kw": vehicle.charging_power_kw,
        "swap_compatible": vehicle.swap_compatible,
        "swap_network": vehicle.swap_network,
    }

    chosen_plan = None
    last_advisor = None
    last_ids = []

    # Search backward from the stop right before the breach to the depot so return-leg
    # breaches can still stop earlier at a reachable station.
    for insert_idx in range(breach - 1, -1, -1):
        prior = stops[insert_idx]
        origin = (prior["latitude"], prior["longitude"])
        remaining_stops, ids, load, rem_dist, rem_energy = _remaining_leg_stats(
            stops, insert_idx, delivery_map, base_vd, cfg, road_km
        )
        if not remaining_stops:
            continue
        destination = (remaining_stops[-1]["latitude"], remaining_stops[-1]["longitude"])
        vd = {**base_vd, "current_soc_percent": prior.get("soc_departure_percent") or 0}
        deadlines = []
        for delivery_id in ids:
            delivery = delivery_map.get(delivery_id)
            if delivery and delivery.deadline_at:
                deadline = (
                    delivery.deadline_at
                    if delivery.deadline_at.tzinfo
                    else delivery.deadline_at.replace(tzinfo=timezone.utc)
                )
                deadlines.append((deadline - datetime.now(timezone.utc)).total_seconds() / 60 - prior.get("eta_minutes", 0))
        slack = min(deadlines) if deadlines else None

        advisor = advise(
            vd,
            {
                "usable_kwh": usable,
                "current_soc_percent": vd["current_soc_percent"],
                "reserve_soc_percent": reserve_pct,
                "energy_kwh": rem_energy,
                "route_distance_km": rem_dist,
                "current_location": origin,
                "destination": destination,
                "deadline_slack_minutes": slack,
            },
            stations,
            cfg,
        )
        if last_advisor is None:
            last_advisor = advisor
            last_ids = ids
        if advisor.get("chosen") and advisor["chosen"] != "continue":
            option = next(
                (o for o in advisor["options"] if o["feasible"] and o["type"] == advisor["chosen"]),
                None,
            )
            station = next((s for s in stations if option and s["id"] == option["station_id"]), None)
            if option and station:
                chosen_plan = (insert_idx, advisor, option, station, vd, load)
                break

    if chosen_plan is None:
        route["energy_advisor"] = last_advisor
        candidate_ids = last_ids or list(route.get("delivery_ids", []))
        candidates = [delivery_map[i] for i in candidate_ids if i in delivery_map]
        if not candidates:
            return None
        costliest = max(candidates, key=lambda d: (d.payload_kg, d.id))
        return {
            "delivery_id": costliest.id,
            "reason_codes": ["NO_COMPATIBLE_STATION"],
            "reasons": ["No feasible charge or swap option can preserve the reserve for this route."],
        }

    insert_idx, advisor, option, station, vd, load = chosen_plan
    route["energy_advisor"] = advisor
    prior = stops[insert_idx]
    origin = (prior["latitude"], prior["longitude"])
    to_station = road_km(origin, (station["latitude"], station["longitude"]))
    station_energy = energy_kwh(to_station, vd, load, cfg)
    soc_arrival = max(0.0, vd["current_soc_percent"] - station_energy / max(usable, 0.001) * 100)
    soc_departure = min(100.0, soc_arrival + option["energy_kwh"] / max(usable, 0.001) * 100)
    if advisor["chosen"] == "charge":
        power = min(float(station.get("power_kw") or 7), float(vehicle.charging_power_kw or 7))
        stop_minutes = option["energy_kwh"] / max(0.1, power * float(cfg.get("charge_effective_power_factor", 0.8))) * 60
    else:
        stop_minutes = float(cfg.get("swap_time_min", 3))

    stop = {
        "type": advisor["chosen"],
        "ref_id": str(station["id"]),
        "latitude": station["latitude"],
        "longitude": station["longitude"],
        "eta_minutes": 0.0,
        "soc_arrival_percent": round(soc_arrival, 2),
        "soc_departure_percent": round(soc_departure, 2),
    }
    insert_at = insert_idx + 1
    stops.insert(insert_at, stop)

    total_dist, total_energy, total_minutes = _recompute_stop_timeline(
        stops, vehicle, delivery_map, cfg, road_km, insert_at, stop_minutes, option["energy_kwh"]
    )
    actual_stop = stops[insert_at]
    charge_stop = {
        "station_id": station["id"],
        "name": station["name"],
        "latitude": station["latitude"],
        "longitude": station["longitude"],
        "type": station["type"],
        "operator": station.get("operator"),
        "connector_types": station.get("connector_types", []),
        "connector_compatible": (None if not vd.get("connector_type") or not [c for c in station.get("connector_types", []) if c not in ("unknown", "other")] else bool(vd.get("connector_type") in station.get("connector_types", []))),
        "availability": station["availability"],
        "availability_as_of": station.get("availability_as_of"),
        "source": station["source"],
        "source_url": station.get("source_url"),
        "warning": option.get("warning"),
        "detour_km": option["detour_km"],
        "estimated_charge_minutes": round(stop_minutes, 2),
        "soc_arrival_percent": actual_stop["soc_arrival_percent"],
        "soc_departure_percent": actual_stop["soc_departure_percent"],
    }
    route["charging_stops"].append(charge_stop)

    final_soc = stops[-1].get("soc_arrival_percent") if stops else None
    route["route"]["distance_km"] = round(total_dist, 3)
    route["route"]["duration_minutes"] = round(total_minutes, 2)
    route["energy"]["estimated_kwh"] = round(total_energy, 3)
    if final_soc is not None:
        route["energy"]["arrival_soc_percent"] = round(final_soc, 2)
    route["energy"]["reserve_satisfied"] = all(
        s.get("soc_arrival_percent") is None or s["soc_arrival_percent"] >= reserve_pct
        for s in stops[1:]
    )

    vd["current_soc_percent"] = route["energy"]["start_soc_percent"]
    wear = relative_wear_score(total_energy, vd, cfg)
    route["ledger"] = ledger_values(total_energy, wear, total_minutes, 0, cfg)
    tariff=time_of_day_tariff(cfg)
    raw_wear_cost=wear_cost_inr(wear,cfg)
    route["_comparison_unrounded"]={
        "total_inr":total_energy*tariff+raw_wear_cost+total_minutes*float(cfg.get("c_time_inr_per_min",2.0)),
        "relative_wear_score":wear,"duration_minutes":total_minutes,"energy_kwh":total_energy,
        "distance_km":total_dist,"co2_g":total_energy*carbon_g_per_kwh(cfg),
    }
    route["battery_life"]["relative_wear_score"] = round(wear, 3)
    route["battery_life"]["wear_cost_inr"] = route["ledger"]["wear_inr"]
    return None
