"""OR-Tools RoutingModel used by fleet compare."""
from datetime import datetime, timezone
from ortools.constraint_solver import pywrapcp, routing_enums_pb2

from ..core.calc import haversine_km, energy_kwh, relative_wear_score, wear_cost_inr, speed_kmph
from ..core.mapping import priority_weight


def solve(deliveries, vehicles, depot, cfg, reserve_fraction, mode, max_solve_seconds=8, shift_start_at=None, allow_charging_stops=False, objective="balanced", distance_matrix_km=None):
    """Return {vehicle_id: [delivery_id in visit order]}, dropped delivery IDs, or raise."""
    nodes=[(depot[0],depot[1])]+[(d.dest_lat,d.dest_lon) for d in deliveries]
    count=len(nodes); vcount=len(vehicles)
    if not deliveries or not vehicles:
        return {v.id:[] for v in vehicles},[d.id for d in deliveries]
    raw=distance_matrix_km or [[haversine_km(*a,*b)*float(cfg.get("circuity_factor",1.3)) for b in nodes] for a in nodes]
    manager=pywrapcp.RoutingIndexManager(count,vcount,0)
    routing=pywrapcp.RoutingModel(manager)
    capacities=[max(0,int(v.payload_capacity_kg)) if v.availability=="available" else 0 for v in vehicles]
    demands=[0]+[max(0,int(d.payload_kg)) for d in deliveries]
    def demand_cb(index): return demands[manager.IndexToNode(index)]
    demand_idx=routing.RegisterUnaryTransitCallback(demand_cb)
    routing.AddDimensionWithVehicleCapacity(demand_idx,0,capacities,True,"Capacity")

    start=shift_start_at or datetime.now(timezone.utc)
    if start.tzinfo is None: start=start.replace(tzinfo=timezone.utc)
    deadlines=[None]+[d.deadline_at for d in deliveries]
    services=[0]+[int(d.service_minutes or 0) for d in deliveries]
    time_indices=[]
    for vi,v in enumerate(vehicles):
        speed=speed_kmph({"category":v.category,"subtype":v.subtype},cfg)
        def time_cb(from_idx,to_idx,speed=speed):
            i,j=manager.IndexToNode(from_idx),manager.IndexToNode(to_idx)
            return int(round(raw[i][j]/speed*60+services[i]))
        idx=routing.RegisterTransitCallback(time_cb); time_indices.append(idx)
    routing.AddDimensionWithVehicleTransitAndCapacity(time_indices,0,[24*60]*vcount,True,"Time")
    time_dim=routing.GetDimensionOrDie("Time")
    for i,deadline in enumerate(deadlines[1:],1):
        if deadline is None: continue
        dt=deadline if deadline.tzinfo else deadline.replace(tzinfo=timezone.utc)
        latest=max(0,int((dt-start).total_seconds()/60))
        index=manager.NodeToIndex(i)
        time_dim.CumulVar(index).SetRange(0,min(24*60,latest))

    estimated_energy=[]
    for v in vehicles:
        vd={"battery_capacity_kwh":v.battery_capacity_kwh,"soh_percent":v.soh*100 if v.soh is not None else 100,
            "consumption_kwh_per_km":v.consumption_kwh_per_km,"range_km":v.range_km,"category":v.category,"subtype":v.subtype,
            "payload_capacity_kg":v.payload_capacity_kg}
        estimate=sum(energy_kwh(raw[0][i]+raw[i][0],vd,deliveries[i-1].payload_kg,cfg) for i in range(1,count))
        estimated_energy.append(estimate)
    energy_callbacks=[]
    wear_delta=[]
    for vi,v in enumerate(vehicles):
        usable=v.battery_capacity_kwh*(v.soh if v.soh is not None else 1.0)
        delta=max(.1,min(.9,estimated_energy[vi]/max(usable,.001)))
        wear_delta.append(delta)
        vd={"battery_capacity_kwh":v.battery_capacity_kwh,"soh_percent":v.soh*100 if v.soh is not None else 100,
            "consumption_kwh_per_km":v.consumption_kwh_per_km,"range_km":v.range_km,"category":v.category,"subtype":v.subtype,
            "payload_capacity_kg":v.payload_capacity_kg}
        def energy_cb(from_idx,to_idx,vd=vd):
            i,j=manager.IndexToNode(from_idx),manager.IndexToNode(to_idx)
            payload=deliveries[j-1].payload_kg if j>0 else 0
            return int(round(energy_kwh(raw[i][j],vd,payload,cfg)*1000))
        eidx=routing.RegisterTransitCallback(energy_cb); energy_callbacks.append(eidx)
    energy_caps=[max(0,int(vv.battery_capacity_kwh*(vv.soh if vv.soh is not None else 1.0)*
                 ((vv.soc-reserve_fraction)+(max(0,float(cfg.get("charge_target_soc",.8))-reserve_fraction) if allow_charging_stops else 0))*1000)) if vv.availability=="available" else 0 for vv in vehicles]
    routing.AddDimensionWithVehicleTransitAndCapacity(energy_callbacks,0,energy_caps,True,"Energy")
    energy_dim=routing.GetDimensionOrDie("Energy")
    # Time callbacks are already registered; cost callbacks use paise and a per-vehicle wear delta.
    dist_rate=float(cfg.get("c_dist_inr_per_km",1)); time_rate=float(cfg.get("c_time_inr_per_min",2))
    tariff=float(cfg.get("tariff_inr_per_kwh",{}).get("standard",8))
    wear_cfg=cfg.get("wear",{}); pack=float(cfg.get("pack_cost_inr_per_kwh",12000))/float(cfg.get("rated_equivalent_cycles",1500))
    for vi,v in enumerate(vehicles):
        speed=speed_kmph({"category":v.category,"subtype":v.subtype},cfg)
        usable=max(.001,v.battery_capacity_kwh*(v.soh if v.soh is not None else 1.0))
        soh=v.soh if v.soh is not None else 1.0; delta=wear_delta[vi]
        def cost_cb(from_idx,to_idx,speed=speed,v=v,usable=usable,soh=soh,delta=delta):
            i,j=manager.IndexToNode(from_idx),manager.IndexToNode(to_idx)
            payload=deliveries[j-1].payload_kg if j>0 else 0
            en=energy_kwh(raw[i][j],{"battery_capacity_kwh":v.battery_capacity_kwh,"soh_percent":soh*100,
                "consumption_kwh_per_km":v.consumption_kwh_per_km,"range_km":v.range_km,"category":v.category,
                "subtype":v.subtype,"payload_capacity_kg":v.payload_capacity_kg},payload,cfg)
            dist_w=3 if objective=="distance" else 1
            time_w=3 if objective=="time" else 1
            energy_w=3 if objective=="energy" else 1
            standard=raw[i][j]*dist_rate*dist_w+(raw[i][j]/speed*60+services[i])*time_rate*time_w+en*tariff*energy_w
            wear=en*(1+float(wear_cfg.get("a",2))*(1-soh)+float(wear_cfg.get("b",3))*delta*delta)*pack
            wear_w=5 if objective=="battery_wear" else 1
            return max(0,int(round(100*(standard+(wear*wear_w if mode=="evision" else 0)))))
        cidx=routing.RegisterTransitCallback(cost_cb); routing.SetArcCostEvaluatorOfVehicle(cidx,vi)
        routing.SetFixedCostOfVehicle(int(float(cfg.get("fixed_vehicle_cost_inr",25))*100),vi)

    largest=int(max(max(row) for row in raw)*(dist_rate+time_rate+tariff+100)*100*(count+1))
    penalty=max(10*largest,1_000_000)
    for i,d in enumerate(deliveries,1):
        index=manager.NodeToIndex(i)
        routing.AddDisjunction([index],penalty*priority_weight(d.priority))

    params=pywrapcp.DefaultRoutingSearchParameters()
    params.first_solution_strategy=routing_enums_pb2.FirstSolutionStrategy.PARALLEL_CHEAPEST_INSERTION
    params.local_search_metaheuristic=routing_enums_pb2.LocalSearchMetaheuristic.GUIDED_LOCAL_SEARCH
    params.time_limit.seconds=max(1,int(max_solve_seconds/2))
    solution=routing.SolveWithParameters(params)
    if solution is None:
        raise RuntimeError("OR-Tools RoutingModel returned no solution")
    assignments={v.id:[] for v in vehicles}; dropped=[]
    for vi,v in enumerate(vehicles):
        index=routing.Start(vi)
        while not routing.IsEnd(index):
            nxt=solution.Value(routing.NextVar(index)); node=manager.IndexToNode(nxt)
            if node>0: assignments[v.id].append(deliveries[node-1].id)
            index=nxt
    assigned={d for ids in assignments.values() for d in ids}
    dropped=[d.id for d in deliveries if d.id not in assigned]
    return assignments,dropped
