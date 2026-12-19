"""Demo route planning endpoints. Distance is haversine × circuity; time uses vehicle speed."""
from datetime import datetime, timezone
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
from ..optimizer.postprocess import postprocess_route
from ..schemas import (OptimizeRequest, OptimizeResponse, RouteRecommendRequest,
                       RouteRecommendResponse, BreakevenResponse)
from ..security import ApiError, current_user
from ..serializers import to_station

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
        item = to_station(row)
        d1 = haversine_km(*origin, row.latitude, row.longitude)
        d2 = haversine_km(row.latitude, row.longitude, *destination)
        compatible = (row.type == "swap" and vehicle.swap_compatible) or (
            row.type == "charger" and (not vehicle.connector_type or vehicle.connector_type in (row.connector_types or [])))
        out.append(({**item, "connector_compatible": bool(compatible)}, d1 + d2))
    out.sort(key=lambda pair: pair[1])
    return [item for item, _ in out[:10]]


def _advisor(vehicle, energy, usable, stations, cfg, origin=(0,0), destination=(0,0), reserve_pct=15, deadline_slack=None):
    vd=_vehicle_dict(vehicle)
    return advise(vd,{"usable_kwh":usable,"current_soc_percent":vehicle.soc*100,
       "reserve_soc_percent":reserve_pct,"energy_kwh":energy,"current_location":origin,
       "destination":destination,"deadline_slack_minutes":deadline_slack},stations,cfg)


@router.post("/route/recommend", response_model=RouteRecommendResponse)
def recommend(payload: RouteRecommendRequest, user: User = Depends(current_user), db: Session = Depends(get_db)):
    cfg = load_config(); origin = (payload.origin.latitude, payload.origin.longitude)
    dest = (payload.destination.latitude, payload.destination.longitude); load = payload.payload_kg or 0.0
    query = db.query(Vehicle).filter(Vehicle.user_id == user.id)
    if payload.vehicle_ids is not None: query = query.filter(Vehicle.id.in_(payload.vehicle_ids))
    vehicles = query.order_by(Vehicle.id).all(); stations_db = db.query(Station).all()
    rankings=[]; candidates=[]; advisor_by_vehicle={}
    efficiency_best=min((energy_kwh(1.0,_vehicle_dict(v),load,cfg) for v in vehicles),default=0.0)
    reserve = payload.reserve_soc_percent if payload.reserve_soc_percent is not None else RESERVE
    for v in vehicles:
        vd, dist, mins, energy, usable, remaining, feasible = _trip(v, origin, dest, load, cfg, reserve)
        codes, reasons = _reasons(vd, load, remaining, usable * reserve / 100, mins, payload.deadline_at, origin, dest, cfg)
        stations=_station_rows(db,origin,dest,v)
        slack=None
        if payload.deadline_at:
            dt=payload.deadline_at if payload.deadline_at.tzinfo else payload.deadline_at.replace(tzinfo=timezone.utc)
            slack=max(0,(dt-datetime.now(timezone.utc)).total_seconds()/60)
        advisor=_advisor(v,energy,usable,stations,cfg,origin,dest,reserve,slack)
        advisor_by_vehicle[v.id]=(advisor,stations)
        assisted=bool(payload.allow_charging_stops and advisor["required"] and advisor["chosen"] in ("charge","swap"))
        if assisted:
            pairs=[(c,r) for c,r in zip(codes,reasons) if c not in ("BELOW_RESERVE","NO_BATTERY_RANGE")]
            codes=[c for c,_ in pairs]; reasons=[r for _,r in pairs]
            feasible=(load<=vd["payload_capacity_kg"] and v.availability=="available")
        if payload.deadline_at:
            dt = payload.deadline_at if payload.deadline_at.tzinfo else payload.deadline_at.replace(tzinfo=timezone.utc)
            feasible = feasible and mins <= max(0, (dt - datetime.now(timezone.utc)).total_seconds()/60)
        if not feasible and not codes:
            codes, reasons = ["NO_BATTERY_RANGE"], ["Vehicle cannot complete the trip within its reserve."]
        wear = relative_wear_score(energy, vd, cfg); ledger = ledger_values(energy, wear, mins, 0, cfg)
        margin_score = max(0, min(100, (remaining / max(usable, .01) - reserve / 100) * 100 / max(.01, 1-reserve/100)))
        payload_fit = max(0, min(100, 100 - max(0, vd["payload_capacity_kg"]-load) / max(1, vd["payload_capacity_kg"])*35))
        effective = energy_kwh(1.0,vd,load,cfg)
        efficiency = min(100.0, 100.0*efficiency_best/max(effective,0.0001))
        time_score = 100.0 if payload.deadline_at is None else max(0, min(100, 50 + (max(0,(payload.deadline_at.replace(tzinfo=timezone.utc) if payload.deadline_at.tzinfo is None else payload.deadline_at)-datetime.now(timezone.utc)).total_seconds()/60-mins)*2))
        score=round(.25*margin_score+.25*payload_fit+.25*efficiency+.15*time_score+.10*100,2)
        rankings.append({"vehicle_id":v.id,"rank":None,"score":score if feasible else None,"feasible":feasible,
                         "reason_codes":codes,"reasons":reasons,"total_inr":ledger["total_inr"] if feasible else None,
                         "relative_wear_score":round(wear,3) if feasible else None})
        if feasible: candidates.append((ledger["total_inr"],v,vd,dist,mins,energy,usable,remaining,wear,ledger,score))
    candidates.sort(key=lambda c: (c[0] + (c[8] if payload.objective == "battery_wear" else 0), -c[10]))
    for rank, cand in enumerate(candidates,1):
        next(x for x in rankings if x["vehicle_id"]==cand[1].id)["rank"]=rank
    chosen=candidates[0] if candidates else None; run_id=None
    if chosen:
        _,v,vd,dist,mins,energy,usable,remaining,wear,ledger,score=chosen
        advisor,stations=advisor_by_vehicle[v.id]
        route={"distance_km":round(dist,3),"duration_minutes":round(mins,2),"geometry":line_geometry([origin,dest]),"geometry_source":"straight_line","distance_source":"estimated"}
        energy_block={"estimated_kwh":round(energy,3),"start_soc_percent":round(v.soc*100,2),"arrival_soc_percent":round(max(0,remaining/usable*100),2) if usable else None,"reserve_soc_percent":reserve,"reserve_satisfied":remaining>=usable*reserve/100}
        battery={"relative_wear_score":round(wear,3),"wear_cost_inr":ledger["wear_inr"],"explanation":"Relative wear proxy based on route energy and battery health.","is_heuristic":True}
        near=[{**to_station(s),"connector_compatible": None if not s.connector_types else v.connector_type in s.connector_types} for s in stations_db if haversine_km(*origin,s.latitude,s.longitude)<=25][:10]
        explanation=["Vehicle starts at the origin; energy is estimated one-way from origin to destination.",f"Selected {v.display_name} with suitability score {score:.1f}."]
        warnings=["Distance is an estimate using haversine distance × 1.3; geometry is straight-line."]
        std=candidates[0]
        comparison={"standard_vehicle_id":std[1].id,"evision_vehicle_id":v.id,"changed":False,"delta_total_inr":0.0,"delta_relative_wear":0.0,"delta_minutes":0.0,"explanations":["Comparison uses the same feasible vehicle ranking in this prototype."]} if payload.mode=="compare" else None
        charging_stops=[]
        if advisor["required"] and advisor["chosen"] in ("charge","swap"):
            opt=next(o for o in advisor["options"] if o["feasible"] and o["type"]==advisor["chosen"])
            station=next((s for s in stations if s["id"]==opt["station_id"]),None)
            if station:
                into=haversine_km(*origin,station["latitude"],station["longitude"])*float(cfg.get("circuity_factor",1.3))
                station_energy=energy_kwh(into,vd,load,cfg)
                arrival_soc=max(0,v.soc*100-100*station_energy/max(usable,.001))
                power=min(float(station.get("power_kw") or 7),float(v.charging_power_kw or 7))
                stop_minutes=(opt["energy_kwh"]/max(.1,power*float(cfg.get("charge_effective_power_factor",.8)))*60) if opt["type"]=="charge" else float(cfg.get("swap_time_min",3))
                charging_stops=[{"station_id":station["id"],"name":station["name"],"latitude":station["latitude"],"longitude":station["longitude"],"type":station["type"],"operator":station["operator"],"connector_types":station["connector_types"],"connector_compatible":True,"availability":station["availability"],"availability_as_of":station["availability_as_of"],"source":station["source"],"detour_km":opt["detour_km"],"estimated_charge_minutes":round(stop_minutes,2),"soc_arrival_percent":round(arrival_soc,2),"soc_departure_percent":round(min(100,arrival_soc+100*opt["energy_kwh"]/max(usable,.001)),2)}]
                energy_block["arrival_soc_percent"]=charging_stops[0]["soc_departure_percent"]
                energy_block["reserve_satisfied"]=energy_block["arrival_soc_percent"]>=reserve
        response={"optimization_id":0,"status":"success","data_source":"live","recommended_vehicle_id":v.id,"suitability_score":score,"route":route,"energy":energy_block,"battery_life":battery,"energy_advisor":advisor if advisor["required"] else None,"ledger":ledger,"charging_stops":charging_stops,"nearby_stations":near,"vehicle_rankings":rankings,"explanation":explanation,"comparison":comparison,"warnings":warnings}
    else:
        response={"optimization_id":0,"status":"infeasible","data_source":"live","recommended_vehicle_id":None,"suitability_score":None,"route":None,"energy":None,"battery_life":None,"energy_advisor":None,"ledger":None,"charging_stops":[],"nearby_stations":[],"vehicle_rankings":rankings,"explanation":["No available vehicle can complete this one-way trip within constraints."],"comparison":None,"warnings":[]}
    response = RouteRecommendResponse.model_validate(response).model_dump(mode="json")
    run=OptimizationRun(user_id=user.id,request_snapshot={"kind":"recommend","body":payload.model_dump(mode="json")},result_json=response)
    db.add(run); db.commit(); db.refresh(run); response["optimization_id"]=run.id; run.result_json=response; db.commit()
    return response


def _fleet_plan(deliveries, vehicles, depot, cfg, reserve_pct, mode, forced_assignments=None, stations=None):
    # Greedy insertion by priority; cost includes distance, time, energy and (for EVision) wear.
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
            vd=_vehicle_dict(v); pos=current[v.id]; to_d=haversine_km(*pos,d.dest_lat,d.dest_lon)*1.3
            back=haversine_km(d.dest_lat,d.dest_lon,*depot)*1.3
            e=energy_kwh(to_d+back,vd,loads[v.id]+d.payload_kg,cfg); usable=vd["battery_capacity_kwh"]*vd["soh_percent"]/100
            if (soc[v.id]*usable-e) < usable*reserve_pct/100: continue
            speed=speed_kmph(vd,cfg); mins=(to_d+back)/speed*60+d.service_minutes
            cost=to_d*cfg["c_dist_inr_per_km"]+mins*cfg["c_time_inr_per_min"]+e*cfg["tariff_inr_per_kwh"]["standard"]
            wear=relative_wear_score(e,vd,cfg)
            if mode=="evision": cost+=wear_cost_inr(wear,cfg)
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
            leg_distance=haversine_km(*pos,d.dest_lat,d.dest_lon)*float(cfg.get("circuity_factor",1.3))
            leg_energy=energy_kwh(leg_distance,vd,load,cfg)
            leg_minutes=leg_distance/speed*60
            soc_now=max(0.0,soc_now-leg_energy/max(usable,.001))
            dta["distance"]+=leg_distance; dta["energy"]+=leg_energy; dta["minutes"]+=leg_minutes+d.service_minutes
            dta["stops"].append({"type":"delivery","ref_id":str(d.id),"latitude":d.dest_lat,"longitude":d.dest_lon,"eta_minutes":round(dta["minutes"],1),"soc_arrival_percent":round(soc_now*100,2),"soc_departure_percent":round(soc_now*100,2)})
            load=max(0.0,load-d.payload_kg); pos=(d.dest_lat,d.dest_lon)
        back=haversine_km(*pos,*depot)*float(cfg.get("circuity_factor",1.3))
        back_e=energy_kwh(back,vd,load,cfg); dta["distance"]+=back; dta["energy"]+=back_e; dta["minutes"]+=back/speed*60
        soc_now=max(0.0,soc_now-back_e/max(usable,.001))
        dta["stops"].append({"type":"depot","ref_id":None,"latitude":depot[0],"longitude":depot[1],"eta_minutes":round(dta["minutes"],1),"soc_arrival_percent":round(soc_now*100,2),"soc_departure_percent":None})
        wear=relative_wear_score(dta["energy"],vd,cfg); ledger=ledger_values(dta["energy"],wear,dta["minutes"],0,cfg)
        points=[(depot[0],depot[1])]+[(d.dest_lat,d.dest_lon) for d in assigned]+[depot]
        route_advisor=_advisor(v,dta["energy"],usable,stations or [],cfg,depot,(assigned[-1].dest_lat,assigned[-1].dest_lon),reserve_pct*100)
        fleet_routes.append({"vehicle_id":v.id,"delivery_ids":[d.id for d in assigned],"route":{"distance_km":round(dta["distance"],3),"duration_minutes":round(dta["minutes"],2),"geometry":line_geometry(points),"geometry_source":"straight_line","distance_source":"estimated"},
          "energy":{"estimated_kwh":round(dta["energy"],3),"start_soc_percent":round(v.soc*100,2),"arrival_soc_percent":round(max(0,(v.soc*vd["battery_capacity_kwh"]*vd["soh_percent"]/100-dta["energy"])/(vd["battery_capacity_kwh"]*vd["soh_percent"]/100)*100),2),"reserve_soc_percent":reserve_pct*100,"reserve_satisfied":True},
          "battery_life":{"relative_wear_score":round(wear,3),"wear_cost_inr":ledger["wear_inr"],"explanation":"Relative wear is a heuristic proxy.","is_heuristic":True},"energy_advisor":route_advisor if route_advisor["required"] else None,"ledger":ledger,"charging_stops":[],"stops":dta["stops"],"suitability_score":None,"explanation":["Route starts and ends at depot; energy includes return leg."]})
        summary["vehicles_used"]+=1; summary["deliveries_assigned"]+=len(assigned); summary["distance_km"]+=dta["distance"]; summary["energy_kwh"]+=dta["energy"]; summary["duration_minutes"]+=dta["minutes"]; summary["relative_wear_score"]+=wear; summary["total_inr"]+=ledger["total_inr"]; summary["co2_g"]+=ledger["co2_g"]
    summary={k:round(v,2) for k,v in summary.items()}
    return {"summary":summary,"routes":fleet_routes,"unassigned":unassigned}


def _postprocess_fleet(result, deliveries, vehicles, depot, cfg, reserve, mode, stations):
    delivery_map={d.id:d for d in deliveries}; vehicle_map={v.id:v for v in vehicles}
    forced={r["vehicle_id"]:list(r["delivery_ids"]) for r in result["routes"]}
    failed=[]
    for route in result["routes"]:
        failure=postprocess_route(route,vehicle_map[route["vehicle_id"]],delivery_map,depot,stations,cfg,reserve)
        if failure:
            failed.append(failure)
            if failure["delivery_id"] in forced.get(route["vehicle_id"],[]): forced[route["vehicle_id"]].remove(failure["delivery_id"])
    if failed:
        # Rebuild response numbers from the current assignments only; the solver is not re-run.
        result=_fleet_plan(deliveries,vehicles,depot,cfg,reserve,mode,forced,stations)
        for failure in failed:
            item=next((x for x in result["unassigned"] if x["delivery_id"]==failure["delivery_id"]),None)
            if item:
                item["reason_codes"]=failure["reason_codes"]; item["reasons"]=failure["reasons"]
    routes=result["routes"]
    summary=result["summary"]
    summary["vehicles_used"]=len(routes)
    summary["deliveries_assigned"]=sum(len(r["delivery_ids"]) for r in routes)
    for key,path in (("distance_km",("route","distance_km")),("duration_minutes",("route","duration_minutes")),
                     ("energy_kwh",("energy","estimated_kwh")),("relative_wear_score",("battery_life","relative_wear_score")),
                     ("total_inr",("ledger","total_inr")),("co2_g",("ledger","co2_g"))):
        summary[key]=round(sum(float(r[path[0]][path[1]]) for r in routes),2)
    return result


@router.post("/optimize", response_model=OptimizeResponse)
def optimize(payload: OptimizeRequest, user: User=Depends(current_user), db: Session=Depends(get_db)):
    cfg=load_config(); depot=(payload.depot.latitude,payload.depot.longitude)
    deliveries=db.query(Delivery).filter(Delivery.user_id==user.id,Delivery.id.in_(payload.delivery_ids)).all()
    if len(deliveries)!=len(set(payload.delivery_ids)): raise ApiError(404,"NOT_FOUND","One or more deliveries were not found for this user.")
    vehicles=db.query(Vehicle).filter(Vehicle.user_id==user.id).order_by(Vehicle.id).all()
    reserve=(payload.reserve_soc_percent if payload.reserve_soc_percent is not None else RESERVE)/100
    modes=("standard","evision") if payload.mode=="compare" else (payload.mode,)
    results={}; solver_fallback=False; stations=[to_station(s) for s in db.query(Station).all()]
    for mode in modes:
        try:
            assignments,dropped=solve_routes(deliveries,vehicles,depot,cfg,reserve,mode,
                payload.max_solve_seconds or 8,payload.shift_start_at)
            if not any(assignments.values()): raise RuntimeError("RoutingModel assigned no deliveries")
            results[mode]=_fleet_plan(deliveries,vehicles,depot,cfg,reserve,mode,assignments,stations)
        except Exception:
            solver_fallback=True
            results[mode]=_fleet_plan(deliveries,vehicles,depot,cfg,reserve,mode,stations=stations)
        results[mode]=_postprocess_fleet(results[mode],deliveries,vehicles,depot,cfg,reserve,mode,stations)
    comparison=None
    if len(modes)==2:
        a,b=results["standard"],results["evision"]
        amap={r["vehicle_id"]:r["delivery_ids"] for r in a["routes"]}; bmap={r["vehicle_id"]:r["delivery_ids"] for r in b["routes"]}
        changed=sorted(k for k in set(amap)|set(bmap) if amap.get(k)!=bmap.get(k))
        comparison={"delta_total_inr":round(b["summary"]["total_inr"]-a["summary"]["total_inr"],2),"delta_relative_wear":round(b["summary"]["relative_wear_score"]-a["summary"]["relative_wear_score"],2),"delta_minutes":round(b["summary"]["duration_minutes"]-a["summary"]["duration_minutes"],2),"changed_vehicle_ids":changed,"explanations":["Standard and EVision use identical feasible route assignment costs, with EVision adding battery wear."]}
    status="success" if all(not r["unassigned"] for r in results.values()) else "partial"
    warnings=["Distance uses haversine × 1.3; travel time uses category speed. Routes are straight-line estimates."]
    if solver_fallback: warnings.append("OR-Tools returned an error or no assignment; greedy fallback was used.")
    response={"optimization_id":0,"status":status,"data_source":"live","matrix_source":"haversine","results":results,"comparison":comparison,"warnings":warnings}
    response=OptimizeResponse.model_validate(response).model_dump(mode="json")
    run=OptimizationRun(user_id=user.id,request_snapshot={"kind":"optimize","body":payload.model_dump(mode="json")},result_json=response); db.add(run); db.commit(); db.refresh(run)
    response["optimization_id"]=run.id; run.result_json=response; db.commit(); return response


@router.get("/optimize/{optimization_id}", response_model=OptimizeResponse)
def get_optimization(optimization_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    run=db.get(OptimizationRun,optimization_id)
    if run is None: raise ApiError(404,"NOT_FOUND","Optimization was not found.")
    if run.user_id!=user.id: raise ApiError(403,"FORBIDDEN","This optimization belongs to another user.")
    return run.result_json


@router.get("/advisor/breakeven",response_model=BreakevenResponse)
def breakeven(vehicle_id:int=Query(),km_min:float=Query(default=40,gt=0),km_max:float=Query(default=200,gt=0),
              user:User=Depends(current_user),db:Session=Depends(get_db)):
    if km_max<km_min: raise ApiError(422,"VALIDATION_ERROR","Check the highlighted fields.",{"km_max":"must be greater than or equal to km_min"})
    vehicle=db.get(Vehicle,vehicle_id)
    if vehicle is None: raise ApiError(404,"NOT_FOUND","Vehicle not found.")
    if vehicle.user_id!=user.id: raise ApiError(403,"FORBIDDEN","This vehicle belongs to another user.")
    cfg=load_config(); vd=_vehicle_dict(vehicle)
    e_per_km=consumption_kwh_per_km(vd)
    usable=float(vd["battery_capacity_kwh"])*float(vd["soh_percent"] or 100)/100
    reserve=float(cfg.get("reserve_soc",.15)); available=usable*max(0,float(vd["current_soc_percent"])/100-reserve)
    offpeak=float(cfg.get("tariff_inr_per_kwh",{}).get("offpeak",6))
    standard=float(cfg.get("tariff_inr_per_kwh",{}).get("standard",8))
    price=float(cfg.get("swap_price_inr_per_kwh",34))
    step=max(1.0,(km_max-km_min)/20)
    kms=[]; charge=[]; swap=[]
    km=km_min
    while km<=km_max+1e-9:
        energy=km*e_per_km
        overnight=min(energy,available); enroute=max(0,energy-available)
        charge_power=max(.1,float(vd.get("charging_power_kw") or 7)*float(cfg.get("charge_effective_power_factor",.8)))
        charge_time_h=enroute/charge_power
        charge_cost=(overnight*offpeak+enroute*standard+charge_time_h*60*float(cfg.get("idle_cost_inr_per_min",2)))/km
        swapped_kwh=usable*max(.01,float(cfg.get("swap_soc_after",.95))-reserve)
        swaps_needed=(enroute/swapped_kwh) if swapped_kwh else 0
        swap_cost=(overnight*offpeak+enroute*price+swaps_needed*float(cfg.get("swap_time_min",3))*float(cfg.get("c_time_inr_per_min",2)))/km
        kms.append(round(km,2)); charge.append(round(charge_cost,3)); swap.append(round(swap_cost,3)); km+=step
    cross=next((kms[i] for i in range(len(kms)) if kms[i]*e_per_km>available and swap[i]<charge[i]),None)
    return {"vehicle_id":vehicle.id,"km":kms,"charge_inr_per_km":charge,"swap_inr_per_km":swap,
            "crossover_km":cross,"assumptions_version":str(cfg.get("config_version","demo-0.1"))}
