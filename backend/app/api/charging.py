from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..config import load_config
from ..core.calc import clamp
from ..db import get_db
from ..models import ChargingSchedule, OptimizationRun, User, Vehicle
from ..schemas import ChargingScheduleRequest, ChargingScheduleResponse
from ..security import ApiError, current_user
from ..services.charging_scheduler import create_schedule

router=APIRouter()
IST=ZoneInfo("Asia/Kolkata")


def _local_time(value):
    if value.tzinfo is None:return value.replace(tzinfo=IST)
    return value.astimezone(IST)


@router.post("/charging/schedule",response_model=ChargingScheduleResponse)
def create_charging_schedule(payload:ChargingScheduleRequest,user:User=Depends(current_user),db:Session=Depends(get_db)):
    cfg=load_config(); now=datetime.now(IST)
    if payload.window_start_at is None:
        start=now.replace(hour=18,minute=0,second=0,microsecond=0)
        if now>=start:start+=timedelta(days=1)
    else:start=_local_time(payload.window_start_at)
    end=_local_time(payload.window_end_at) if payload.window_end_at else start+timedelta(hours=12)
    if end<=start:raise ApiError(422,"VALIDATION_ERROR","Check the highlighted fields.",{"window_end_at":"must be after window_start_at"})
    if end-start<timedelta(hours=4):raise ApiError(422,"VALIDATION_ERROR","Check the highlighted fields.",{"window_end_at":"window must be at least 4 hours"})
    run=None
    if payload.optimization_id is not None:
        run=db.get(OptimizationRun,payload.optimization_id)
        if run is None:raise ApiError(404,"NOT_FOUND","Optimization run was not found.")
        if run.user_id!=user.id:raise ApiError(403,"FORBIDDEN","This optimization belongs to another user.")
    else:
        run=db.query(OptimizationRun).filter(OptimizationRun.user_id==user.id).order_by(OptimizationRun.created_at.desc(),OptimizationRun.id.desc()).first()
    result_fleet=((run.result_json or {}).get("results",{}).get("ever") if run else None) or {}
    route_by_vehicle={int(r["vehicle_id"]):r for r in result_fleet.get("routes",[])}
    run_start=start
    if run:
        saved_start=((run.request_snapshot or {}).get("body") or {}).get("shift_start_at")
        if saved_start:
            try:run_start=_local_time(datetime.fromisoformat(saved_start.replace("Z","+00:00")))
            except (ValueError,TypeError):run_start=start
    charger_count=payload.charger_count or int(cfg.get("depot_charger_count",3))
    # The form has historically sent charger/site power in watts despite the
    # API fields being named in kW. Large values are unambiguously W in this
    # depot planner; normalize them once at the API boundary.
    charger_kw_in_watts=payload.charger_kw is not None and payload.charger_kw>=1000
    site_limit_in_watts=payload.site_power_limit_kw is not None and payload.site_power_limit_kw>=1000
    charger_kw=(payload.charger_kw/1000 if charger_kw_in_watts else payload.charger_kw) or float(cfg.get("depot_charger_kw",7.4))
    site_limit=(payload.site_power_limit_kw/1000 if site_limit_in_watts else payload.site_power_limit_kw) or round(.60*charger_count*charger_kw,1)
    reserve=float(cfg.get("reserve_soc",.15)); efficiency=float(cfg.get("charge_effective_power_factor",.8))
    plans=[]; skipped=[]
    for vehicle in db.query(Vehicle).filter(Vehicle.user_id==user.id).order_by(Vehicle.id).all():
        usable=float(vehicle.battery_capacity_kwh)*(float(vehicle.soh) if vehicle.soh is not None else 1.0)
        route=route_by_vehicle.get(vehicle.id)
        route_arrival_soc=(route or {}).get("energy",{}).get("arrival_soc_percent")
        start_soc=float(route_arrival_soc if route_arrival_soc is not None else vehicle.soc*100)
        next_energy=float((route or {}).get("energy",{}).get("estimated_kwh",0)) if run else usable*.60
        route_minutes=float((route or {}).get("route",{}).get("duration_minutes",0)) if route else 0.0
        arrival=max(start,run_start+timedelta(minutes=route_minutes)) if route else start
        plan={"vehicle_id":vehicle.id,"display_name":vehicle.display_name,"usable_kwh":usable,"start_soc_percent":start_soc,
          "next_day_energy_kwh":next_energy,"ready_by_at":end,"arrival_at":arrival}
        if vehicle.availability=="maintenance":plan["skip_reason"]="Vehicle is in maintenance and was skipped."
        elif vehicle.charging_method=="swap" and vehicle.swap_compatible:plan["skip_reason"]="Swap-only vehicle is not eligible for depot plug-in charging."
        if plan.get("skip_reason"):
            skipped.append(plan); plans.append(plan); continue
        if payload.target_soc_percent is None:
            target=clamp(reserve+next_energy/max(usable,.001)+.10,.50,.90)*100
        else:target=float(payload.target_soc_percent)
        target=max(start_soc,target)
        plan["target_soc_percent"]=target
        plan["energy_needed_kwh"]=max(0.0,(target-start_soc)*usable/100)
        max_kw=min(charger_kw,float(vehicle.charging_power_kw or charger_kw))
        plan["power_kw"]=max_kw*efficiency
        plans.append(plan)
    computed=create_schedule(plans,start,end,charger_count,charger_kw,site_limit,payload.slot_minutes,payload.mode,cfg)
    status=computed["status"]
    body={"schedule_id":0,"status":status,"data_source":"live" if run else "demo",
      "assumptions_version":str(cfg.get("config_version","demo-0.1")),"results":computed["results"],
      "comparison":computed["comparison"],"warnings":computed["warnings"]}
    if skipped:body["warnings"].append(f"{len(skipped)} swap-only or maintenance vehicle(s) were skipped with a reason.")
    if charger_kw_in_watts:body["warnings"].append("charger_kw was supplied in watts and converted to kW.")
    if site_limit_in_watts:body["warnings"].append("site_power_limit_kw was supplied in watts and converted to kW.")
    if site_limit>charger_count*charger_kw+1e-8:body["warnings"].append("site limit exceeds installed charger capacity")
    stored_plans=[{k:(v.isoformat() if isinstance(v,datetime) else v) for k,v in plan.items()} for plan in plans]
    snapshot={"request":payload.model_dump(mode="json"),"window_start_at":start.isoformat(),"window_end_at":end.isoformat(),
      "charger_count":charger_count,"charger_kw":charger_kw,"site_power_limit_kw":site_limit,"vehicle_plans":stored_plans,
      "optimization_id":run.id if run else None,"config":cfg}
    row=ChargingSchedule(user_id=user.id,input_snapshot=snapshot,result_json=body);db.add(row);db.commit();db.refresh(row)
    body["schedule_id"]=row.id;row.result_json=body;db.commit()
    return body


@router.get("/charging/schedule/{schedule_id}",response_model=ChargingScheduleResponse)
def get_charging_schedule(schedule_id:int,user:User=Depends(current_user),db:Session=Depends(get_db)):
    row=db.get(ChargingSchedule,schedule_id)
    if row is None:raise ApiError(404,"NOT_FOUND","Charging schedule was not found.")
    if row.user_id!=user.id:raise ApiError(403,"FORBIDDEN","This charging schedule belongs to another user.")
    return row.result_json
