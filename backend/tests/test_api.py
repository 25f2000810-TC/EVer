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
    from app.models import Station, VehicleCatalog
    with TestClient(app) as c:
        _,h1=register(c); _,h2=register(c)
        vehicle=c.post("/api/vehicles",headers=h1,json={"display_name":"Private","category":"four_wheeler","subtype":"van","battery_capacity_kwh":20,"current_soc_percent":50,"payload_capacity_kg":100}).json()
        assert c.get("/api/vehicles",headers=h2).json()["count"]==0
        assert c.get(f"/api/vehicles/{vehicle['id']}",headers=h2).status_code==403
        patched=c.patch("/api/stations/seed-001",headers=h1,json={"availability":"unavailable"})
        assert patched.status_code==200 and patched.json()["overridden"] is True
        # Demo reset is only available to the authenticated demo identity.
        demo=c.post("/api/auth/login",json={"email":"demo@evision.app","password":"demo1234"}).json()
        hd={"Authorization":"Bearer "+demo["access_token"]}
        other=c.post("/api/vehicles",headers=h2,json={"display_name":"Other user","category":"four_wheeler","subtype":"van","battery_capacity_kwh":20,"current_soc_percent":50,"payload_capacity_kg":100}).json()
        with SessionLocal() as db:
            db.add(Station(id="manual-keep",name="Non-seed",latitude=23.1,longitude=79.9,type="charger",availability="unknown",source="manual",sources=["manual"],data_confidence="low"))
            db.add(VehicleCatalog(id="custom-keep",manufacturer="Test",model="Custom",category="two_wheeler",battery_capacity_kwh=1,verified=False,source_url="https://example.invalid",retrieved_at=__import__("datetime").datetime.now(__import__("datetime").timezone.utc),conflicts=[]))
            db.commit()
        assert c.post("/api/admin/reset",headers=hd).status_code==200
        assert c.get(f"/api/vehicles/{other['id']}",headers=h2).status_code==200
        with SessionLocal() as db:
            assert db.get(Station,"manual-keep") is not None
            assert db.get(VehicleCatalog,"custom-keep") is not None

def test_geocode_offline_returns_empty(monkeypatch):
    from app import services
    monkeypatch.setattr(services.httpx,"get",lambda *args,**kwargs: (_ for _ in ()).throw(services.httpx.ConnectError("offline")))
    with TestClient(app) as c:
        assert c.get("/api/geocode?q=unlisted-place-xyz").json()=={"items":[]}

def test_compare_optimizer_changes_seeded_assignments():
    with TestClient(app) as c:
        headers={"Authorization":"Bearer "+c.post("/api/auth/login",json={"email":"demo@evision.app","password":"demo1234"}).json()["access_token"]}
        delivery_ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"][:3]]
        result=c.post("/api/optimize", headers=headers, json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":delivery_ids,
            "mode":"compare","objective":"balanced","allow_charging_stops":True,
        })
        assert result.status_code==200, result.text
        assert result.json()["comparison"]["changed_vehicle_ids"]
        assert not any("fallback" in warning.lower() for warning in result.json()["warnings"])

def test_routing_model_leaves_overweight_seed_unassigned():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@evision.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        ids=[d["id"] for d in c.get("/api/deliveries",headers=headers).json()["items"]]
        result=c.post("/api/optimize",headers=headers,json={
            "depot":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "delivery_ids":ids,"mode":"evision","objective":"balanced","max_solve_seconds":2,
        })
        assert result.status_code==200,result.text
        unassigned=result.json()["results"]["evision"]["unassigned"]
        assert any("PAYLOAD_TOO_HEAVY" in item["reason_codes"] for item in unassigned)

def test_route_recommend_returns_advisor_for_energy_stop():
    with TestClient(app) as c:
        login=c.post("/api/auth/login",json={"email":"demo@evision.app","password":"demo1234"}).json()
        headers={"Authorization":"Bearer "+login["access_token"]}
        vehicles=c.get("/api/vehicles",headers=headers).json()["items"]
        vehicle=vehicles[1]
        c.patch(f"/api/vehicles/{vehicle['id']}",headers=headers,json={"current_soc_percent":40})
        c.patch("/api/stations/seed-006",headers=headers,json={"availability":"available"})
        result=c.post("/api/route/recommend",headers=headers,json={
            "origin":{"latitude":23.1815,"longitude":79.9864,"label":"Depot"},
            "destination":{"latitude":23.30,"longitude":79.90,"label":"Long Demo Route"},
            "payload_kg":25,"priority":"normal","vehicle_ids":[vehicle["id"]],"mode":"evision","allow_charging_stops":True,
        })
        assert result.status_code==200,result.text
        assert result.json()["energy_advisor"] is not None
        assert result.json()["energy_advisor"]["chosen"] in ("charge","swap")
        assert len(result.json()["charging_stops"])==1
        c.post("/api/admin/reset",headers=headers)
