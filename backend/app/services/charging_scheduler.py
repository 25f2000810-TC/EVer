"""Greedy time-slot depot charging schedules with a tariff-aware improvement pass."""
from __future__ import annotations

import math
from datetime import datetime, timedelta

from ..core.calc import carbon_g_per_kwh, clamp, time_of_day_tariff


def _band(at, cfg):
    peak=cfg.get("tariff_hours",{}).get("peak",[18,22])
    offpeak=cfg.get("tariff_hours",{}).get("offpeak",[22,6])
    if peak[0] <= at.hour < peak[1]: return "peak"
    if at.hour >= offpeak[0] or at.hour < offpeak[1]: return "offpeak"
    return "standard"


def _idx(at,start,slot_minutes):
    minutes=(at-start).total_seconds()/60
    return max(0,math.ceil(minutes/slot_minutes-1e-9))


def _plan_cost(energy,power_kw,start_idx,duration_slots,window_start,slot_minutes,cfg):
    remaining=energy; total=offpeak=0.0
    for i in range(start_idx,start_idx+duration_slots):
        delivered=min(remaining,power_kw*slot_minutes/60)
        at=window_start+timedelta(minutes=i*slot_minutes)
        total+=delivered*time_of_day_tariff(cfg,at.hour)
        if _band(at,cfg)=="offpeak": offpeak+=delivered
        remaining-=delivered
    return total,offpeak


def _session(plan,charger,start_idx,duration_slots,queue,window_start,slot_minutes,cfg,met_deadline):
    energy=float(plan["energy_needed_kwh"]); power=float(plan["power_kw"])
    start=window_start+timedelta(minutes=start_idx*slot_minutes)
    end=start+timedelta(minutes=duration_slots*slot_minutes)
    cost,offpeak=_plan_cost(energy,power,start_idx,duration_slots,window_start,slot_minutes,cfg)
    usable=max(.001,float(plan["usable_kwh"]))
    end_soc=min(100.0,float(plan["start_soc_percent"])+energy/usable*100)
    return {"vehicle_id":int(plan["vehicle_id"]),"charger_index":int(charger),"start_at":start.isoformat(),"end_at":end.isoformat(),
      "energy_kwh":round(energy,4),"start_soc_percent":round(float(plan["start_soc_percent"]),2),"end_soc_percent":round(end_soc,2),
      "cost_inr":round(cost,2),"co2_g":round(energy*carbon_g_per_kwh(cfg),2),"ready_by_at":plan["ready_by_at"].isoformat(),
      "met_deadline":bool(met_deadline),"queued_minutes":round(float(queue),2),
      "_start_idx":start_idx,"_duration_slots":duration_slots,"_power_kw":power,"_energy":energy,"_offpeak":offpeak}


def _profile(sessions,start,end,slot_minutes,limit):
    count=max(0,math.ceil((end-start).total_seconds()/60/slot_minutes))
    active=[0.0]*count
    for session in sessions:
        if not session.get("_duration_slots"): continue
        i=session["_start_idx"]
        for j in range(i,min(count,i+session["_duration_slots"])):
            active[j]+=session["_power_kw"]
    return active


def _result(plans,start,end,charger_count,site_limit,charger_kw,slot_minutes,cfg,coordinated):
    slot_hours=slot_minutes/60
    slot_count=max(0,math.floor((end-start).total_seconds()/60/slot_minutes))
    sessions=[]; unscheduled=[]; ready_without_charge=0; eligible=0
    for p in plans:
        if p.get("skip_reason"):
            unscheduled.append({"vehicle_id":p["vehicle_id"],"reason":p["skip_reason"]})
            continue
        eligible+=1
        if p["energy_needed_kwh"]<=1e-6:
            ready_without_charge+=1
    required=[p for p in plans if not p.get("skip_reason") and p["energy_needed_kwh"]>1e-6]
    if coordinated:
        grid=[0.0]*slot_count; charger_busy=[[False]*slot_count for _ in range(charger_count)]
        ordered=sorted(required,key=lambda p:(p["ready_by_at"],-p["energy_needed_kwh"],p["vehicle_id"]))
        for p in ordered:
            slots=max(1,math.ceil(p["energy_needed_kwh"]/max(.001,p["power_kw"]*slot_hours)-1e-12))
            earliest=_idx(max(start,p["arrival_at"]),start,slot_minutes)
            latest=slot_count-slots
            due_latest=min(latest,math.floor((p["ready_by_at"]-start).total_seconds()/60/slot_minutes)-slots)
            choices=[]
            if due_latest>=earliest:
                for ci in range(charger_count):
                    for si in range(earliest,due_latest+1):
                        if si<0 or si+slots>slot_count: continue
                        if any(charger_busy[ci][j] for j in range(si,si+slots)): continue
                        if any(grid[j]+p["power_kw"]>site_limit+1e-8 for j in range(si,si+slots)): continue
                        cost,_=_plan_cost(p["energy_needed_kwh"],p["power_kw"],si,slots,start,slot_minutes,cfg)
                        finish=si+slots; choices.append((cost,-finish,ci,si,True))
            if not choices:
                # Deadline miss fallback: earliest block still satisfying charger and site limits.
                for ci in range(charger_count):
                    for si in range(earliest,max(earliest,latest)+1):
                        if si<0 or si+slots>slot_count: continue
                        if any(charger_busy[ci][j] for j in range(si,si+slots)): continue
                        if any(grid[j]+p["power_kw"]>site_limit+1e-8 for j in range(si,si+slots)): continue
                        cost,_=_plan_cost(p["energy_needed_kwh"],p["power_kw"],si,slots,start,slot_minutes,cfg)
                        choices.append((cost,si,ci,si,False))
                if choices:
                    choices.sort(key=lambda x:(x[3],x[0],x[2]))
                    _,_,ci,si,met=choices[0]
                else:
                    unscheduled.append({"vehicle_id":p["vehicle_id"],"reason":"No contiguous charger block fits within the window and site power limit."})
                    continue
            else:
                choices.sort(key=lambda x:(x[0],x[1],x[2]))
                _,_,ci,si,met=choices[0]
            for j in range(si,si+slots): charger_busy[ci][j]=True; grid[j]+=p["power_kw"]
            queue=max(0.0,(start+timedelta(minutes=si*slot_minutes)-p["arrival_at"]).total_seconds()/60)
            item=_session(p,ci+1,si,slots,queue,start,slot_minutes,cfg,met)
            sessions.append(item)
            if met: ready_without_charge+=1
        # Local one-slot tariff improvement, retaining charger and site constraints.
        for item in sorted(sessions,key=lambda s:s["start_at"]):
            original=item["_start_idx"]; best=original
            def fits(candidate):
                end_i=candidate+item["_duration_slots"]
                if candidate<0 or end_i>slot_count:return False
                for other in sessions:
                    if other is item:continue
                    oi=other["_start_idx"]; oe=oi+other["_duration_slots"]
                    if other["charger_index"]==item["charger_index"] and max(candidate,oi)<min(end_i,oe):return False
                for j in range(candidate,end_i):
                    load=item["_power_kw"]+sum(o["_power_kw"] for o in sessions if o is not item and o["_start_idx"]<=j<o["_start_idx"]+o["_duration_slots"])
                    if load>site_limit+1e-8:return False
                end_at=start+timedelta(minutes=end_i*slot_minutes)
                return item["met_deadline"] is False or end_at<=datetime.fromisoformat(item["ready_by_at"])
            best_cost,_=_plan_cost(item["_energy"],item["_power_kw"],best,item["_duration_slots"],start,slot_minutes,cfg)
            for candidate in (original-1,original+1):
                if fits(candidate):
                    cost,_=_plan_cost(item["_energy"],item["_power_kw"],candidate,item["_duration_slots"],start,slot_minutes,cfg)
                    if cost<best_cost-1e-8:best,best_cost=candidate,cost
            if best!=original:
                item["_start_idx"]=best
                item["start_at"]=(start+timedelta(minutes=best*slot_minutes)).isoformat()
                item["end_at"]=(start+timedelta(minutes=(best+item["_duration_slots"])*slot_minutes)).isoformat()
                item["cost_inr"]=round(best_cost,2); item["_offpeak"]=_plan_cost(item["_energy"],item["_power_kw"],best,item["_duration_slots"],start,slot_minutes,cfg)[1]
    else:
        charger_end=[start]*charger_count
        for p in sorted(required,key=lambda x:(x["arrival_at"],x["vehicle_id"])):
            slots=max(1,math.ceil(p["energy_needed_kwh"]/max(.001,p["power_kw"]*slot_hours)-1e-12))
            if not charger_count:
                unscheduled.append({"vehicle_id":p["vehicle_id"],"reason":"No depot chargers are configured."}); continue
            ci=min(range(charger_count),key=lambda i:(charger_end[i],i))
            arrival=max(start,p["arrival_at"],charger_end[ci]); si=_idx(arrival,start,slot_minutes)
            if si+slots>slot_count:
                unscheduled.append({"vehicle_id":p["vehicle_id"],"reason":"Charging would extend past the scheduling window."}); continue
            queue=max(0.0,(start+timedelta(minutes=si*slot_minutes)-p["arrival_at"]).total_seconds()/60)
            item=_session(p,ci+1,si,slots,queue,start,slot_minutes,cfg,(start+timedelta(minutes=(si+slots)*slot_minutes))<=p["ready_by_at"])
            charger_end[ci]=start+timedelta(minutes=(si+slots)*slot_minutes); sessions.append(item)
            if item["met_deadline"]:ready_without_charge+=1
    sessions.sort(key=lambda s:(s["start_at"],s["charger_index"]))
    loads=_profile(sessions,start,end,slot_minutes,site_limit)
    profile=[]
    for i,total in enumerate(loads):
        at=start+timedelta(minutes=i*slot_minutes)
        profile.append({"slot_start_at":at.isoformat(),"total_kw":round(total,3),"band":_band(at,cfg),"limit_kw":site_limit})
    total_energy=sum(x["_energy"] for x in sessions); total_cost=sum(x["cost_inr"] for x in sessions)
    offpeak_energy=sum(x["_offpeak"] for x in sessions)
    peak=max(loads,default=0.0); used_slots=sum(x["_duration_slots"] for x in sessions)
    total_queue=sum(x["queued_minutes"] for x in sessions)
    summary={"total_kwh":round(total_energy,3),"total_cost_inr":round(total_cost,2),
      "effective_inr_per_kwh":round(total_cost/total_energy,3) if total_energy else None,"peak_kw":round(peak,3),"peak_limit_kw":site_limit,
      "offpeak_share_percent":round(offpeak_energy/total_energy*100,2) if total_energy else 0.0,
      "charger_utilization_percent":round(used_slots/max(1,charger_count*slot_count)*100,2),
      "vehicles_ready_percent":round(ready_without_charge/max(1,eligible)*100,2),"total_queue_minutes":round(total_queue,2),
      "co2_g":round(total_energy*carbon_g_per_kwh(cfg),2)}
    public_sessions=[{k:v for k,v in x.items() if not k.startswith("_")} for x in sessions]
    return {"sessions":public_sessions,"load_profile":profile,"unscheduled":unscheduled,"summary":summary}


def create_schedule(plans,start,end,charger_count,charger_kw,site_limit,slot_minutes,mode,cfg):
    results={}
    if mode in ("uncoordinated","compare"):
        results["uncoordinated"]=_result(plans,start,end,charger_count,site_limit,charger_kw,slot_minutes,cfg,False)
    if mode in ("coordinated","compare"):
        results["coordinated"]=_result(plans,start,end,charger_count,site_limit,charger_kw,slot_minutes,cfg,True)
    comparison=None
    if mode=="compare":
        base=results["uncoordinated"]["summary"]; coordinated=results["coordinated"]["summary"]
        comparison={"delta_cost_inr":round(coordinated["total_cost_inr"]-base["total_cost_inr"],2),
          "delta_peak_kw":round(coordinated["peak_kw"]-base["peak_kw"],3),
          "delta_offpeak_share_percent":round(coordinated["offpeak_share_percent"]-base["offpeak_share_percent"],2),
          "peak_limit_exceeded_uncoordinated":base["peak_kw"]>site_limit,
          "explanations":["Coordinated sessions use a greedy tariff search with a one-slot local improvement pass; just-in-time placement is a heuristic."]}
    status="partial" if any(result["unscheduled"] or any(not s["met_deadline"] for s in result["sessions"]) for result in results.values()) else "success"
    warnings=[]
    if mode=="compare" and comparison and comparison["peak_limit_exceeded_uncoordinated"]:
        warnings.append("The uncoordinated baseline exceeds the depot site power limit.")
    if any(not s["met_deadline"] for result in results.values() for s in result["sessions"]):
        warnings.append("At least one vehicle could not finish charging before its next shift start.")
    return {"status":status,"results":results,"comparison":comparison,"warnings":warnings}
