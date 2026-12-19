"""One-stop SoC post-pass for routes returned by RoutingModel."""
from datetime import datetime, timezone
from ..core.advisor import advise
from ..core.calc import energy_kwh, haversine_km, ledger_values, relative_wear_score, wear_cost_inr, speed_kmph
from ..services.osrm import cached_distance_km


def postprocess_route(route, vehicle, delivery_map, depot, stations, cfg, reserve_fraction):
    """Insert one feasible charge/swap at the first reserve breach; return a delivery to drop if none."""
    reserve_pct=reserve_fraction*100
    usable=vehicle.battery_capacity_kwh*(vehicle.soh if vehicle.soh is not None else 1.0)
    stops=route["stops"]
    breach=next((i for i,s in enumerate(stops) if i>0 and s.get("soc_arrival_percent") is not None and s["soc_arrival_percent"]<reserve_pct),None)
    if breach is None: return None
    prior=stops[breach-1]; origin=(prior["latitude"],prior["longitude"])
    remaining_stops=stops[breach:]
    destination=(remaining_stops[-1]["latitude"],remaining_stops[-1]["longitude"])
    ids=[int(s["ref_id"]) for s in remaining_stops if s.get("type")=="delivery" and s.get("ref_id")]
    load=sum(delivery_map[i].payload_kg for i in ids if i in delivery_map)
    vd={"battery_capacity_kwh":vehicle.battery_capacity_kwh,"soh_percent":(vehicle.soh or 1.0)*100,
        "current_soc_percent":prior.get("soc_departure_percent") or 0,"consumption_kwh_per_km":vehicle.consumption_kwh_per_km,
        "range_km":vehicle.range_km,"payload_capacity_kg":vehicle.payload_capacity_kg,"category":vehicle.category,
        "subtype":vehicle.subtype,"connector_type":vehicle.connector_type,"charging_power_kw":vehicle.charging_power_kw,
        "swap_compatible":vehicle.swap_compatible,"swap_network":vehicle.swap_network}
    factor=float(cfg.get("circuity_factor",1.3))
    def road_km(a,b):
        cached=cached_distance_km(a,b)
        return cached if cached is not None else haversine_km(*a,*b)*factor
    energy=0.0; pos=origin; rem_load=load
    for s in remaining_stops:
        point=(s["latitude"],s["longitude"])
        dist=road_km(pos,point)
        energy+=energy_kwh(dist,vd,rem_load,cfg)
        if s.get("type")=="delivery" and s.get("ref_id"):
            d=delivery_map.get(int(s["ref_id"]))
            if d: rem_load=max(0.0,rem_load-d.payload_kg)
        pos=point
    deadlines=[]
    for delivery_id in ids:
        delivery=delivery_map.get(delivery_id)
        if delivery and delivery.deadline_at:
            deadline=delivery.deadline_at if delivery.deadline_at.tzinfo else delivery.deadline_at.replace(tzinfo=timezone.utc)
            deadlines.append((deadline-datetime.now(timezone.utc)).total_seconds()/60-prior.get("eta_minutes",0))
    slack=min(deadlines) if deadlines else None
    advisor=route.get("energy_advisor")
    if not advisor or not advisor.get("chosen") or advisor.get("chosen")=="continue":
        advisor=advise(vd,{"usable_kwh":usable,"current_soc_percent":vd["current_soc_percent"],"reserve_soc_percent":reserve_pct,
          "energy_kwh":energy,"current_location":origin,"destination":destination,"deadline_slack_minutes":slack},stations,cfg)
    route["energy_advisor"]=advisor
    if not advisor["chosen"] or advisor["chosen"]=="continue":
        candidates=[delivery_map[i] for i in ids if i in delivery_map]
        if not candidates: return None
        costliest=max(candidates,key=lambda d:(d.payload_kg,d.id))
        return {"delivery_id":costliest.id,"reason_codes":["NO_COMPATIBLE_STATION"],"reasons":["No feasible charge or swap option can preserve the reserve."]}
    option=next(o for o in advisor["options"] if o["feasible"] and o["type"]==advisor["chosen"])
    station=next((s for s in stations if s["id"]==option["station_id"]),None)
    if station is None: return None
    to_station=road_km(origin,(station["latitude"],station["longitude"]))
    station_energy=energy_kwh(to_station,vd,load,cfg)
    soc_arrival=max(0.0,vd["current_soc_percent"]-station_energy/max(usable,.001)*100)
    soc_departure=min(100.0,soc_arrival+option["energy_kwh"]/max(usable,.001)*100)
    speed=speed_kmph(vd,cfg); travel_to_station=to_station/speed*60
    if advisor["chosen"]=="charge":
        power=min(float(station.get("power_kw") or 7),float(vehicle.charging_power_kw or 7))
        stop_minutes=option["energy_kwh"]/max(.1,power*float(cfg.get("charge_effective_power_factor",.8)))*60
    else: stop_minutes=float(cfg.get("swap_time_min",3))
    charge_stop={"station_id":station["id"],"name":station["name"],"latitude":station["latitude"],"longitude":station["longitude"],
      "type":station["type"],"operator":station.get("operator"),"connector_types":station.get("connector_types",[]),"connector_compatible":True,
      "availability":station["availability"],"availability_as_of":station.get("availability_as_of"),"source":station["source"],
      "detour_km":option["detour_km"],"estimated_charge_minutes":round(stop_minutes,2),
      "soc_arrival_percent":round(soc_arrival,2),"soc_departure_percent":round(soc_departure,2)}
    shift=option["added_time_minutes"]
    stop={"type":advisor["chosen"],"ref_id":str(station["id"]),"latitude":station["latitude"],"longitude":station["longitude"],
      "eta_minutes":round(prior["eta_minutes"]+travel_to_station,2),"soc_arrival_percent":round(soc_arrival,2),"soc_departure_percent":round(soc_departure,2)}
    for s in stops[breach:]:
        s["eta_minutes"]=round(s["eta_minutes"]+shift,2)
        if s.get("soc_arrival_percent") is not None: s["soc_arrival_percent"]=round(min(100,s["soc_arrival_percent"]+max(0,soc_departure-soc_arrival)),2)
        if s.get("soc_departure_percent") is not None: s["soc_departure_percent"]=round(min(100,s["soc_departure_percent"]+max(0,soc_departure-soc_arrival)),2)
    stops.insert(breach,stop); route["charging_stops"].append(charge_stop)
    extra_energy=energy_kwh(option["detour_km"],vd,load,cfg)
    route["route"]["distance_km"]=round(route["route"]["distance_km"]+option["detour_km"],3)
    route["route"]["duration_minutes"]=round(route["route"]["duration_minutes"]+shift,2)
    route["energy"]["estimated_kwh"]=round(route["energy"]["estimated_kwh"]+extra_energy,3)
    route["energy"]["arrival_soc_percent"]=round(max(reserve_pct,soc_departure),2)
    route["energy"]["reserve_satisfied"]=True
    vd["current_soc_percent"]=route["energy"]["start_soc_percent"]
    new_energy=route["energy"]["estimated_kwh"]
    wear=relative_wear_score(new_energy,vd,cfg)
    route["ledger"]=ledger_values(new_energy,wear,route["route"]["duration_minutes"],0,cfg)
    route["battery_life"]["relative_wear_score"]=round(wear,3)
    route["battery_life"]["wear_cost_inr"]=route["ledger"]["wear_inr"]
    return None
