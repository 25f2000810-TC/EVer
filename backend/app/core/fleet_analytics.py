"""Fleet dashboard metrics derived only from persisted routes and charging schedules."""
from datetime import datetime, timezone

from ..config import load_config
from ..models import ChargingSchedule, Delivery, OptimizationRun, User, Vehicle


def build_analytics(user:User,db):
    cfg=load_config()
    vehicles=db.query(Vehicle).filter(Vehicle.user_id==user.id).order_by(Vehicle.id).all()
    deliveries=db.query(Delivery).filter(Delivery.user_id==user.id).all()
    runs=db.query(OptimizationRun).filter(OptimizationRun.user_id==user.id).order_by(OptimizationRun.id.desc()).all()
    run=next((row for row in runs if (row.result_json or {}).get("results",{}).get("ever")),None)
    schedule=db.query(ChargingSchedule).filter(ChargingSchedule.user_id==user.id).order_by(ChargingSchedule.id.desc()).first()
    result=((run.result_json or {}).get("results",{}).get("ever") if run else None) or {}
    routes=result.get("routes",[]); summary=result.get("summary",{}); by_id={v.id:v for v in vehicles}
    total_kwh=sum(float(r.get("energy",{}).get("estimated_kwh",0)) for r in routes)
    total_km=sum(float(r.get("route",{}).get("distance_km",0)) for r in routes)
    total_co2=sum(float(r.get("ledger",{}).get("co2_g",0)) for r in routes)
    assigned=sum(len(r.get("delivery_ids",[])) for r in routes)
    by_vehicle=[]; utilization=[]; enroute_charge=swap_kwh=0.0; station_usage={}
    for route in routes:
        vid=int(route["vehicle_id"]); v=by_id.get(vid); name=v.display_name if v else f"Vehicle {vid}"
        km=float(route.get("route",{}).get("distance_km",0)); energy=float(route.get("energy",{}).get("estimated_kwh",0))
        by_vehicle.append({"vehicle_id":vid,"display_name":name,"km":round(km,3),"kwh":round(energy,3),
          "kwh_per_km":round(energy/km,4) if km else None,"deliveries":len(route.get("delivery_ids",[])),
          "share_percent":round(energy/max(total_kwh,.001)*100,2)})
        cap=float(v.battery_capacity_kwh)*(float(v.soh) if v and v.soh is not None else 1.0) if v else 0.0
        start_soc=route.get("energy",{}).get("start_soc_percent"); end_soc=route.get("energy",{}).get("arrival_soc_percent")
        wear=float(route.get("battery_life",{}).get("relative_wear_score",0)); wear_inr=route.get("ledger",{}).get("wear_inr")
        kwh_used=float(route.get("energy",{}).get("estimated_kwh",0))
        utilization.append({"vehicle_id":vid,"display_name":name,"usable_kwh":round(cap,3),"kwh_used":round(kwh_used,3),
          "usable_capacity_used_percent":round(kwh_used/cap*100,2) if cap else None,
          "route_dod_percent":round(max(0,float(start_soc)-float(end_soc)),2) if start_soc is not None and end_soc is not None else None,
          "soc_start_percent":start_soc,"soc_end_percent":end_soc,"soh_percent":round(float(v.soh)*100,2) if v and v.soh is not None else None,
          "relative_wear_score":wear,"wear_cost_inr":wear_inr,"equivalent_cycles":round(kwh_used/cap,4) if cap else None})
        advisor=route.get("energy_advisor") or {}; chosen=advisor.get("chosen")
        option=next((o for o in advisor.get("options",[]) if o.get("type")==chosen and o.get("feasible")),None)
        if option and chosen=="charge":enroute_charge+=float(option.get("energy_kwh",0))
        if option and chosen=="swap":swap_kwh+=float(option.get("energy_kwh",0))
        for stop in route.get("charging_stops",[]):
            sid=stop.get("station_id")
            if not sid:continue
            use=station_usage.setdefault(sid,{"station_id":sid,"name":stop.get("name",""),"type":stop.get("type"),"vehicles":set(),"kwh":0.0})
            use["vehicles"].add(vid)
            if option and option.get("station_id")==sid:use["kwh"]+=float(option.get("energy_kwh",0))
    current_soc=[float(v.soc)*100 for v in vehicles if v.soc is not None]
    current_soh=[float(v.soh)*100 for v in vehicles if v.soh is not None]
    labels=["0-20","20-40","40-60","60-80","80-100"]
    def buckets(values):
        return [{"label":label,"count":sum(1 for x in values if i*20<=x<(i+1)*20 or (i==4 and x==100))} for i,label in enumerate(labels)]
    schedule_results=(schedule.result_json or {}).get("results",{}) if schedule else {}
    coordinated=schedule_results.get("coordinated") or schedule_results.get("uncoordinated")
    baseline=schedule_results.get("uncoordinated") or {}
    coord_summary=(coordinated or {}).get("summary",{}); baseline_summary=baseline.get("summary",{})
    schedule_sessions=(coordinated or {}).get("sessions",[])
    idle_min=sum(max(0,(datetime.fromisoformat(x["end_at"].replace("Z","+00:00"))-datetime.fromisoformat(x["start_at"].replace("Z","+00:00"))).total_seconds()/60) for x in schedule_sessions)
    comparison=(schedule.result_json or {}).get("comparison") if schedule else None
    peak=coord_summary.get("peak_kw"); limit=coord_summary.get("peak_limit_kw")
    warnings=[]
    if not run:warnings.append("No optimization run is available; route energy and battery utilization values are null.")
    if not schedule:warnings.append("No charging schedule is available; depot charging values are null.")
    schedule_energy=coord_summary.get("total_kwh") if coordinated else None
    fleet={"vehicles_total":len(vehicles),"vehicles_available":sum(v.availability=="available" for v in vehicles),
      "avg_soc_percent":round(sum(current_soc)/len(current_soc),2) if current_soc else None,
      "avg_soh_percent":round(sum(current_soh)/len(current_soh),2) if current_soh else None,
      "vehicles_below_reserve":sum(float(v.soc or 0)<float(cfg.get("reserve_soc",.15)) for v in vehicles),
      "soc_buckets":buckets(current_soc),"soh_buckets":buckets(current_soh)}
    energy={"total_kwh":round(total_kwh,3) if run else None,"total_km":round(total_km,3) if run else None,
      "kwh_per_km":round(total_kwh/total_km,4) if run and total_km else None,
      "kwh_per_delivery":round(total_kwh/assigned,4) if run and assigned else None,
      "co2_g":round(total_co2,2) if run else None,"by_vehicle":by_vehicle if run else []}
    depot={"peak_kw":peak,"limit_kw":limit,"utilization_percent":round(float(peak)/float(limit)*100,2) if peak is not None and limit else None}
    charging={"energy_by_method":{"depot_kwh":schedule_energy,"en_route_charge_kwh":round(enroute_charge,3) if run else None,
       "swap_kwh":round(swap_kwh,3) if run else None},
      "effective_inr_per_kwh":coord_summary.get("effective_inr_per_kwh"),"offpeak_share_percent":coord_summary.get("offpeak_share_percent"),
      "charger_utilization_percent":coord_summary.get("charger_utilization_percent"),"peak_kw":peak,"uncoordinated_peak_kw":baseline_summary.get("peak_kw"),
      "cost_saved_inr":-float(comparison["delta_cost_inr"]) if comparison else None,"queue_minutes":coord_summary.get("total_queue_minutes"),
      "charging_idle_minutes":round(idle_min,2) if schedule else None,
      "definition":"Effective INR/kWh is schedule cost divided by depot energy; off-peak share is off-peak delivered energy divided by total; charger utilization is busy minutes divided by charger-minutes available; charging idle minutes sum scheduled session durations; peak is maximum slot load compared with the site limit."}
    infrastructure={"stations":[{"station_id":x["station_id"],"name":x["name"],"type":x["type"],"vehicles_routed":len(x["vehicles"]),"kwh":round(x["kwh"],3)} for x in station_usage.values()],"depot":depot}
    # Backward-compatible dashboard fields are preserved while the richer contract is additive.
    counts={}
    for route in routes:
        for stop in route.get("charging_stops",[]):counts[stop.get("type")]=counts.get(stop.get("type"),0)+1
    stops=sum(counts.values())
    basis={"optimization_id":run.id if run else None,"schedule_id":schedule.id if schedule else None}
    return {"as_of":datetime.now(timezone.utc),"data_source":"live" if run else "demo",
      "basis":basis if run or schedule else None,
      "fleet":fleet,"energy":energy,"battery_utilization":{"is_heuristic":True,"by_vehicle":utilization if run else []},
      "charging_efficiency":charging,"infrastructure":infrastructure,"warnings":warnings,
      "vehicles_count":len(vehicles),"deliveries_count":len(deliveries),"available_vehicles":fleet["vehicles_available"],
      "average_soc_percent":fleet["avg_soc_percent"],"average_soh_percent":fleet["avg_soh_percent"],
      "energy_by_vehicle":[{"vehicle_id":v.id,"display_name":v.display_name,"estimated_kwh":next((x["kwh"] for x in by_vehicle if x["vehicle_id"]==v.id),None)} for v in vehicles],
      "charging_vs_swap_share":{"charge":round(counts.get("charge",0)/stops,3) if stops else (0.0 if run else None),
        "swap":round(counts.get("swap",0)/stops,3) if stops else (0.0 if run else None)},
      "inr_per_delivery":round(float(summary.get("total_inr",0))/assigned,2) if run and assigned else None,
      "co2_g":round(total_co2,2) if run else None,"assumptions_version":str(cfg.get("config_version","demo-0.1"))}
