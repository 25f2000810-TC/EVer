"""Route planning endpoints; road distance is OSRM/cache backed and time uses vehicle speed."""
from datetime import datetime, timezone
import json
from types import SimpleNamespace
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..config import load_config
from ..core.calc import (haversine_km, energy_kwh, relative_wear_score, wear_cost_inr,
                         ledger_values, line_geometry, speed_kmph, consumption_kwh_per_km,
                         time_of_day_tariff)
from ..core.advisor import advise
from ..db import get_db
from ..models import Delivery, OptimizationRun, Station, User, Vehicle
from ..optimizer.solver import solve as solve_routes
from ..optimizer.compare import compare_fleets
from ..optimizer.postprocess import postprocess_route
from ..schemas import (OptimizeRequest, OptimizeResponse, RouteRecommendRequest,
                       RouteRecommendResponse, BreakevenResponse, WhatIfRequest,
                       WhatIfResponse, WhatIfSetVehicle, WhatIfStationUnavailable,
                       WhatIfAddDelivery, WhatIfScalePayload, ScenariosResponse)
from ..security import ApiError, current_user
from ..serializers import to_station, to_vehicle, to_delivery
from ..services.osrm import build_distance_matrix, route_geometry, cached_distance_km
from ..services import DEFAULT_DEPOT

router = APIRouter()
RESERVE = 15.0


def _point(lat, lon, label=None):
    return {"latitude": float(lat), "longitude": float(lon), "label": label}


def _vehicle_dict(v):
    return {"id": v.id, "display_name": v.display_name, "category": v.category, "subtype": v.subtype,
            "battery_capacity_kwh": v.battery_capacity_kwh, "current_soc_percent": v.soc * 100,
            "soh_percent": v.soh * 100 if v.soh is not None else 100,
            "range_km": v.range_km, "consumption_kwh_per_km": v.consumption_kwh_per_km,
            "charging_power_kw":v.charging_power_kw,
            "payload_capacity_kg": v.payload_capacity_kg, "availability": v.availability,
            "connector_type": v.connector_type, "swap_compatible": v.swap_compatible,
            "swap_network": v.swap_network}


def _station_data(row):
    from ..core.station_trust import station_trust
    reports = list(getattr(row, "trust_reports", []) or [])
    verifications = list(getattr(row, "verifications", []) or [])
    return {**to_station(row), **station_trust(row, reports, verifications, load_config())}


def _trip(v, origin, destination, payload, cfg, reserve_pct=RESERVE):
    vd = _vehicle_dict(v)
    raw = haversine_km(origin[0], origin[1], destination[0], destination[1])
    distance = raw * float(cfg.get("circuity_factor", 1.3))
    duration = distance / speed_kmph(vd, cfg) * 60
    energy = energy_kwh(distance, vd, payload, cfg)
    usable = vd["battery_capacity_kwh"] * vd["soh_percent"] / 100
    remaining = usable * vd["current_soc_percent"] / 100 - energy
    margin = usable * reserve_pct / 100
    feasible = remaining >= margin and payload <= vd["payload_capacity_kg"] and v.availability == "available"
    return vd, distance, duration, energy, usable, remaining, feasible


def _reasons(vd, payload, remaining, margin, duration, deadline, origin, destination, cfg):
    codes, reasons = [], []
    if payload > vd["payload_capacity_kg"]:
        codes.append("PAYLOAD_TOO_HEAVY"); reasons.append("Payload exceeds vehicle capacity.")
    if vd["availability"] != "available":
        codes.append("VEHICLE_UNAVAILABLE"); reasons.append("Vehicle is not available.")
    if remaining < margin:
        codes.append("BELOW_RESERVE" if remaining > 0 else "NO_BATTERY_RANGE")
        reasons.append("Trip would finish below the battery reserve.")
    if deadline:
        dt = deadline if deadline.tzinfo else deadline.replace(tzinfo=timezone.utc)
        if duration > max(0, (dt - datetime.now(timezone.utc)).total_seconds() / 60):
            codes.append("DEADLINE_MISSED"); reasons.append("Estimated travel time exceeds the deadline slack.")
    return codes, reasons


def _station_rows(db, origin, destination, vehicle):
    rows = db.query(Station).all()
    out = []
    for row in rows:
        item = _station_data(row)
        d1 = haversine_km(*origin, row.latitude, row.longitude)
        d2 = haversine_km(row.latitude, row.longitude, *destination)
        connectors = [c for c in (row.connector_types or []) if c not in ("unknown", "other")]
        compatible = (row.type == "swap" and bool(vehicle.swap_compatible and vehicle.swap_network and vehicle.swap_network in (row.swap_networks or []))) or (
            row.type == "charger" and (None if not vehicle.connector_type or not connectors else vehicle.connector_type in connectors))
        out.append(({**item, "connector_compatible": compatible}, d1 + d2))
    out.sort(key=lambda pair: pair[1])
    return [item for item, _ in out[:10]]


def _advisor(vehicle, energy, usable, stations, cfg, origin=(0,0), destination=(0,0), reserve_pct=15, deadline_slack=None):
    vd=_vehicle_dict(vehicle)
    return advise(vd,{"usable_kwh":usable,"current_soc_percent":vehicle.soc*100,
       "reserve_soc_percent":reserve_pct,"energy_kwh":energy,"current_location":origin,
       "destination":destination,"deadline_slack_minutes":deadline_slack},stations,cfg)


def _single_route_objective(candidate, mode, objective, cfg):
    """Return the assignment objective; reported ledger totals remain identical across modes."""
    _, _, _, distance, minutes, _, _, _, _, ledger, _ = candidate
    distance_weight = 3 if objective == "distance" else 1
    time_weight = 3 if objective == "time" else 1
    energy_weight = 3 if objective == "energy" else 1
    base = (distance * float(cfg.get("c_dist_inr_per_km", 1.0)) * distance_weight
            + minutes * float(cfg.get("c_time_inr_per_min", 2.0)) * time_weight
            + ledger["energy_inr"] * energy_weight)
    if mode == "ever":
        wear_weight = 5 if objective == "battery_wear" else 1
        base += ledger["wear_inr"] * wear_weight
    return base


def _compute_single_route(origin, dest, load, reserve, deadline_at, objective, mode, allow_charging_stops, vehicles, stations_db, cfg):
    routing_points = [origin, dest] + [(float(s.latitude), float(s.longitude)) for s in stations_db]
    matrix, matrix_sources, matrix_source = build_distance_matrix(routing_points, cfg.get("circuity_factor", 1.3))
    base_dist = matrix[0][1]
    base_geometry, base_geometry_source, base_routed_km = route_geometry([origin, dest])
    if base_routed_km is not None and matrix_source in ("haversine",):
        base_dist = base_routed_km
        base_dist_source = "osrm" if base_geometry_source == "osrm" else "cache"
    else:
        base_dist_source = matrix_sources[0][1] if len(matrix_sources) > 0 and len(matrix_sources[0]) > 1 else "estimated"

    def _station_list_for(v):
        out = []
        for row in stations_db:
            item = _station_data(row)
            d1 = haversine_km(*origin, row.latitude, row.longitude)
            d2 = haversine_km(row.latitude, row.longitude, *dest)
            connectors = [c for c in (row.connector_types or []) if c not in ("unknown", "other")]
            compatible = (row.type == "swap" and bool(v.swap_compatible and v.swap_network and v.swap_network in (row.swap_networks or []))) or (
                row.type == "charger" and (None if not v.connector_type or not connectors else v.connector_type in connectors)
            )
            out.append(({**item, "connector_compatible": compatible}, d1 + d2))
        out.sort(key=lambda pair: pair[1])
        return [item for item, _ in out[:10]]

    rankings = []
    candidates = []
    details_by_vehicle = {}
    slack = None
    if deadline_at:
        dt = deadline_at if deadline_at.tzinfo else deadline_at.replace(tzinfo=timezone.utc)
        slack = max(0, (dt - datetime.now(timezone.utc)).total_seconds() / 60)

    for v in vehicles:
        vd = _vehicle_dict(v)
        dist = float(base_dist)
        mins = dist / speed_kmph(vd, cfg) * 60
        energy = energy_kwh(dist, vd, load, cfg)
        usable = vd["battery_capacity_kwh"] * vd["soh_percent"] / 100
        remaining = usable * vd["current_soc_percent"] / 100 - energy
        feasible = remaining >= usable * reserve / 100 and load <= vd["payload_capacity_kg"] and v.availability == "available"
        codes, reasons = _reasons(vd, load, remaining, usable * reserve / 100, mins, deadline_at, origin, dest, cfg)
        stations = _station_list_for(v)
        advisor = _advisor(v, energy, usable, stations, cfg, origin, dest, reserve, slack)
        charging_stops = []
        arrival_soc_pct = round(max(0, remaining / usable * 100), 2) if usable else None
        route_dist = dist
        route_mins = mins
        route_energy = energy
        route_geom = base_geometry
        route_geom_source = base_geometry_source
        route_dist_source = base_dist_source

        assisted = bool(allow_charging_stops and advisor["required"] and advisor["chosen"] in ("charge", "swap"))
        if assisted:
            opt = next((o for o in advisor["options"] if o["feasible"] and o["type"] == advisor["chosen"]), None)
            station = next((s for s in stations if opt and s["id"] == opt["station_id"]), None)
            if opt and station:
                into = cached_distance_km(origin, (station["latitude"], station["longitude"]))
                if into is None:
                    into = haversine_km(*origin, station["latitude"], station["longitude"]) * float(cfg.get("circuity_factor", 1.3))
                out_leg = cached_distance_km((station["latitude"], station["longitude"]), dest)
                if out_leg is None:
                    out_leg = haversine_km(station["latitude"], station["longitude"], *dest) * float(cfg.get("circuity_factor", 1.3))
                station_energy = energy_kwh(into, vd, load, cfg)
                out_energy = energy_kwh(out_leg, vd, load, cfg)
                soc_arr = max(0.0, v.soc * 100 - 100 * station_energy / max(usable, 0.001))
                soc_dep = min(100.0, soc_arr + 100 * opt["energy_kwh"] / max(usable, 0.001))
                power = min(float(station.get("power_kw") or 7), float(v.charging_power_kw or 7))
                stop_minutes = (
                    opt["energy_kwh"] / max(0.1, power * float(cfg.get("charge_effective_power_factor", 0.8))) * 60
                    if opt["type"] == "charge"
                    else float(cfg.get("swap_time_min", 3))
                )
                charging_stops = [{
                    "station_id": station["id"],
                    "name": station["name"],
                    "latitude": station["latitude"],
                    "longitude": station["longitude"],
                    "type": station["type"],
                    "operator": station["operator"],
                    "connector_types": station["connector_types"],
                    "connector_compatible": station.get("connector_compatible"),
                    "availability": station["availability"],
                    "availability_as_of": station["availability_as_of"],
                    "source": station["source"],
                    "source_url": station.get("source_url"),
                    "warning": opt.get("warning"),
                    "detour_km": opt["detour_km"],
                    "estimated_charge_minutes": round(stop_minutes, 2),
                    "soc_arrival_percent": round(soc_arr, 2),
                    "soc_departure_percent": round(soc_dep, 2),
                }]
                ordered_pts = [origin, (station["latitude"], station["longitude"]), dest]
                s_geom, s_geom_src, s_routed_km = route_geometry(ordered_pts)
                route_geom = s_geom
                route_geom_source = s_geom_src
                if s_routed_km is not None:
                    route_dist = float(s_routed_km)
                    route_dist_source = "osrm" if s_geom_src == "osrm" else "cache"
                else:
                    route_dist = into + out_leg
                route_energy = station_energy + out_energy
                route_mins = route_dist / speed_kmph(vd, cfg) * 60 + stop_minutes
                arrival_soc_pct = round(max(0.0, soc_dep - 100 * out_energy / max(usable, 0.001)), 2)
                remaining = usable * arrival_soc_pct / 100
                pairs = [(c, r) for c, r in zip(codes, reasons) if c not in ("BELOW_RESERVE", "NO_BATTERY_RANGE")]
                codes = [c for c, _ in pairs]
                reasons = [r for _, r in pairs]
                feasible = load <= vd["payload_capacity_kg"] and v.availability == "available"

        if deadline_at and slack is not None:
            feasible = feasible and route_mins <= slack
            if route_mins > slack and "DEADLINE_MISSED" not in codes:
                codes.append("DEADLINE_MISSED")
                reasons.append("Estimated travel time exceeds the deadline slack.")
        if not feasible and not codes:
            codes, reasons = ["NO_BATTERY_RANGE"], ["Vehicle cannot complete the trip within its reserve."]

        late_min = max(0.0, route_mins - slack) if slack is not None else 0.0
        wear = relative_wear_score(route_energy, vd, cfg)
        ledger = ledger_values(route_energy, wear, route_mins, late_min, cfg)
        reserve_ok = (arrival_soc_pct is not None and arrival_soc_pct >= reserve)
        veh_explanation = [
            f"{v.display_name} starts at {v.soc * 100:.0f}% SoC with {load:g} kg payload (one-way trip).",
            f"Estimated {route_energy:.2f} kWh over {route_dist:.1f} km ({route_mins:.0f} min) with arrival SoC {arrival_soc_pct:.0f}%." if arrival_soc_pct is not None else f"Estimated {route_energy:.2f} kWh over {route_dist:.1f} km ({route_mins:.0f} min).",
        ]
        if charging_stops:
            veh_explanation.append(f"Includes a {charging_stops[0]['type']} stop at {charging_stops[0]['name']} (+{charging_stops[0]['estimated_charge_minutes']:.0f} min).")

        details_by_vehicle[v.id] = {
            "advisor": advisor,
            "stations": stations,
            "charging_stops": charging_stops,
            "distance_km": round(route_dist, 3),
            "duration_minutes": round(route_mins, 2),
            "energy_kwh": round(route_energy, 3),
            "arrival_soc_percent": arrival_soc_pct,
            "reserve_satisfied": reserve_ok,
            "geometry": route_geom,
            "geometry_source": route_geom_source,
            "distance_source": route_dist_source,
            "wear": wear,
            "ledger": ledger,
            "explanation": veh_explanation,
        }
        rankings.append({
            "vehicle_id": v.id,
            "rank": None,
            "score": None,
            "feasible": feasible,
            "reason_codes": codes,
            "reasons": reasons,
            "total_inr": ledger["total_inr"] if feasible else None,
            "relative_wear_score": round(wear, 3) if feasible else None,
            "energy_kwh": round(route_energy, 3),
            "energy_inr": ledger["energy_inr"],
            "wear_cost_inr": ledger["wear_inr"],
            "time_inr": ledger["time_inr"],
            "late_penalty_inr": ledger["late_penalty_inr"],
            "duration_minutes": round(route_mins, 2),
            "start_soc_percent": round(v.soc * 100, 2),
            "arrival_soc_percent": arrival_soc_pct,
            "reserve_soc_percent": reserve,
            "reserve_satisfied": reserve_ok,
            "distance_km": round(route_dist, 3),
            "co2_g": ledger["co2_g"],
            "needs_energy_stop": bool(advisor["required"]),
            "geometry": route_geom,
            "geometry_source": route_geom_source,
            "distance_source": route_dist_source,
            "charging_stops": charging_stops,
            "energy_advisor": advisor if advisor["required"] else None,
            "explanation": veh_explanation,
        })
        if feasible:
            candidates.append((ledger["total_inr"], v, vd, route_dist, route_mins, route_energy, usable, remaining, wear, ledger, 0.0))

    standard_candidate = min(candidates, key=lambda c: (_single_route_objective(c, "standard", objective, cfg), c[8])) if candidates else None
    ever_candidate = min(candidates, key=lambda c: (_single_route_objective(c, "ever", objective, cfg), c[8])) if candidates else None
    candidates.sort(key=lambda c: (_single_route_objective(c, "ever", objective, cfg), c[8]))

    # Derive suitability score directly from the ranking objective so Rank #1 always has the highest score.
    best_obj = _single_route_objective(candidates[0], "ever", objective, cfg) if candidates else 1.0
    scored_candidates = []
    for rank, cand in enumerate(candidates, 1):
        obj = _single_route_objective(cand, "ever", objective, cfg)
        aligned_score = round(max(1.0, min(100.0, 100.0 * best_obj / max(obj, 0.001))), 2)
        rk = next(x for x in rankings if x["vehicle_id"] == cand[1].id)
        rk["rank"] = rank
        rk["score"] = aligned_score
        scored_candidates.append((*cand[:-1], aligned_score))
    candidates = scored_candidates

    chosen = candidates[0] if candidates else None
    if chosen:
        _, v, vd, dist, mins, energy, usable, remaining, wear, ledger, score = chosen
        detail = details_by_vehicle[v.id]
        advisor = detail["advisor"]
        stations = detail["stations"]
        charging_stops = detail["charging_stops"]
        route = {
            "distance_km": detail["distance_km"],
            "duration_minutes": detail["duration_minutes"],
            "geometry": detail["geometry"],
            "geometry_source": detail["geometry_source"],
            "distance_source": detail["distance_source"],
        }
        energy_block = {
            "estimated_kwh": detail["energy_kwh"],
            "start_soc_percent": round(v.soc * 100, 2),
            "arrival_soc_percent": detail["arrival_soc_percent"],
            "reserve_soc_percent": reserve,
            "reserve_satisfied": detail["reserve_satisfied"],
        }
        battery = {
            "relative_wear_score": round(wear, 3),
            "wear_cost_inr": ledger["wear_inr"],
            "explanation": "Relative wear proxy based on route energy and battery health.",
            "is_heuristic": True,
        }
        near = [
            {**_station_data(s), "connector_compatible": (None if not v.connector_type or not [c for c in (s.connector_types or []) if c not in ("unknown", "other")] else v.connector_type in s.connector_types)}
            for s in stations_db
            if haversine_km(*origin, s.latitude, s.longitude) <= 25
        ][:10]
        explanation = [
            "Vehicle starts at the origin; energy is estimated one-way from origin to destination.",
            f"Selected {v.display_name} with suitability score {score:.1f} (lowest objective cost).",
        ]
        if charging_stops:
            explanation.append(f"Planned {charging_stops[0]['type']} stop at {charging_stops[0]['name']} to satisfy reserve.")
        warnings = [] if matrix_source in ("osrm", "cache") else ["OSRM routing was unavailable; distance uses haversine × circuity and geometry is straight-line."]
        comparison = None
        if mode == "compare" and standard_candidate and ever_candidate:
            delta_total = round(ever_candidate[9]["total_inr"] - standard_candidate[9]["total_inr"], 2)
            delta_wear = round(ever_candidate[8] - standard_candidate[8], 2)
            delta_minutes = round(ever_candidate[4] - standard_candidate[4], 2)
            explanations = [f"Standard selects {standard_candidate[1].display_name}; EVer selects {ever_candidate[1].display_name} using its wear-aware assignment objective."]
            if standard_candidate[1].id == ever_candidate[1].id:
                explanations.append("Both modes select the same vehicle and one-way route, so the shared true-cost ledger has zero deltas.")
            if delta_total < 0:
                explanations.append(f"EVer saves ₹{abs(delta_total):.2f} on the selected one-way routes.")
            elif delta_total > 0:
                explanations.append(f"EVer costs ₹{delta_total:.2f} more on the selected one-way routes.")
            else:
                explanations.append("Both selected one-way routes have the same ledger total.")
            if delta_wear < 0:
                explanations.append(f"EVer reduces relative wear by {abs(delta_wear):.2f} points.")
            elif delta_wear > 0:
                explanations.append(f"EVer increases relative wear by {delta_wear:.2f} points.")
            else:
                explanations.append("Both selected one-way routes have the same relative wear score.")
            if delta_minutes > 0:
                explanations.append(f"EVer takes {delta_minutes:.2f} minutes longer.")
            elif delta_minutes < 0:
                explanations.append(f"EVer saves {abs(delta_minutes):.2f} minutes.")
            comparison = {
                "standard_vehicle_id": standard_candidate[1].id,
                "ever_vehicle_id": ever_candidate[1].id,
                "changed": standard_candidate[1].id != ever_candidate[1].id,
                "delta_total_inr": delta_total,
                "delta_relative_wear": delta_wear,
                "delta_minutes": delta_minutes,
                "explanations": explanations,
            }
        response = {
            "optimization_id": 0,
            "status": "success",
            "data_source": "live",
            "recommended_vehicle_id": v.id,
            "suitability_score": score,
            "route": route,
            "energy": energy_block,
            "battery_life": battery,
            "energy_advisor": advisor if advisor["required"] else None,
            "ledger": ledger,
            "charging_stops": charging_stops,
            "nearby_stations": near,
            "vehicle_rankings": rankings,
            "explanation": explanation,
            "comparison": comparison,
            "warnings": warnings,
        }
    else:
        response = {
            "optimization_id": 0,
            "status": "infeasible",
            "data_source": "live",
            "recommended_vehicle_id": None,
            "suitability_score": None,
            "route": None,
            "energy": None,
            "battery_life": None,
            "energy_advisor": None,
            "ledger": None,
            "charging_stops": [],
            "nearby_stations": [],
            "vehicle_rankings": rankings,
            "explanation": ["No available vehicle can complete this one-way trip within constraints."],
            "comparison": None,
            "warnings": [],
        }
    return RouteRecommendResponse.model_validate(response).model_dump(mode="json")


@router.post("/route/recommend", response_model=RouteRecommendResponse)
def recommend(payload: RouteRecommendRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    cfg = load_config()
    origin = (payload.origin.latitude, payload.origin.longitude)
    dest = (payload.destination.latitude, payload.destination.longitude)
    load = payload.payload_kg or 0.0
    query = db.query(Vehicle).filter(Vehicle.user_id == user.id)
    if payload.vehicle_ids is not None:
        query = query.filter(Vehicle.id.in_(payload.vehicle_ids))
    vehicles = query.order_by(Vehicle.id).all()
    stations_db = db.query(Station).all()
    reserve = payload.reserve_soc_percent if payload.reserve_soc_percent is not None else RESERVE
    response = _compute_single_route(
        origin, dest, load, reserve, payload.deadline_at, payload.objective,
        payload.mode, payload.allow_charging_stops, vehicles, stations_db, cfg,
    )
    snapshot = json.loads(json.dumps({
        "kind": "recommend",
        "body": payload.model_dump(mode="json"),
        "inputs": {
            "vehicles": [to_vehicle(v) for v in vehicles],
            "stations": [_station_data(s) for s in stations_db],
        },
    }, default=lambda x: x.isoformat() if isinstance(x, datetime) else str(x)))
    run = OptimizationRun(user_id=user.id, request_snapshot=snapshot, result_json=response)
    db.add(run)
    db.commit()
    db.refresh(run)
    response["optimization_id"] = run.id
    run.result_json = response
    db.commit()
    return response


def _fleet_plan(deliveries, vehicles, depot, cfg, reserve_pct, mode, forced_assignments=None, stations=None):
    # Greedy insertion by priority; cost includes distance, time, energy and (for EVer) wear.
    def road_km(a,b):
        cached=cached_distance_km(a,b)
        return cached if cached is not None else haversine_km(*a,*b)*float(cfg.get("circuity_factor",1.3))
    routes={v.id:[] for v in vehicles}; route_data={v.id:{"distance":0.0,"energy":0.0,"minutes":0.0,"wear":0.0,"ledger":None,"stops":[]} for v in vehicles}
    unassigned=[]; current={v.id:(depot[0],depot[1]) for v in vehicles}; loads={v.id:0.0 for v in vehicles}; soc={v.id:v.soc for v in vehicles}
    by_id={d.id:d for d in deliveries}
    if forced_assignments is None:
        ordered=sorted(deliveries,key=lambda d:(-{"normal":1,"high":2,"urgent":3}.get(d.priority,1), d.deadline_at or datetime.max.replace(tzinfo=timezone.utc)))
    else:
        ordered=[by_id[i] for ids in forced_assignments.values() for i in ids if i in by_id]
        included={d.id for d in ordered}
        ordered.extend(d for d in deliveries if d.id not in included)
    for d in ordered:
        candidates=[]
        for v in vehicles:
            if forced_assignments is not None and d.id not in forced_assignments.get(v.id,[]): continue
            if v.availability!="available" or loads[v.id]+d.payload_kg>v.payload_capacity_kg: continue
            vd=_vehicle_dict(v); pos=current[v.id]; to_d=road_km(pos,(d.dest_lat,d.dest_lon))
            back=road_km((d.dest_lat,d.dest_lon),depot)
            e=energy_kwh(to_d+back,vd,loads[v.id]+d.payload_kg,cfg); usable=vd["battery_capacity_kwh"]*vd["soh_percent"]/100
            if forced_assignments is None and (soc[v.id]*usable-e) < usable*reserve_pct/100: continue
            speed=speed_kmph(vd,cfg); mins=(to_d+back)/speed*60+d.service_minutes
            cost=to_d*cfg["c_dist_inr_per_km"]+mins*cfg["c_time_inr_per_min"]+e*cfg["tariff_inr_per_kwh"]["standard"]
            wear=relative_wear_score(e,vd,cfg)
            if mode=="ever": cost+=wear_cost_inr(wear,cfg)
            candidates.append((cost,v,to_d,back,e,mins,wear,usable))
        if not candidates:
            codes=[]; reasons=[]
            if not any(d.payload_kg<=v.payload_capacity_kg for v in vehicles): codes=["PAYLOAD_TOO_HEAVY"]; reasons=["Delivery payload exceeds every vehicle capacity."]
            else: codes=["BELOW_RESERVE"]; reasons=["No available vehicle can complete the depot round trip within reserve."]
            unassigned.append({"delivery_id":d.id,"reason_codes":codes,"reasons":reasons}); continue
        _,v,to_d,back,e,mins,wear,usable=min(candidates,key=lambda x:x[0]); vd=_vehicle_dict(v); pos=current[v.id]
        # Commit the assigned leg into the virtual route; return leg is included at finalization.
        one_energy=energy_kwh(to_d,vd,loads[v.id]+d.payload_kg,cfg); arrival=(soc[v.id]*usable-one_energy)/usable*100 if usable else 0
        routes[v.id].append(d); loads[v.id]+=d.payload_kg; current[v.id]=(d.dest_lat,d.dest_lon); soc[v.id]=max(0,soc[v.id]-one_energy/usable) if usable else 0
        route_data[v.id]["distance"]+=to_d; route_data[v.id]["energy"]+=one_energy; route_data[v.id]["minutes"]+=to_d/speed_kmph(vd,cfg)*60+d.service_minutes
        route_data[v.id]["stops"].append({"type":"delivery","ref_id":str(d.id),"latitude":d.dest_lat,"longitude":d.dest_lon,"eta_minutes":round(route_data[v.id]["minutes"],1),"soc_arrival_percent":round(arrival,2),"soc_departure_percent":round(arrival,2)})
    fleet_routes=[]; summary={"vehicles_used":0,"deliveries_assigned":0,"distance_km":0.0,"energy_kwh":0.0,"duration_minutes":0.0,"relative_wear_score":0.0,"total_inr":0.0,"co2_g":0.0}
    for v in vehicles:
        assigned=routes[v.id]
        if not assigned: continue
        vd=_vehicle_dict(v); usable=vd["battery_capacity_kwh"]*vd["soh_percent"]/100
        speed=speed_kmph(vd,cfg); dta={"distance":0.0,"energy":0.0,"minutes":0.0,"stops":[]}
        load=sum(d.payload_kg for d in assigned); pos=depot; soc_now=v.soc
        dta["stops"].append({"type":"depot","ref_id":None,"latitude":depot[0],"longitude":depot[1],"eta_minutes":0,"soc_arrival_percent":round(v.soc*100,2),"soc_departure_percent":round(v.soc*100,2)})
        for d in assigned:
            leg_distance=road_km(pos,(d.dest_lat,d.dest_lon))
            leg_energy=energy_kwh(leg_distance,vd,load,cfg)
            leg_minutes=leg_distance/speed*60
            soc_now=max(0.0,soc_now-leg_energy/max(usable,.001))
            dta["distance"]+=leg_distance; dta["energy"]+=leg_energy; dta["minutes"]+=leg_minutes+d.service_minutes
            dta["stops"].append({"type":"delivery","ref_id":str(d.id),"latitude":d.dest_lat,"longitude":d.dest_lon,"eta_minutes":round(dta["minutes"],1),"soc_arrival_percent":round(soc_now*100,2),"soc_departure_percent":round(soc_now*100,2)})
            load=max(0.0,load-d.payload_kg); pos=(d.dest_lat,d.dest_lon)
        back=road_km(pos,depot)
        back_e=energy_kwh(back,vd,load,cfg); dta["distance"]+=back; dta["energy"]+=back_e; dta["minutes"]+=back/speed*60
        soc_now=max(0.0,soc_now-back_e/max(usable,.001))
        dta["stops"].append({"type":"depot","ref_id":None,"latitude":depot[0],"longitude":depot[1],"eta_minutes":round(dta["minutes"],1),"soc_arrival_percent":round(soc_now*100,2),"soc_departure_percent":None})
        wear=relative_wear_score(dta["energy"],vd,cfg); ledger=ledger_values(dta["energy"],wear,dta["minutes"],0,cfg)
        points=[(depot[0],depot[1])]+[(d.dest_lat,d.dest_lon) for d in assigned]+[depot]
        route_advisor=_advisor(v,dta["energy"],usable,stations or [],cfg,depot,(assigned[-1].dest_lat,assigned[-1].dest_lon),reserve_pct*100)
        geometry, geometry_source, routed_km = route_geometry(points)
        end_soc_pct = round(max(0, (v.soc * usable - dta["energy"]) / max(usable, 0.001) * 100), 2)
        reserve_ok = all(
            s.get("soc_arrival_percent") is None or s["soc_arrival_percent"] >= reserve_pct * 100
            for s in dta["stops"][1:]
        )
        fleet_routes.append({"vehicle_id":v.id,"delivery_ids":[d.id for d in assigned],"route":{"distance_km":round(routed_km if routed_km is not None else dta["distance"],3),"duration_minutes":round(dta["minutes"],2),"geometry":geometry,"geometry_source":geometry_source,"distance_source":"osrm" if routed_km is not None else "estimated"},
          "energy":{"estimated_kwh":round(dta["energy"],3),"start_soc_percent":round(v.soc*100,2),"arrival_soc_percent":end_soc_pct,"reserve_soc_percent":reserve_pct*100,"reserve_satisfied":reserve_ok},
          "battery_life":{"relative_wear_score":round(wear,3),"wear_cost_inr":ledger["wear_inr"],"explanation":"Relative wear is a heuristic proxy.","is_heuristic":True},"energy_advisor":route_advisor if route_advisor["required"] else None,"ledger":ledger,"charging_stops":[],"stops":dta["stops"],"suitability_score":None,"explanation":["Route starts and ends at depot; energy includes return leg."]})
        summary["vehicles_used"]+=1; summary["deliveries_assigned"]+=len(assigned); summary["distance_km"]+=dta["distance"]; summary["energy_kwh"]+=dta["energy"]; summary["duration_minutes"]+=dta["minutes"]; summary["relative_wear_score"]+=wear; summary["total_inr"]+=ledger["total_inr"]; summary["co2_g"]+=ledger["co2_g"]
    summary={k:round(v,2) for k,v in summary.items()}
    return {"summary":summary,"routes":fleet_routes,"unassigned":unassigned}


def _postprocess_fleet(result, deliveries, vehicles, depot, cfg, reserve, mode, stations):
    delivery_map = {d.id: d for d in deliveries}
    vehicle_map = {v.id: v for v in vehicles}
    forced = {r["vehicle_id"]: list(r["delivery_ids"]) for r in result["routes"]}
    dropped_reasons = {}

    for _ in range(len(deliveries) + 1):
        failed = []
        for route in result["routes"]:
            failure = postprocess_route(route, vehicle_map[route["vehicle_id"]], delivery_map, depot, stations, cfg, reserve)
            if failure:
                failed.append(failure)
                dropped_reasons[failure["delivery_id"]] = (failure["reason_codes"], failure["reasons"])
                if failure["delivery_id"] in forced.get(route["vehicle_id"], []):
                    forced[route["vehicle_id"]].remove(failure["delivery_id"])
            ordered = [(float(s["latitude"]), float(s["longitude"])) for s in route.get("stops", [])]
            if len(ordered) >= 2:
                geom, geom_source, road_km = route_geometry(ordered)
                route["route"]["geometry"] = geom
                route["route"]["geometry_source"] = geom_source
                if road_km is not None:
                    route["route"]["distance_km"] = round(road_km, 3)
                    route["route"]["distance_source"] = "osrm" if geom_source == "osrm" else "cache"
        if not failed:
            break
        result = _fleet_plan(deliveries, vehicles, depot, cfg, reserve, mode, forced, stations)
        for did, (codes, reasons) in dropped_reasons.items():
            item = next((x for x in result["unassigned"] if x["delivery_id"] == did), None)
            if item:
                item["reason_codes"] = codes
                item["reasons"] = reasons

    routes = result["routes"]
    summary = result["summary"]
    summary["vehicles_used"] = len(routes)
    summary["deliveries_assigned"] = sum(len(r["delivery_ids"]) for r in routes)
    for key, path in (
        ("distance_km", ("route", "distance_km")),
        ("duration_minutes", ("route", "duration_minutes")),
        ("energy_kwh", ("energy", "estimated_kwh")),
        ("relative_wear_score", ("battery_life", "relative_wear_score")),
        ("total_inr", ("ledger", "total_inr")),
        ("co2_g", ("ledger", "co2_g")),
    ):
        summary[key] = round(sum(float(r[path[0]][path[1]]) for r in routes), 2)
    return result


def _calculate_optimize(payload, deliveries, vehicles, depot, cfg, stations):
    reserve=(payload.reserve_soc_percent if payload.reserve_soc_percent is not None else RESERVE)/100
    modes=("standard","ever") if payload.mode=="compare" else (payload.mode,)
    results={}; solver_fallback=False
    matrix_points=[depot]+[(d.dest_lat,d.dest_lon) for d in deliveries]
    points_with_stations=matrix_points+[(float(s["latitude"]),float(s["longitude"])) for s in stations]
    full_matrix, _, matrix_source=build_distance_matrix(points_with_stations,cfg.get("circuity_factor",1.3))
    route_matrix=[row[:len(matrix_points)] for row in full_matrix[:len(matrix_points)]]
    for mode in modes:
        try:
            assignments,dropped=solve_routes(deliveries,vehicles,depot,cfg,reserve,mode,
                payload.max_solve_seconds or 8,payload.shift_start_at,payload.allow_charging_stops,
                payload.objective,route_matrix)
            if not any(assignments.values()): raise RuntimeError("RoutingModel assigned no deliveries")
            results[mode]=_fleet_plan(deliveries,vehicles,depot,cfg,reserve,mode,assignments,stations)
        except Exception:
            solver_fallback=True
            results[mode]=_fleet_plan(deliveries,vehicles,depot,cfg,reserve,mode,stations=stations)
        results[mode]=_postprocess_fleet(results[mode],deliveries,vehicles,depot,cfg,reserve,mode,stations)
    comparison=None
    if len(modes)==2:
        a,b=results["standard"],results["ever"]
        amap={r["vehicle_id"]:r["delivery_ids"] for r in a["routes"]}; bmap={r["vehicle_id"]:r["delivery_ids"] for r in b["routes"]}
        changed=sorted(k for k in set(amap)|set(bmap) if amap.get(k)!=bmap.get(k))
        vehicle_by_id={v.id:v for v in vehicles}
        shared_comparison=compare_fleets(a,b)
        delta_total=shared_comparison["delta_total_inr"]
        delta_wear=shared_comparison["delta_relative_wear"]
        delta_minutes=shared_comparison["delta_minutes"]
        std_totals=shared_comparison["totals"]
        cost_pct=(std_totals["total_inr"]["delta"]/std_totals["total_inr"]["standard"]*100) if std_totals["total_inr"]["standard"] else None
        wear_pct=(std_totals["relative_wear_score"]["delta"]/std_totals["relative_wear_score"]["standard"]*100) if std_totals["relative_wear_score"]["standard"] else None
        explanations=["EVer and Standard use the same cost ledger; EVer changes assignments using a wear-aware objective."]
        if not changed:
            explanations.append("same assignment: no difference for this input")
        else:
            cost_text=(f"+₹{delta_total:.2f} (+{cost_pct:.1f}%)" if delta_total>0 else f"−₹{abs(delta_total):.2f} ({cost_pct:.1f}%)" if delta_total<0 and cost_pct is not None else "₹0.00")
            wear_text=(f"+{delta_wear:.2f} (+{wear_pct:.1f}%) wear" if delta_wear>0 else f"−{abs(delta_wear):.2f} ({wear_pct:.1f}%) wear" if delta_wear<0 and wear_pct is not None else "0.00 wear")
            time_text=(f"+{delta_minutes:.1f} min" if delta_minutes>0 else f"−{abs(delta_minutes):.1f} min" if delta_minutes<0 else "0 min")
            explanations.append(f"EVision trades {cost_text} and {time_text} for {wear_text} versus Standard.")
        for vehicle_id in changed:
            vehicle=vehicle_by_id.get(vehicle_id)
            if vehicle is None or vehicle.soh is None: continue
            old_route=next((r for r in a["routes"] if r["vehicle_id"]==vehicle_id),None)
            new_route=next((r for r in b["routes"] if r["vehicle_id"]==vehicle_id),None)
            old_load=sum(next((d.payload_kg for d in deliveries if d.id==i),0) for i in (old_route or {}).get("delivery_ids",[]))
            new_load=sum(next((d.payload_kg for d in deliveries if d.id==i),0) for i in (new_route or {}).get("delivery_ids",[]))
            if new_load < old_load:
                vd=_vehicle_dict(vehicle); current_rate=relative_wear_score(1,vd,cfg)
                best_rate=min((relative_wear_score(1,_vehicle_dict(other),cfg) for other in vehicles),default=current_rate)
                increase=round((current_rate/max(best_rate,.001)-1)*100)
                explanations.append(f"{vehicle.display_name} (SoH {vehicle.soh*100:.0f}%) received less load under EVer ({new_load:g} kg vs {old_load:g} kg); its wear cost/kWh is {increase}% higher than the lowest-wear vehicle.")
        comparison={**shared_comparison,"explanations":explanations}
    status="success" if all(not r["unassigned"] for r in results.values()) else "partial"
    warnings=[]
    if matrix_source=="haversine":
        warnings.append("OSRM distance routing and cache were unavailable; estimated distances are used.")
    if any(route.get("route",{}).get("geometry_source")=="straight_line"
           for fleet in results.values() for route in fleet.get("routes",[])):
        warnings.append("OSRM road geometry is unavailable for one or more ordered stop lists; straight-line geometry is used for those routes.")
    if solver_fallback: warnings.append("OR-Tools returned an error or no assignment; greedy fallback was used.")
    response={"optimization_id":0,"status":status,"data_source":"live","matrix_source":matrix_source,"results":results,"comparison":comparison,"warnings":warnings}
    return OptimizeResponse.model_validate(response).model_dump(mode="json")


def _input_snapshot(payload, vehicles, deliveries, stations):
    def json_safe(value):
        if isinstance(value, datetime): return value.isoformat()
        raise TypeError(f"Cannot serialize {type(value).__name__}")
    return json.loads(json.dumps({"kind":"optimize","body":payload.model_dump(mode="json"),
            "inputs":{"vehicles":[to_vehicle(v) for v in vehicles],
                      "deliveries":[to_delivery(d) for d in deliveries],
                      "stations":[_station_data(s) for s in stations]}},default=json_safe))


@router.post("/optimize", response_model=OptimizeResponse)
def optimize(payload: OptimizeRequest, user: User=Depends(current_user), db: Session=Depends(get_db)):
    cfg=load_config(); depot=(payload.depot.latitude,payload.depot.longitude)
    deliveries=db.query(Delivery).filter(Delivery.user_id==user.id,Delivery.id.in_(payload.delivery_ids)).all()
    if len(deliveries)!=len(set(payload.delivery_ids)): raise ApiError(404,"NOT_FOUND","One or more deliveries were not found for this user.")
    vehicles=db.query(Vehicle).filter(Vehicle.user_id==user.id).order_by(Vehicle.id).all()
    station_rows=db.query(Station).all(); stations=[_station_data(s) for s in station_rows]
    response=_calculate_optimize(payload,deliveries,vehicles,depot,cfg,stations)
    snapshot=_input_snapshot(payload,vehicles,deliveries,station_rows)
    run=OptimizationRun(user_id=user.id,request_snapshot=snapshot,result_json=response); db.add(run); db.commit(); db.refresh(run)
    response["optimization_id"]=run.id; run.result_json=response; db.commit(); return response


@router.get("/optimize/{optimization_id}", response_model=OptimizeResponse)
def get_optimization(optimization_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    run=db.get(OptimizationRun,optimization_id)
    if run is None: raise ApiError(404,"NOT_FOUND","Optimization was not found.")
    if run.user_id!=user.id: raise ApiError(403,"FORBIDDEN","This optimization belongs to another user.")
    return run.result_json


def _copy_vehicle(row):
    data=dict(row)
    return SimpleNamespace(id=data["id"],user_id=0,display_name=data["display_name"],category=data["category"],subtype=data.get("subtype"),
      battery_capacity_kwh=data["battery_capacity_kwh"],soc=float(data["current_soc_percent"])/100,
      soh=None if data.get("soh_percent") is None else float(data["soh_percent"])/100,
      range_km=data.get("range_km"),consumption_kwh_per_km=data.get("consumption_kwh_per_km"),
      payload_capacity_kg=data["payload_capacity_kg"],availability=data["availability"],connector_type=data.get("connector_type"),
      charging_power_kw=data.get("charging_power_kw"),swap_compatible=data.get("swap_compatible",False),swap_network=data.get("swap_network"))


def _copy_delivery(row):
    destination=row["destination"]
    deadline=row.get("deadline_at")
    if isinstance(deadline,str): deadline=datetime.fromisoformat(deadline.replace("Z","+00:00"))
    return SimpleNamespace(id=int(row["id"]),user_id=0,dest_lat=float(destination["latitude"]),dest_lon=float(destination["longitude"]),
      dest_label=destination.get("label"),payload_kg=float(row["payload_kg"]),priority=row["priority"],deadline_at=deadline,
      service_minutes=int(row.get("service_minutes",0)),status=row.get("status","pending"))


def _assignment_map(result):
    fleets=result.get("results",{})
    fleet=fleets.get("ever") or next(iter(fleets.values()),{"routes":[]})
    return {int(r["vehicle_id"]):sorted(int(i) for i in r["delivery_ids"]) for r in fleet.get("routes",[])}


def _copy_station(row):
    data = dict(row)
    parse_dt = lambda val: datetime.fromisoformat(val.replace("Z", "+00:00")) if isinstance(val, str) else val
    return SimpleNamespace(
        id=str(data["id"]),
        name=data.get("name", str(data["id"])),
        latitude=float(data["latitude"]),
        longitude=float(data["longitude"]),
        type=data.get("type", "charger"),
        operator=data.get("operator"),
        connector_types=list(data.get("connector_types") or []),
        power_kw=data.get("power_kw"),
        tariff_inr_per_kwh=data.get("tariff_inr_per_kwh"),
        swap_price_inr_per_kwh=data.get("swap_price_inr_per_kwh"),
        swap_networks=list(data.get("swap_networks") or []),
        availability=data.get("availability", "unknown"),
        availability_as_of=parse_dt(data.get("availability_as_of")),
        source=data.get("source", "seed"),
        sources=list(data.get("sources") or []),
        data_confidence=data.get("data_confidence", "medium"),
        last_verified_at=parse_dt(data.get("last_verified_at")),
        attribution=data.get("attribution"),
        city=data.get("city"),
        state=data.get("state"),
        overridden=bool(data.get("overridden", False)),
    )


def _recommend_to_fleet_result(rec, origin, dest):
    if not rec.get("recommended_vehicle_id") or not rec.get("route"):
        return {
            "summary": {
                "vehicles_used": 0,
                "deliveries_assigned": 0,
                "distance_km": 0.0,
                "energy_kwh": 0.0,
                "duration_minutes": 0.0,
                "relative_wear_score": 0.0,
                "total_inr": 0.0,
                "co2_g": 0.0,
            },
            "routes": [],
            "unassigned": [],
        }
    stops = [{
        "type": "depot",
        "ref_id": None,
        "latitude": origin[0],
        "longitude": origin[1],
        "eta_minutes": 0.0,
        "soc_arrival_percent": rec["energy"]["start_soc_percent"],
        "soc_departure_percent": rec["energy"]["start_soc_percent"],
    }]
    for cs in rec.get("charging_stops", []):
        stops.append({
            "type": cs["type"],
            "ref_id": str(cs["station_id"]),
            "latitude": cs["latitude"],
            "longitude": cs["longitude"],
            "eta_minutes": round(cs["estimated_charge_minutes"] or 0.0, 2),
            "soc_arrival_percent": cs["soc_arrival_percent"],
            "soc_departure_percent": cs["soc_departure_percent"],
        })
    stops.append({
        "type": "delivery",
        "ref_id": None,
        "latitude": dest[0],
        "longitude": dest[1],
        "eta_minutes": rec["route"]["duration_minutes"],
        "soc_arrival_percent": rec["energy"]["arrival_soc_percent"],
        "soc_departure_percent": None,
    })
    route_item = {
        "vehicle_id": rec["recommended_vehicle_id"],
        "delivery_ids": [],
        "route": rec["route"],
        "energy": rec["energy"],
        "battery_life": rec["battery_life"],
        "energy_advisor": rec["energy_advisor"],
        "ledger": rec["ledger"],
        "charging_stops": rec.get("charging_stops", []),
        "stops": stops,
        "suitability_score": rec.get("suitability_score"),
        "explanation": rec.get("explanation", []),
    }
    return {
        "summary": {
            "vehicles_used": 1,
            "deliveries_assigned": 1,
            "distance_km": round(float(rec["route"]["distance_km"]), 2),
            "energy_kwh": round(float(rec["energy"]["estimated_kwh"]), 2),
            "duration_minutes": round(float(rec["route"]["duration_minutes"]), 2),
            "relative_wear_score": round(float(rec["battery_life"]["relative_wear_score"]), 2),
            "total_inr": round(float(rec["ledger"]["total_inr"]), 2),
            "co2_g": round(float(rec["ledger"]["co2_g"]), 2),
        },
        "routes": [route_item],
        "unassigned": [],
    }


@router.post("/whatif",response_model=WhatIfResponse)
def whatif(payload:WhatIfRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    base=db.get(OptimizationRun,payload.base_optimization_id)
    if base is None: raise ApiError(404,"NOT_FOUND","Base optimization was not found.")
    if base.user_id!=user.id: raise ApiError(403,"FORBIDDEN","This optimization belongs to another user.")
    snapshot=base.request_snapshot or {}
    kind = snapshot.get("kind")
    if kind not in ("optimize", "recommend"):
        raise ApiError(422,"VALIDATION_ERROR","What-if requires a valid optimization or route recommendation base run.",{"base_optimization_id":"must reference a valid run"})

    if kind == "recommend":
        body = json.loads(json.dumps(snapshot.get("body", {})))
        if not snapshot.get("inputs"):
            q = db.query(Vehicle).filter(Vehicle.user_id == user.id)
            if body.get("vehicle_ids") is not None:
                q = q.filter(Vehicle.id.in_(body["vehicle_ids"]))
            snapshot["inputs"] = {
                "vehicles": [to_vehicle(v) for v in q.order_by(Vehicle.id).all()],
                "stations": [_station_data(s) for s in db.query(Station).all()],
            }
            snapshot["inputs"] = json.loads(json.dumps(snapshot["inputs"], default=lambda x: x.isoformat() if isinstance(x, datetime) else str(x)))
        inputs = json.loads(json.dumps(snapshot["inputs"]))
        vehicle_rows = inputs["vehicles"]
        station_rows = inputs["stations"]
        notes = []
        req_payload_kg = float(body.get("payload_kg") or 0.0)
        extra_deliveries = []
        for mutation in payload.mutations:
            if isinstance(mutation, WhatIfSetVehicle):
                row = next((v for v in vehicle_rows if int(v["id"]) == mutation.vehicle_id), None)
                if row is None:
                    raise ApiError(404, "NOT_FOUND", "Vehicle is not part of the base input snapshot.")
                if mutation.current_soc_percent is not None:
                    row["current_soc_percent"] = mutation.current_soc_percent
                if mutation.soh_percent is not None:
                    row["soh_percent"] = mutation.soh_percent
                notes.append(f"Changed vehicle {mutation.vehicle_id} battery state in the scenario copy.")
            elif isinstance(mutation, WhatIfStationUnavailable):
                row = next((s for s in station_rows if str(s["id"]) == mutation.station_id), None)
                if row is None:
                    raise ApiError(404, "NOT_FOUND", "Station is not part of the base input snapshot.")
                row["availability"] = "unavailable"
                notes.append(f"Marked station {mutation.station_id} unavailable in the scenario copy.")
            elif isinstance(mutation, WhatIfScalePayload):
                req_payload_kg = req_payload_kg * mutation.factor
                notes.append(f"Scaled scenario route payload by {mutation.factor:g} (to {req_payload_kg:.1f} kg).")
            elif isinstance(mutation, WhatIfAddDelivery):
                extra_deliveries.append(mutation)
                notes.append(f"Added extra delivery ({mutation.payload_kg:g} kg) in multi-stop scenario copy.")

        vehicles = [_copy_vehicle(v) for v in vehicle_rows]
        stations_ns = [_copy_station(s) for s in station_rows]
        origin = (float(body["origin"]["latitude"]), float(body["origin"]["longitude"]))
        dest = (float(body["destination"]["latitude"]), float(body["destination"]["longitude"]))
        reserve = body.get("reserve_soc_percent")
        reserve_val = float(reserve) if reserve is not None else RESERVE
        deadline_val = datetime.fromisoformat(body["deadline_at"].replace("Z", "+00:00")) if body.get("deadline_at") else None

        if extra_deliveries:
            # Evaluate the main trip plus added delivery as a multi-stop fleet scenario copy.
            synth_deliveries = [
                SimpleNamespace(id=-1, user_id=0, dest_lat=dest[0], dest_lon=dest[1], dest_label=body["destination"].get("label"),
                                payload_kg=max(0.1, req_payload_kg), priority=body.get("priority", "normal"),
                                deadline_at=deadline_val, service_minutes=8, status="pending")
            ]
            for idx, m in enumerate(extra_deliveries, 2):
                synth_deliveries.append(SimpleNamespace(
                    id=-idx, user_id=0, dest_lat=float(m.destination.latitude), dest_lon=float(m.destination.longitude),
                    dest_label=m.destination.label, payload_kg=float(m.payload_kg), priority=m.priority,
                    deadline_at=m.deadline_at, service_minutes=8, status="pending"
                ))
            opt_req = OptimizeRequest(
                depot=body["origin"],
                delivery_ids=[d.id for d in synth_deliveries],
                mode="compare" if body.get("mode") == "compare" else "ever",
                objective=body.get("objective", "balanced"),
                reserve_soc_percent=reserve_val,
                allow_charging_stops=bool(body.get("allow_charging_stops", True)),
                max_solve_seconds=4,
            )
            scenario = _calculate_optimize(opt_req, synth_deliveries, vehicles, origin, load_config(), station_rows)
            scenario["optimization_id"] = base.id
            base_rec = base.result_json or {}
            base_total = float((base_rec.get("ledger") or {}).get("total_inr", 0.0))
            base_mins = float((base_rec.get("route") or {}).get("duration_minutes", 0.0))
            base_vid = base_rec.get("recommended_vehicle_id")
            new_fleet = scenario["results"].get("ever") or next(iter(scenario["results"].values()), {"summary": {}, "routes": []})
            new_vids = sorted(int(r["vehicle_id"]) for r in new_fleet.get("routes", []))
            changed = sorted({*( [int(base_vid)] if base_vid is not None else [] ), *new_vids}) if new_vids != ([int(base_vid)] if base_vid is not None else []) else []
            diff = {
                "changed_vehicle_ids": changed,
                "delta_total_inr": round(float(new_fleet.get("summary", {}).get("total_inr", 0.0)) - base_total, 2),
                "delta_minutes": round(float(new_fleet.get("summary", {}).get("duration_minutes", 0.0)) - base_mins, 2),
                "notes": notes + ["Scenario was calculated from a copied route snapshot; live records were not changed."],
            }
            return WhatIfResponse.model_validate({**scenario, "diff": diff})

        rec = _compute_single_route(
            origin, dest, req_payload_kg, reserve_val, deadline_val,
            body.get("objective", "balanced"), body.get("mode", "ever"),
            bool(body.get("allow_charging_stops", True)), vehicles, stations_ns, load_config(),
        )
        base_rec = base.result_json or {}
        base_vid = base_rec.get("recommended_vehicle_id")
        new_vid = rec.get("recommended_vehicle_id")
        base_total = float((base_rec.get("ledger") or {}).get("total_inr", 0.0))
        new_total = float((rec.get("ledger") or {}).get("total_inr", 0.0))
        base_mins = float((base_rec.get("route") or {}).get("duration_minutes", 0.0))
        new_mins = float((rec.get("route") or {}).get("duration_minutes", 0.0))
        changed = []
        if base_vid != new_vid:
            changed = sorted(int(x) for x in {base_vid, new_vid} if x is not None)
            base_name = next((v["display_name"] for v in vehicle_rows if int(v["id"]) == base_vid), f"#{base_vid}")
            new_name = next((v["display_name"] for v in vehicle_rows if int(v["id"]) == new_vid), f"#{new_vid}" if new_vid is not None else "none")
            notes.append(f"Recommended vehicle changed from {base_name} to {new_name}.")
        elif new_vid is not None:
            v_name = next((v["display_name"] for v in vehicle_rows if int(v["id"]) == new_vid), f"#{new_vid}")
            notes.append(f"Recommended vehicle remained {v_name}.")
        fleet_ever = _recommend_to_fleet_result(rec, origin, dest)
        results = {"ever": fleet_ever}
        scenario_status = "success" if rec.get("status") == "success" else "infeasible"
        diff = {
            "changed_vehicle_ids": changed,
            "delta_total_inr": round(new_total - base_total, 2),
            "delta_minutes": round(new_mins - base_mins, 2),
            "notes": notes + ["Scenario was calculated from a copied route snapshot; live records were not changed."],
        }
        return WhatIfResponse.model_validate({
            "optimization_id": base.id,
            "status": scenario_status,
            "data_source": "live",
            "matrix_source": "cache" if rec.get("route") and rec["route"].get("distance_source") in ("osrm", "cache") else "haversine",
            "results": results,
            "comparison": None,
            "warnings": rec.get("warnings", []),
            "diff": diff,
        })

    body=json.loads(json.dumps(snapshot.get("body",{})))
    if not snapshot.get("inputs"):
        ids=body.get("delivery_ids",[])
        live_deliveries=db.query(Delivery).filter(Delivery.user_id==user.id,Delivery.id.in_(ids)).all()
        snapshot["inputs"]={"vehicles":[to_vehicle(v) for v in db.query(Vehicle).filter(Vehicle.user_id==user.id).all()],
            "deliveries":[to_delivery(d) for d in live_deliveries],"stations":[_station_data(s) for s in db.query(Station).all()]}
        snapshot["inputs"]=json.loads(json.dumps(snapshot["inputs"],default=lambda x:x.isoformat() if isinstance(x,datetime) else str(x)))
    inputs=json.loads(json.dumps(snapshot["inputs"]))
    vehicle_rows=inputs["vehicles"]; delivery_rows=inputs["deliveries"]; station_rows=inputs["stations"]
    notes=[]; next_id=min([int(d["id"]) for d in delivery_rows]+[0])-1
    for mutation in payload.mutations:
        if isinstance(mutation,WhatIfSetVehicle):
            row=next((v for v in vehicle_rows if int(v["id"])==mutation.vehicle_id),None)
            if row is None: raise ApiError(404,"NOT_FOUND","Vehicle is not part of the base input snapshot.")
            if mutation.current_soc_percent is not None: row["current_soc_percent"]=mutation.current_soc_percent
            if mutation.soh_percent is not None: row["soh_percent"]=mutation.soh_percent
            notes.append(f"Changed vehicle {mutation.vehicle_id} battery state in the scenario copy.")
        elif isinstance(mutation,WhatIfStationUnavailable):
            row=next((s for s in station_rows if str(s["id"])==mutation.station_id),None)
            if row is None: raise ApiError(404,"NOT_FOUND","Station is not part of the base input snapshot.")
            row["availability"]="unavailable"
            notes.append(f"Marked station {mutation.station_id} unavailable in the scenario copy.")
        elif isinstance(mutation,WhatIfAddDelivery):
            delivery_rows.append({"id":next_id,"destination":mutation.destination.model_dump(mode="json"),"payload_kg":mutation.payload_kg,
              "priority":mutation.priority,"deadline_at":mutation.deadline_at.isoformat() if mutation.deadline_at else None,
              "service_minutes":0,"status":"pending"})
            body.setdefault("delivery_ids",[]).append(next_id); next_id-=1
            notes.append("Added a delivery to the scenario copy.")
        elif isinstance(mutation,WhatIfScalePayload):
            for row in delivery_rows:
                row["payload_kg"]=float(row["payload_kg"])*mutation.factor
            notes.append(f"Scaled scenario delivery payloads by {mutation.factor:g}.")
    vehicles=[_copy_vehicle(v) for v in vehicle_rows]
    deliveries=[_copy_delivery(d) for d in delivery_rows if int(d["id"]) in set(body.get("delivery_ids",[]))]
    stations=station_rows
    scenario_request=OptimizeRequest.model_validate(body)
    depot=(scenario_request.depot.latitude,scenario_request.depot.longitude)
    scenario=_calculate_optimize(scenario_request,deliveries,vehicles,depot,load_config(),stations)
    scenario["optimization_id"]=base.id
    old_map=_assignment_map(base.result_json or {}); new_map=_assignment_map(scenario)
    changed=sorted(i for i in set(old_map)|set(new_map) if old_map.get(i)!=new_map.get(i))
    old_fleets=(base.result_json or {}).get("results",{}); new_fleets=scenario.get("results",{})
    old_fleet=old_fleets.get("ever") or next(iter(old_fleets.values()),{"summary":{}})
    new_fleet=new_fleets.get("ever") or next(iter(new_fleets.values()),{"summary":{}})
    diff={"changed_vehicle_ids":changed,
          "delta_total_inr":round(float(new_fleet.get("summary",{}).get("total_inr",0))-float(old_fleet.get("summary",{}).get("total_inr",0)),2),
          "delta_minutes":round(float(new_fleet.get("summary",{}).get("duration_minutes",0))-float(old_fleet.get("summary",{}).get("duration_minutes",0)),2),
          "notes":notes+["Scenario was calculated from a copied optimization input snapshot; live records were not changed."]}
    return WhatIfResponse.model_validate({**scenario,"diff":diff})


@router.get("/advisor/breakeven",response_model=BreakevenResponse)
def breakeven(vehicle_id:int=Query(),km_min:float=Query(default=40,gt=0),km_max:float=Query(default=200,gt=0),
              user:User=Depends(current_user),db:Session=Depends(get_db)):
    if km_max<km_min: raise ApiError(422,"VALIDATION_ERROR","Check the highlighted fields.",{"km_max":"must be greater than or equal to km_min"})
    vehicle=db.get(Vehicle,vehicle_id)
    if vehicle is None: raise ApiError(404,"NOT_FOUND","Vehicle not found.")
    if vehicle.user_id!=user.id: raise ApiError(403,"FORBIDDEN","This vehicle belongs to another user.")
    cfg=load_config(); vd=_vehicle_dict(vehicle)
    e_per_km=consumption_kwh_per_km(vd)
    shift=float(cfg.get("shift_minutes",600)); idle=float(cfg.get("idle_cost_inr_per_min",2))
    standard=float(cfg.get("tariff_inr_per_kwh",{}).get("standard",8))
    price=float(cfg.get("swap_price_inr_per_kwh",34))
    # 21 contiguous points make the curve stable and gap-free for any requested range.
    kms=[round(km_min+(km_max-km_min)*i/20,2) for i in range(21)]
    charge=[]; swap=[]
    for km in kms:
        speed=speed_kmph(vd,cfg); busy=km/speed*60; slack=max(0,shift-busy)
        energy=km*e_per_km
        charge_minutes=energy/max(.1,float(vd.get("charging_power_kw") or 7)*float(cfg.get("charge_effective_power_factor",.8)))*60
        swap_minutes=float(cfg.get("swap_time_min",3))
        charge.append(round((standard*energy+idle*max(0,charge_minutes-slack))/km,3))
        swap.append(round((price*energy+idle*swap_minutes)/km,3))
    cross=next((kms[i] for i in range(1,len(kms)) if charge[i]>swap[i] and charge[i-1]<=swap[i-1]),None)
    reason=None if cross is not None else "No charge-to-swap cost crossover occurs within the requested kilometer range under the configured placeholder assumptions."
    return {"vehicle_id":vehicle.id,"km":kms,"charge_inr_per_km":charge,"swap_inr_per_km":swap,
            "crossover_km":cross,"crossover_reason":reason,"assumptions_version":str(cfg.get("config_version","demo-0.1"))}


@router.get("/scenarios", response_model=ScenariosResponse)
def scenarios(user: User=Depends(current_user), db: Session=Depends(get_db)):
    vehicles=db.query(Vehicle).filter(Vehicle.user_id==user.id).order_by(Vehicle.id).all()
    deliveries=db.query(Delivery).filter(Delivery.user_id==user.id).order_by(Delivery.id).all()
    scooter=next((v for v in vehicles if v.display_name.startswith("EV-02")), next((v for v in vehicles if v.category=="two_wheeler"),None))
    van=next((v for v in vehicles if v.display_name.startswith("EV-05")), next((v for v in vehicles if v.category=="four_wheeler"),None))
    ids=[d.id for d in deliveries]
    depot={"latitude":DEFAULT_DEPOT["latitude"],"longitude":DEFAULT_DEPOT["longitude"],"label":DEFAULT_DEPOT["label"]}
    destination={"latitude":23.66,"longitude":80.06462,"label":"Bahoriband, Madhya Pradesh"}
    base={"depot":depot,"delivery_ids":ids,"mode":"compare","objective":"balanced","allow_charging_stops":True}
    route={"origin":depot,"destination":destination,"payload_kg":150,"vehicle_ids":[scooter.id] if scooter else [],"allow_charging_stops":True,"mode":"ever"}
    presets = [{"label": depot["label"], "latitude": depot["latitude"], "longitude": depot["longitude"], "is_preset": True}]
    from ..regional import load_bounds
    nagpur_box = load_bounds().get("cities", {}).get("Maharashtra", {}).get("Nagpur")
    if isinstance(nagpur_box, list) and len(nagpur_box) == 4:
      south, west, north, east = nagpur_box
      presets.append({"label": "Nagpur depot preset", "latitude": (south + north) / 2, "longitude": (west + east) / 2, "is_preset": True})
    return {"depot_presets": presets, "items":[
      {"id":"A","name":"Standard vs EVer fleet","description":"Compare assignments, route costs and battery wear across the seeded fleet.","optimize_request":base},
      {"id":"B","name":"Station outage","description":"PATCH station seed-006 (Demo Swap 6) unavailable, then re-run fleet optimization.","optimize_request":base,"station_id":"seed-006","station_name":"Demo Swap 6"},
      {"id":"C","name":"Bahoriband long-haul","description":"150 kg one-way scooter route from the depot to Bahoriband; EV-02 should require an energy stop while a charged van can complete directly.","route_request":route,"van_vehicle_id":van.id if van else None},
      {"id":"D","name":"Swap versus charge break-even","description":"Compare daily per-kilometer charging and swapping costs with shift slack.","vehicle_ids":[v.id for v in vehicles if v.display_name.startswith(("EV-01","EV-02","EV-03","EV-04"))]},
      {"id":"E","name":"Night charging","description":"Compare uncoordinated plug-in charging with coordinated just-in-time depot charging for the demo overnight window.","charging_schedule_request":{"optimization_id":None,"mode":"compare"}}
    ]}

