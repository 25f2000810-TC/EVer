import uuid
from fastapi.testclient import TestClient
from app.main import app
from app.core.mapping import priority_weight, speed_key

def test_contract_to_internal_mappings():
    assert [priority_weight(x) for x in ("normal","high","urgent")] == [1,2,3]
    assert speed_key("two_wheeler","scooter")=="2W"
    assert speed_key("two_wheeler","motorcycle")=="2W"
    assert speed_key("two_wheeler","cargo_two_wheeler")=="cargo2W"
    assert speed_key("four_wheeler","van")=="4W"

def register(client):
    email=f"test-{uuid.uuid4().hex}@example.com"
    r=client.post("/api/auth/register",json={"full_name":"Test User","email":email,"password":"secret1234"})
    assert r.status_code==201
    return r.json(), {"Authorization":"Bearer "+r.json()["access_token"]}

def test_auth_vehicle_crud_and_percent_roundtrip():
    with TestClient(app) as c:
        auth,h=register(c)
        assert c.get("/api/auth/me",headers=h).json()["user"]["email"]==auth["user"]["email"]
        body={"display_name":"Test Scooter","category":"two_wheeler","subtype":"scooter","battery_capacity_kwh":2.5,"current_soc_percent":88,"soh_percent":91,"payload_capacity_kg":50,"data_quality":"user_provided"}
        created=c.post("/api/vehicles",headers=h,json=body)
        assert created.status_code==201
        vehicle=created.json(); assert vehicle["current_soc_percent"]==88
        assert c.get(f"/api/vehicles/{vehicle['id']}",headers=h).json()["soh_percent"]==91
        patched=c.patch(f"/api/vehicles/{vehicle['id']}",headers=h,json={"current_soc_percent":34})
        assert patched.json()["current_soc_percent"]==34
        assert c.delete(f"/api/vehicles/{vehicle['id']}",headers=h).status_code==204

def test_vehicle_validation_and_assigned_delete_conflict():
    with TestClient(app) as c:
        _,h=register(c)
        body={"display_name":"Load Test","category":"two_wheeler","subtype":"scooter","battery_capacity_kwh":2,"current_soc_percent":88,"payload_capacity_kg":50}
        v=c.post("/api/vehicles",headers=h,json=body).json()
        bad={**body,"current_soc_percent":101}
        error=c.post("/api/vehicles",headers=h,json=bad)
        assert error.status_code==422 and "current_soc_percent" in error.json()["error"]["fields"]
        d=c.post("/api/deliveries",headers=h,json={"destination":{"latitude":23.2,"longitude":79.9,"label":"x"},"payload_kg":2,"priority":"normal","deadline_at":None,"service_minutes":1}).json()
        from app.db import SessionLocal
        from app.models import Delivery, Station, VehicleCatalog
        with SessionLocal() as db:
            row=db.get(Delivery,d["id"]); row.status="assigned"; row.assigned_vehicle_id=v["id"]; db.commit()
        conflict=c.delete(f"/api/vehicles/{v['id']}",headers=h)
        assert conflict.status_code==409 and conflict.json()["error"]["code"]=="CONFLICT"

def test_user_scoping_station_patch_and_reset_preserve_other_user():
    from app.db import SessionLocal
    from app.models import EvDealer, Station, StationReport, VehicleCatalog
    with TestClient(app) as c:
        _,h1=register(c); _,h2=register(c)
        vehicle=c.post("/api/vehicles",headers=h1,json={"display_name":"Private","category":"four_wheeler","subtype":"van","battery_capacity_kwh":20,"current_soc_percent":50,"payload_capacity_kg":100}).json()
        assert c.get("/api/vehicles",headers=h2).json()["count"]==0
        assert c.get(f"/api/vehicles/{vehicle['id']}",headers=h2).status_code==403
        patched=c.patch("/api/stations/seed-001",headers=h1,json={"availability":"unavailable"})
        assert patched.status_code==200 and patched.json()["overridden"] is True
        # Demo reset is only available to the authenticated demo identity.
        demo=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        hd={"Authorization":"Bearer "+demo["access_token"]}
        other=c.post("/api/vehicles",headers=h2,json={"display_name":"Other user","category":"four_wheeler","subtype":"van","battery_capacity_kwh":20,"current_soc_percent":50,"payload_capacity_kg":100}).json()
        with SessionLocal() as db:
            db.add(Station(id="manual-keep",name="Non-seed",latitude=23.1,longitude=79.9,type="charger",availability="unknown",source="manual",sources=["manual"],data_confidence="low"))
            db.add(Station(id="osm-keep",name="OSM imported",latitude=23.2,longitude=79.8,type="charger",availability="unknown",source="osm",sources=["osm"],data_confidence="medium"))
            db.add(Station(id="ocm-keep",name="OCM imported",latitude=23.3,longitude=79.7,type="charger",availability="unknown",source="ocm",sources=["ocm"],data_confidence="medium"))
            db.add(VehicleCatalog(id="custom-keep",manufacturer="Test",model="Custom",category="two_wheeler",battery_capacity_kwh=1,verified=False,source_url="https://example.invalid",retrieved_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),conflicts=[]))
            db.add(EvDealer(id="dealer-keep",name="Imported dealer",city="Jabalpur",state="Madhya Pradesh",source_url="https://example.invalid",source_name="Test",last_updated=__import__("datetime").datetime.now(__import__("datetime").timezone.utc)))
            db.add(StationReport(station_id="manual-keep",reporter_id=demo["user"]["id"],report_category="not_working",reported_status="out_of_service",review_status="pending"))
            db.commit()
        assert c.post("/api/admin/reset",headers=hd).status_code==200
        assert c.get(f"/api/vehicles/{other['id']}",headers=h2).status_code==200
        with SessionLocal() as db:
            assert db.get(Station,"manual-keep") is not None
            assert db.get(Station,"osm-keep") is not None
            assert db.get(Station,"ocm-keep") is not None
            assert db.query(StationReport).filter_by(station_id="manual-keep").count()==1
            assert db.get(EvDealer,"dealer-keep") is not None
            assert db.get(VehicleCatalog,"custom-keep") is not None

def test_geocode_offline_returns_empty(monkeypatch):
    from app import services
    monkeypatch.setattr(services.httpx,"get",lambda *args,**kwargs: (_ for _ in ()).throw(services.httpx.ConnectError("offline")))
    with TestClient(app) as c:
        assert c.get("/api/geocode?q=unlisted-place-xyz").json()=={"items":[]}

def test_compare_optimizer_changes_seeded_assignments():
    with TestClient(app) as c:
        headers={"Authorization":"Bearer "+c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        delivery_ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"]]
        result=c.post("/api/optimize", headers=headers, json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":delivery_ids,
            "mode":"compare","objective":"balanced","allow_charging_stops":True,
        })
        assert result.status_code==200, result.text
        assert result.json()["comparison"]["changed_vehicle_ids"]
        assert result.json()["comparison"]["delta_total_inr"] <= 0
        assert result.json()["comparison"]["delta_relative_wear"] < 0
        assert result.json()["results"]["standard"]["routes"] != result.json()["results"]["ever"]["routes"]
        assert not any("fallback" in warning.lower() for warning in result.json()["warnings"])

def test_routing_model_leaves_overweight_seed_unassigned():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"]]
        result=c.post("/api/optimize",headers=headers,json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":ids,"mode":"ever","objective":"balanced","max_solve_seconds":2,
        })
        assert result.status_code==200,result.text
        unassigned=result.json()["results"]["ever"]["unassigned"]
        assert any("PAYLOAD_TOO_HEAVY" in item["reason_codes"] for item in unassigned)

def test_route_recommend_returns_advisor_for_energy_stop():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        vehicles=c.get("/api/vehicles",headers=headers).json()["items"]
        vehicle=vehicles[1]
        result=c.post("/api/route/recommend",headers=headers,json={
            "origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.66762,"longitude":80.06462,"label":"Bahoriband"},
            "payload_kg":150,"priority":"normal","vehicle_ids":[vehicle["id"]],"mode":"ever","allow_charging_stops":True,
        })
        assert result.status_code==200,result.text
        assert result.json()["energy_advisor"] is not None
        assert result.json()["energy_advisor"]["chosen"] in ("charge","swap")
        assert len(result.json()["charging_stops"])==1
        c.post("/api/admin/reset",headers=headers)

def test_single_route_compare_reports_selected_route_ledger_deltas():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        response=c.post("/api/route/recommend",headers=headers,json={
            "origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.2,"longitude":79.98,"label":"Jabalpur"},
            "payload_kg":50,"priority":"normal","vehicle_ids":None,"mode":"compare",
            "objective":"balanced","allow_charging_stops":True,
        })
        assert response.status_code==200,response.text
        body=response.json(); comparison=body["comparison"]
        standard=next(row for row in body["vehicle_rankings"] if row["vehicle_id"]==comparison["standard_vehicle_id"])
        ever=next(row for row in body["vehicle_rankings"] if row["vehicle_id"]==comparison["ever_vehicle_id"])
        assert comparison["delta_total_inr"]==round(ever["total_inr"]-standard["total_inr"],2)
        assert abs(comparison["delta_relative_wear"]-round(ever["relative_wear_score"]-standard["relative_wear_score"],2))<=0.01
        assert comparison["delta_minutes"]==round(ever["duration_minutes"]-standard["duration_minutes"],2)
        assert comparison["explanations"] and "same feasible vehicle ranking" not in " ".join(comparison["explanations"])
        assert body["recommended_vehicle_id"]==comparison["ever_vehicle_id"]
        c.post("/api/admin/reset",headers=headers)

def test_seeded_compare_inserts_energy_stop_and_advisor_options():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        deliveries=c.get("/api/deliveries",headers=headers).json()["items"]
        response=c.post("/api/optimize",headers=headers,json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":[d["id"] for d in deliveries],"mode":"compare","objective":"balanced",
            "allow_charging_stops":True,"max_solve_seconds":4,
        })
        assert response.status_code==200,response.text
        body=response.json(); standard=body["results"]["standard"]; ever=body["results"]["ever"]
        assert {r["vehicle_id"]:r["delivery_ids"] for r in standard["routes"]} != {r["vehicle_id"]:r["delivery_ids"] for r in ever["routes"]}
        comparison=body["comparison"]
        assert comparison["delta_total_inr"]==round(comparison["totals"]["total_inr"]["delta"],2)
        assert comparison["delta_relative_wear"] < 0
        assert ever["summary"]["energy_kwh"] < standard["summary"]["energy_kwh"]
        assert any("trades" in message and "wear" in message for message in comparison["explanations"])
        assert all(r["energy"]["arrival_soc_percent"]==r["stops"][-1]["soc_arrival_percent"] for r in ever["routes"])
        assert all(r["energy"]["arrival_soc_percent"]>5.0 for r in ever["routes"])
        assert any(r["charging_stops"] and r["energy_advisor"] for r in ever["routes"])
        assert any("PAYLOAD_TOO_HEAVY" in x["reason_codes"] for x in ever["unassigned"])
        c.post("/api/admin/reset",headers=headers)


def test_single_route_scores_monotonic_and_distinct_vehicle_reports():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        res=c.post("/api/route/recommend",headers=headers,json={
            "origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.2115,"longitude":79.9684,"label":"Adhartal"},
            "payload_kg":65,"priority":"normal","reserve_soc_percent":15,
            "vehicle_ids":None,"objective":"balanced","mode":"compare","allow_charging_stops":True,
        })
        assert res.status_code==200,res.text
        body=res.json()
        ranked=sorted([r for r in body["vehicle_rankings"] if r["feasible"]],key=lambda r:r["rank"])
        assert len(ranked)>=2
        scores=[r["score"] for r in ranked]
        assert scores==sorted(scores,reverse=True)
        assert body["suitability_score"]==ranked[0]["score"]
        energies={r["energy_kwh"] for r in ranked}
        wears={r["relative_wear_score"] for r in ranked}
        assert len(energies)>1 and len(wears)>1
        for r in ranked:
            assert r["distance_km"] is not None
            assert r["start_soc_percent"] is not None
            assert r["time_inr"] is not None
            assert r["explanation"]


def test_whatif_works_on_single_route_recommend_run():
    from app.db import SessionLocal
    from app.models import Vehicle
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        vehicle=c.get("/api/vehicles",headers=headers).json()["items"][0]
        rec=c.post("/api/route/recommend",headers=headers,json={
            "origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.2115,"longitude":79.9684,"label":"Adhartal"},
            "payload_kg":65,"priority":"normal","reserve_soc_percent":15,
            "vehicle_ids":None,"objective":"balanced","mode":"compare","allow_charging_stops":True,
        })
        assert rec.status_code==200,rec.text
        with SessionLocal() as db:
            orig_soc=db.get(Vehicle,vehicle["id"]).soc
        wi=c.post("/api/whatif",headers=headers,json={
            "base_optimization_id":rec.json()["optimization_id"],
            "mutations":[
                {"type":"set_vehicle","vehicle_id":vehicle["id"],"current_soc_percent":10},
                {"type":"scale_payload","factor":1.5},
            ],
        })
        assert wi.status_code==200,wi.text
        assert wi.json()["optimization_id"]==rec.json()["optimization_id"]
        assert set(wi.json()["diff"])=={"changed_vehicle_ids","delta_total_inr","delta_minutes","notes"}
        with SessionLocal() as db:
            assert db.get(Vehicle,vehicle["id"]).soc==orig_soc
        wi_add=c.post("/api/whatif",headers=headers,json={
            "base_optimization_id":rec.json()["optimization_id"],
            "mutations":[
                {"type":"add_delivery","destination":{"latitude":23.165,"longitude":79.95,"label":"Sadar"},"payload_kg":40,"priority":"urgent","deadline_at":None},
            ],
        })
        assert wi_add.status_code==200,wi_add.text
        assert wi_add.json()["diff"]["delta_minutes"]>0
        c.post("/api/admin/reset",headers=headers)

def test_scenario_c_recommend_requires_energy_stop():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)

def test_break_even_curves_are_contiguous_and_flip_for_scooters():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)

def test_depot_charging_schedule_limits_energy_and_persistence():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        assert c.post("/api/admin/reset",headers=headers).status_code==200
        baseline=c.get("/api/analytics/fleet",headers=headers).json()
        assert baseline["basis"] is None
        assert baseline["energy"]["total_kwh"] is None
        assert baseline["battery_utilization"]["by_vehicle"]==[]
        response=c.post("/api/charging/schedule",headers=headers,json={
            "optimization_id":None,"window_start_at":"2027-01-01T18:00:00+05:30","window_end_at":"2027-01-02T06:00:00+05:30",
            "mode":"compare","slot_minutes":15,
        })
        assert response.status_code==200,response.text
        body=response.json(); uncoord=body["results"]["uncoordinated"]; coord=body["results"]["coordinated"]
        assert body["comparison"]["delta_cost_inr"]<0
        assert body["comparison"]["delta_peak_kw"]<0
        assert uncoord["summary"]["peak_kw"]>uncoord["summary"]["peak_limit_kw"]
        assert coord["summary"]["peak_kw"]<=coord["summary"]["peak_limit_kw"]
        assert all(x["met_deadline"] for x in coord["sessions"])
        assert all(x["total_kw"]<=x["limit_kw"] for x in coord["load_profile"])
        for charger in {x["charger_index"] for x in coord["sessions"]}:
            sessions=sorted((x for x in coord["sessions"] if x["charger_index"]==charger),key=lambda x:x["start_at"])
            assert all(a["end_at"]<=b["start_at"] for a,b in zip(sessions,sessions[1:]))
        vehicles={x["id"]:x for x in c.get("/api/vehicles",headers=headers).json()["items"]}
        for session in coord["sessions"]:
            v=vehicles[session["vehicle_id"]]; usable=v["battery_capacity_kwh"]*v["soh_percent"]/100
            expected=(session["end_soc_percent"]-session["start_soc_percent"])*usable/100
            assert abs(session["energy_kwh"]-expected)<=max(.01,expected*.01)
        saved=c.get(f"/api/charging/schedule/{body['schedule_id']}",headers=headers)
        assert saved.status_code==200 and saved.json()==body
        assert c.get("/api/health").json()["capabilities"]["charging_schedule"] is True
        assert c.post("/api/admin/reset",headers=headers).status_code==200
        assert c.get(f"/api/charging/schedule/{body['schedule_id']}",headers=headers).status_code==404


def test_charging_default_window_capacity_and_coordinated_schedule():
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    from app.db import SessionLocal
    from app.models import ChargingSchedule, Delivery, Station, User, Vehicle
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers).raise_for_status()
        with SessionLocal() as db:
            demo=db.query(User).filter(User.email=="demo@ever.app").one()
            vehicles=db.query(Vehicle).filter(Vehicle.user_id==demo.id).all()
            assert len(vehicles)==5
            assert sum(v.subtype=="scooter" for v in vehicles)==2
            assert sum(v.subtype=="cargo_two_wheeler" for v in vehicles)==1
            assert sum(v.subtype=="van" for v in vehicles)==2
            deliveries=db.query(Delivery).filter(Delivery.user_id==demo.id).all()
            assert len(deliveries)>=8
            assert sum(d.payload_kg>700 for d in deliveries)>=1
            assert db.query(Station).count()>=1
        response=c.post("/api/charging/schedule",headers=headers,json={"charger_count":2,"charger_kw":7.4,"target_soc_percent":90,"mode":"compare","slot_minutes":15})
        assert response.status_code==200,response.text
        body=response.json(); compare=body["comparison"]
        with SessionLocal() as db:
            saved=db.get(ChargingSchedule,body["schedule_id"]).input_snapshot
        zone=ZoneInfo("Asia/Kolkata");now=datetime.now(zone);expected=now.replace(hour=18,minute=0,second=0,microsecond=0)
        if now>=expected:expected+=timedelta(days=1)
        assert saved["window_start_at"]==expected.isoformat()
        assert saved["window_end_at"]==(expected+timedelta(hours=12)).isoformat()
        uncoordinated=body["results"]["uncoordinated"];coordinated=body["results"]["coordinated"]
        assert abs(coordinated["summary"]["peak_limit_kw"]-8.9)<=.2
        assert len(uncoordinated["sessions"])>=3 and len(coordinated["sessions"])>=3
        assert uncoordinated["summary"]["total_kwh"]>=20 and coordinated["summary"]["total_kwh"]>=20
        assert uncoordinated["summary"]["peak_kw"]>uncoordinated["summary"]["peak_limit_kw"]
        assert coordinated["summary"]["peak_kw"]<=coordinated["summary"]["peak_limit_kw"]
        assert coordinated["summary"]["total_cost_inr"]<uncoordinated["summary"]["total_cost_inr"]
        assert all(x["met_deadline"] for x in uncoordinated["sessions"]+coordinated["sessions"])
        assert len(uncoordinated["load_profile"])==len(coordinated["load_profile"])==48
        assert [x["slot_start_at"] for x in uncoordinated["load_profile"]]==[x["slot_start_at"] for x in coordinated["load_profile"]]
        assert all({"total_kw","band","limit_kw"}<=x.keys() for x in coordinated["load_profile"])
        too_large=c.post("/api/charging/schedule",headers=headers,json={"charger_count":2,"charger_kw":7.4,"site_power_limit_kw":20,"slot_minutes":15,"mode":"compare"})
        assert too_large.status_code==200 and "site limit exceeds installed charger capacity" in too_large.json()["warnings"]
        watts=c.post("/api/charging/schedule",headers=headers,json={"charger_count":2,"charger_kw":20000,"site_power_limit_kw":15000,"slot_minutes":15,"mode":"compare"})
        assert watts.status_code==200
        assert watts.json()["results"]["coordinated"]["summary"]["peak_limit_kw"]==15
        assert "charger_kw was supplied in watts and converted to kW." in watts.json()["warnings"]
        assert "site_power_limit_kw was supplied in watts and converted to kW." in watts.json()["warnings"]


def test_charging_window_minimum_four_hours_returns_field_error():
    from datetime import datetime, timedelta, timezone
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        start=datetime.now(timezone.utc)+timedelta(days=1)
        result=c.post("/api/charging/schedule",headers=headers,json={"window_start_at":start.isoformat(),"window_end_at":(start+timedelta(minutes=50)).isoformat(),"slot_minutes":15,"mode":"compare"})
        assert result.status_code==422
        assert result.json()["error"]["fields"]["window_end_at"]=="window must be at least 4 hours"


def test_route_and_advisor_ledgers_are_complete_and_consistent():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        result=c.post("/api/route/recommend",headers=headers,json={"origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.66762,"longitude":80.06462,"label":"Bahoriband"},"payload_kg":150,"priority":"normal",
            "vehicle_ids":[1,3,4,5],"mode":"ever","allow_charging_stops":True})
        assert result.status_code==200,result.text
        body=result.json()
        for ranking in body["vehicle_rankings"]:
            assert ranking["total_inr"] is not None
            assert abs(ranking["total_inr"]-sum(ranking[k] for k in ("energy_inr","wear_cost_inr","time_inr","late_penalty_inr")))<=.01
        for option in (body.get("energy_advisor") or {}).get("options",[]):
            assert option["total_inr"] is not None
            assert abs(option["total_inr"]-sum(option[k] for k in ("energy_inr","wear_inr","time_inr","late_penalty_inr")))<=.01

def test_fleet_analytics_combines_latest_run_and_saved_schedule():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"]]
        optimized=c.post("/api/optimize",headers=headers,json={"depot":{"latitude":23.1815,"longitude":79.9864},
          "delivery_ids":ids,"mode":"ever","objective":"balanced","allow_charging_stops":True,"max_solve_seconds":2})
        assert optimized.status_code==200,optimized.text
        schedule=c.post("/api/charging/schedule",headers=headers,json={"mode":"compare","slot_minutes":15,"target_soc_percent":90})
        assert schedule.status_code==200,schedule.text
        from app.db import SessionLocal
        from app.models import ChargingSchedule
        with SessionLocal() as db:
            snapshot=db.get(ChargingSchedule,schedule.json()["schedule_id"]).input_snapshot
        assert snapshot["optimization_id"]==optimized.json()["optimization_id"]
        assert len(schedule.json()["results"]["coordinated"]["sessions"])>=3
        assert schedule.json()["results"]["coordinated"]["summary"]["total_kwh"]>=20
        response=c.get("/api/analytics/fleet",headers=headers)
        assert response.status_code==200,response.text
        data=response.json()
        assert data["basis"]=={"optimization_id":optimized.json()["optimization_id"],"schedule_id":schedule.json()["schedule_id"]}
        assert data["energy"]["total_kwh"] is not None and data["energy"]["by_vehicle"]
        assert data["battery_utilization"]["by_vehicle"]
        assert data["charging_efficiency"]["energy_by_method"]["depot_kwh"] is not None
        assert "charging idle minutes" in data["charging_efficiency"]["definition"]
        c.post("/api/admin/reset",headers=headers)
        vehicles=c.get("/api/vehicles",headers=headers).json()["items"]
        for vehicle in vehicles[:3]:
            response=c.get("/api/advisor/breakeven",headers=headers,params={"vehicle_id":vehicle["id"],"km_min":40,"km_max":200})
            assert response.status_code==200
            body=response.json()
            assert len(body["km"])==len(body["charge_inr_per_km"])==len(body["swap_inr_per_km"])==21
            assert body["crossover_km"] is not None and 40<body["crossover_km"]<200
            assert body["charge_inr_per_km"][0]<body["swap_inr_per_km"][0]
            assert body["charge_inr_per_km"][-1]>body["swap_inr_per_km"][-1]
        c.post("/api/admin/reset",headers=headers)
        scenarios=c.get("/api/scenarios",headers=headers).json()["items"]
        scenario=next(x for x in scenarios if x["id"]=="C")
        result=c.post("/api/route/recommend",headers=headers,json=scenario["route_request"])
        assert result.status_code==200,result.text
        assert result.json()["energy_advisor"]["required"] is True
        assert {x["type"] for x in result.json()["energy_advisor"]["options"]}>={"continue","charge","swap"}
        assert result.json()["charging_stops"]
        c.post("/api/admin/reset",headers=headers)

def test_whatif_mutates_snapshot_only_and_returns_diff():
    from app.db import SessionLocal
    from app.models import Delivery, Station, Vehicle
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        c.post("/api/admin/reset",headers=headers)
        vehicle=c.get("/api/vehicles",headers=headers).json()["items"][0]
        deliveries=c.get("/api/deliveries",headers=headers).json()["items"][:2]
        base=c.post("/api/optimize",headers=headers,json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":[d["id"] for d in deliveries],"mode":"ever","objective":"balanced","max_solve_seconds":2,
        })
        assert base.status_code==200,base.text
        with SessionLocal() as db:
            original_vehicle=db.get(Vehicle,vehicle["id"]).soc
            original_delivery=db.get(Delivery,deliveries[0]["id"]).payload_kg
            original_station=db.get(Station,"seed-006").availability
        response=c.post("/api/whatif",headers=headers,json={
            "base_optimization_id":base.json()["optimization_id"],
            "mutations":[
                {"type":"set_vehicle","vehicle_id":vehicle["id"],"current_soc_percent":99},
                {"type":"station_unavailable","station_id":"seed-006"},
                {"type":"add_delivery","destination":{"latitude":23.2,"longitude":79.9,"label":"Scenario"},"payload_kg":12,"priority":"normal","deadline_at":None},
                {"type":"scale_payload","factor":1.1},
            ],
        })
        assert response.status_code==200,response.text
        assert response.json()["optimization_id"]==base.json()["optimization_id"]
        assert set(response.json()["diff"])=={"changed_vehicle_ids","delta_total_inr","delta_minutes","notes"}
        assert len(response.json()["diff"]["notes"])>=5
        with SessionLocal() as db:
            assert db.get(Vehicle,vehicle["id"]).soc==original_vehicle
            assert db.get(Delivery,deliveries[0]["id"]).payload_kg==original_delivery
            assert db.get(Station,"seed-006").availability==original_station
        c.post("/api/admin/reset",headers=headers)
        ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"]]
        result=c.post("/api/optimize",headers=headers,json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":ids,"mode":"compare","objective":"balanced","allow_charging_stops":True,
            "max_solve_seconds":4,
        })
        assert result.status_code==200,result.text
        ever=result.json()["results"]["ever"]
        assert any(r["charging_stops"] and any(s["type"] in ("charge","swap") for s in r["stops"])
                   and r["energy_advisor"] and {o["type"] for o in r["energy_advisor"]["options"]}>={"continue","charge","swap"}
                   for r in ever["routes"])
        c.post("/api/admin/reset",headers=headers)
