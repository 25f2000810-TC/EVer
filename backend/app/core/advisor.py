"""Swap-or-charge-or-continue planning with a complete feasible/rejected option table."""
from .calc import (haversine_km, relative_wear_score, wear_cost_inr, carbon_g_per_kwh,
                   time_of_day_tariff, speed_kmph)
from .risk import stranding_risk
from ..services.osrm import cached_distance_km


def _distance(a, b, factor):
    cached=cached_distance_km(a,b)
    return cached if cached is not None else haversine_km(a[0], a[1], b[0], b[1]) * factor


def advise(vehicle: dict, leg_ctx: dict, stations: list[dict], cfg: dict) -> dict:
    """Build EnergyAdvisor for the remaining leg from current_location to destination."""
    capacity = float(vehicle.get("battery_capacity_kwh") or 0)
    soh = float(vehicle.get("soh_percent") if vehicle.get("soh_percent") is not None else 100) / 100
    usable = float(leg_ctx.get("usable_kwh") or capacity * soh)
    soc = float(leg_ctx.get("current_soc_percent", vehicle.get("current_soc_percent", 0)))
    reserve = float(leg_ctx.get("reserve_soc_percent", 15)) / 100
    energy = max(0.0, float(leg_ctx.get("energy_kwh", 0)))
    origin = leg_ctx.get("current_location", (0.0, 0.0))
    destination = leg_ctx.get("destination", origin)
    deadline_slack = leg_ctx.get("deadline_slack_minutes")
    factor = float(cfg.get("circuity_factor", 1.3))
    threshold = float(cfg.get("stranding_risk_threshold", .05))
    speed = speed_kmph(vehicle, cfg)
    direct_km = _distance(origin, destination, factor)
    cost_time = float(cfg.get("c_time_inr_per_min", 2))
    idle_rate = float(cfg.get("idle_cost_inr_per_min", 2))
    floor = float(cfg.get("hard_floor_soc", .05))
    sigma = float(cfg.get("consumption_sigma", .15))
    samples = int(cfg.get("risk_samples", 500))

    def risk(e, soc_pct):
        return stranding_risk(e, usable, soc_pct, floor, sigma, samples, 2601)

    continue_risk = risk(energy, soc)
    remaining = usable * soc / 100 - energy
    continue_ok = remaining >= usable * reserve and continue_risk <= threshold
    continue_code = None if continue_ok else ("STRANDING_RISK_TOO_HIGH" if continue_risk > threshold else "BELOW_RESERVE")
    cont_minutes = direct_km / speed * 60
    cont_late = max(0.0, cont_minutes - float(deadline_slack)) if deadline_slack is not None else 0.0
    cont_ledger_energy = energy * time_of_day_tariff(cfg, leg_ctx.get("hour"))
    cont_wear_score = relative_wear_score(energy, vehicle, cfg)
    cont_energy_inr=round(cont_ledger_energy,2);cont_wear_inr=round(wear_cost_inr(cont_wear_score,cfg),2)
    cont_time_inr=round(cont_minutes*cost_time,2);cont_late_inr=round(cont_late*float(cfg.get("late_penalty_inr_per_min",10)),2)
    cont_total=round(cont_energy_inr+cont_wear_inr+cont_time_inr+cont_late_inr,2)
    options = [{"type":"continue", "station_id":None, "feasible":continue_ok,
      "reject_reason_code":continue_code,"reject_reason":None if continue_ok else ("Estimated stranding risk exceeds the threshold." if continue_code=="STRANDING_RISK_TOO_HIGH" else "Continuing would breach the reserve."),
      "detour_km":0.0,"added_time_minutes":0.0,"energy_kwh":round(energy,3),"energy_inr":cont_energy_inr,
      "wear_inr":cont_wear_inr,"time_inr":cont_time_inr,"late_penalty_inr":cont_late_inr,
      "total_inr":cont_total,"objective_inr":cont_total,"relative_wear_score":round(cont_wear_score,4),
      "tariff_inr_per_kwh":time_of_day_tariff(cfg,leg_ctx.get("hour")),
      "co2_g":round(energy*carbon_g_per_kwh(cfg,leg_ctx.get("hour")),2),"stranding_risk":round(continue_risk,4)}]
    known_compatible_reachable = False
    if vehicle.get("connector_type"):
        for candidate in stations:
            connectors = [c for c in (candidate.get("connector_types") or []) if c not in ("unknown", "other")]
            if candidate.get("type") == "swap" or candidate.get("availability", "unknown") != "available" or not connectors or vehicle["connector_type"] not in connectors:
                continue
            dist = _distance(origin, (float(candidate["latitude"]), float(candidate["longitude"])), factor)
            arrival = soc - 100 * (energy * dist / max(direct_km, .001)) / max(usable, .001)
            if arrival >= floor * 100:
                known_compatible_reachable = True
                break
    candidate_count = 0
    for station in stations:
        kind = "swap" if station.get("type")=="swap" else "charge"
        candidate_count += 1
        trust_score = max(0.0, min(100.0, float(station.get("trust_score") or 0.0)))
        trust_status = station.get("verification_status") or "UNVERIFIED"
        confirmed_bad = trust_status in ("REPORTED_OUT_OF_SERVICE", "REPORTED_NON_EXISTENT", "TEMPORARILY_CLOSED")
        trust_penalty = (100.0 - trust_score) / 100.0 * float(cfg.get("station_trust", {}).get("risk_penalty_max_inr", 150.0))
        location=(float(station["latitude"]),float(station["longitude"]))
        into=_distance(origin,location,factor); out=_distance(location,destination,factor)
        detour=max(0.0,into+out-direct_km)
        ref_dist = float(leg_ctx.get("route_distance_km") or direct_km)
        to_station_energy=energy*into/max(ref_dist,0.001)
        arrival_soc=soc-100*to_station_energy/max(usable,.001)
        connectors=[c for c in (station.get("connector_types") or []) if c not in ("unknown", "other")]
        connector_known=bool(vehicle.get("connector_type") and connectors)
        connector_ok=(None if kind=="swap" or not connector_known else vehicle["connector_type"] in connectors)
        reachable=arrival_soc >= floor*100
        reject_code=None; reject_reason=None
        network=vehicle.get("swap_network")
        station_networks=station.get("swap_networks") or []
        if kind=="swap" and (not vehicle.get("swap_compatible") or not network or network.casefold() not in {str(n).casefold() for n in station_networks}):
            reject_code="NO_COMPATIBLE_STATION"; reject_reason="Vehicle and station do not have a known matching swap network."
        elif kind=="charge" and connector_ok is False:
            reject_code="CONNECTOR_INCOMPATIBLE"; reject_reason="Station connector is incompatible with this vehicle."
        elif kind=="charge" and connector_ok is None and known_compatible_reachable:
            reject_code="CONNECTOR_INCOMPATIBLE"; reject_reason="connector data unknown"
        elif confirmed_bad or station.get("availability", "unknown") == "unavailable":
            reject_code="NO_COMPATIBLE_STATION"; reject_reason="Station has a confirmed closure or outage report and is excluded from route recommendations."
        elif not reachable:
            reject_code="NO_COMPATIBLE_STATION"; reject_reason="Vehicle cannot reach this station above the hard battery floor."
        arrival_energy=max(0.0,energy-to_station_energy)
        target=float(cfg.get("swap_soc_after",.95) if kind=="swap" else cfg.get("charge_target_soc",.8))
        energy_added=max(0.0,usable*target-usable*max(0.0,arrival_soc/100))
        if kind=="swap":
            minutes=float(cfg.get("swap_time_min",3)); tariff=station.get("swap_price_inr_per_kwh") or float(cfg.get("swap_price_inr_per_kwh",34))
        else:
            power=min(float(station.get("power_kw") or 7),float(vehicle.get("charging_power_kw") or 7))
            minutes=energy_added/max(.1,power*float(cfg.get("charge_effective_power_factor",.8)))*60
            tariff=station.get("tariff_inr_per_kwh") or time_of_day_tariff(cfg,leg_ctx.get("hour"))
        total_minutes=into/speed*60+minutes+out/speed*60
        late=max(0,total_minutes-float(deadline_slack)) if deadline_slack is not None else 0
        residual_soc=min(100.0,max(0.0,arrival_soc+100*energy_added/max(usable,.001)))
        option_risk=risk(arrival_energy,residual_soc)
        if reject_code is None and option_risk>threshold:
            reject_code="STRANDING_RISK_TOO_HIGH"; reject_reason="Estimated stranding risk after this stop exceeds the threshold."
        if reject_code is None and deadline_slack is not None and total_minutes>float(deadline_slack):
            reject_code="DEADLINE_MISSED"; reject_reason="Detour and stop time exceed deadline slack."
        option_wear_score=relative_wear_score(energy_added,vehicle,cfg)
        wear=wear_cost_inr(option_wear_score,cfg)
        energy_cost=energy_added*tariff
        time_cost=minutes*(cost_time if kind=="swap" else idle_rate)
        late_cost=late*float(cfg.get("late_penalty_inr_per_min",10))
        energy_cost=round(energy_cost,2);wear=round(wear,2);time_cost=round(time_cost,2);late_cost=round(late_cost,2)
        ledger_total=round(energy_cost+wear+time_cost+late_cost,2)
        warnings = []
        if reject_code is None and (trust_status != "VERIFIED_OPERATIONAL" or station.get("availability", "unknown") == "unknown"):
            warnings.append("Listed station is unverified; live availability is unknown. Confirm before travel.")
        if kind == "charge" and connector_ok is None and reject_code is None:
            warnings.append("Connector data unknown; confirm compatibility before travel.")
        warning = " ".join(warnings) or None
        options.append({"type":kind,"station_id":str(station["id"]),"feasible":reject_code is None,
          "reject_reason_code":reject_code,"reject_reason":reject_reason,"detour_km":round(detour,3),
          "added_time_minutes":round(into/speed*60+minutes+out/speed*60-direct_km/speed*60,2),"energy_kwh":round(energy_added,3),
          "energy_inr":energy_cost,"wear_inr":wear,"time_inr":time_cost,"late_penalty_inr":late_cost,
          "total_inr":ledger_total,"objective_inr":round(ledger_total+trust_penalty,2),"relative_wear_score":round(option_wear_score,4),
          "tariff_inr_per_kwh":tariff,"co2_g":round(energy_added*carbon_g_per_kwh(cfg,leg_ctx.get("hour")),2),
          "stranding_risk":round(option_risk,4),
          "trust_score":round(trust_score,1),"trust_status":trust_status,"trust_penalty_inr":round(trust_penalty,2),"warning":warning})
    if candidate_count==0 and not continue_ok:
        options.append({"type":"charge","station_id":None,"feasible":False,"reject_reason_code":"NO_COMPATIBLE_STATION","reject_reason":"No compatible charging or swap station is available.","detour_km":0.0,"added_time_minutes":0.0,"energy_kwh":0.0,"energy_inr":0.0,"wear_inr":0.0,"time_inr":0.0,"late_penalty_inr":0.0,"total_inr":0.0,"co2_g":0.0,"stranding_risk":None})
    confidence={"high":0,"medium":1,"low":2}
    station_rank={str(s["id"]):confidence.get(s.get("data_confidence"),3) for s in stations}
    feasible=[o for o in options if o["feasible"]]
    winner=min(feasible,key=lambda o:(o.get("objective_inr",o["total_inr"]),o["stranding_risk"] or 0,station_rank.get(o["station_id"],0))) if feasible else None
    return {"required":not continue_ok,"chosen":winner["type"] if winner else None,"options":options,"assumptions_version":str(cfg.get("config_version","demo-0.1"))}
