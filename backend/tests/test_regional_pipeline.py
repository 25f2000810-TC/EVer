from datetime import datetime, timezone
import pytest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import Base
from app.ingest_regional import import_records
from app.models import EvManufacturer, Station, VehicleCatalog
from app.regional import (dedupe_stations, in_city_scope, normalise_connector,
                          normalise_power, validate_record)
from app.core.mapping import speed_key

BOUNDS = {"cities": {"Madhya Pradesh": {"Jabalpur": [20, 75, 25, 82]}, "Maharashtra": {"Nagpur": [18, 78, 23, 82]}}}
NOW = "2026-01-02T03:04:05+00:00"

def _db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)(), engine

def _station(ident, source):
    return {"id": ident, "name": "Fixture charger", "latitude": 23, "longitude": 80,
            "state": "Madhya Pradesh", "city": "Jabalpur", "source_url": f"https://example.invalid/{ident}",
            "source_name": source, "sources": [source], "verification_status": "unverified",
            "last_updated": NOW, "retrieved_at": NOW, "connector_types": [], "power_kw": None,
            "availability": "available", "availability_as_of": None}

def test_scope_guard_rejects_out_of_scope_and_unconfigured_bounds():
    for state in ("Gujarat", "Rajasthan"):
        ok, reason = in_city_scope({"state": state, "city": "Test", "latitude": 0, "longitude": 0}, BOUNDS)
        assert not ok and "outside" in reason
    ok, reason = in_city_scope({"state": "Madhya Pradesh", "city": "Jabalpur", "latitude": 30, "longitude": 80}, BOUNDS)
    assert not ok and "outside" in reason

def test_schema_validation_and_fixture_exclusion():
    row = _station("fixture", "test_fixture")
    assert validate_record("charging_stations", row) == (False, "test_fixture excluded from imports")
    row["verification_status"] = "not-real"
    assert validate_record("charging_stations", row)[0] is False

def test_dedupes_ocm_osm_with_sources_and_keeps_unknowns():
    ocm = {**_station("ocm-1", "ocm"), "licence": "CC BY 4.0"}
    osm = {**_station("osm-2", "osm"), "licence": "ODbL-1.0"}
    rows = dedupe_stations([ocm, osm])
    assert len(rows) == 1
    assert set(rows[0]["sources"]) == {"ocm", "osm"}
    assert rows[0]["data_confidence"] == "high"
    assert rows[0]["availability"] == "unknown"
    assert rows[0]["connector_types"] == [] and rows[0]["power_kw"] is None
    assert rows[0]["licence"] == "CC BY 4.0; ODbL-1.0"

def test_connector_and_power_normalisation():
    assert normalise_connector("Type 2") == "type2"
    assert normalise_connector("unlisted plug") == "other"
    assert normalise_connector(None) is None
    assert normalise_power("22; 50 kW") == 50
    assert normalise_power("900 kW") is None


def test_ocm_normaliser_keeps_provider_attribution_and_license():
    from scripts.fetch_ocm import normalise

    rows = normalise(
        [
            {
                "ID": 1,
                "AddressInfo": {"Latitude": 23.1, "Longitude": 80.1, "Title": "Fixture charger"},
                "Connections": [
                    {"ConnectionType": {"Title": "Type 2"}, "PowerKW": 7.4}
                ],
                "DataProvider": {"Title": "Fixture Provider", "License": "CC BY 4.0"},
            }
        ],
        "Madhya Pradesh",
        "Fixture City",
    )
    assert rows[0]["source_name"] == "Open Charge Map / Fixture Provider"
    assert rows[0]["attribution"] == "Fixture Provider via Open Charge Map"
    assert rows[0]["licence"] == "CC BY 4.0"
    assert rows[0]["availability"] == "unknown"

def test_verified_catalog_wins_on_reimport_and_station_availability_stays_unknown():
    db, engine = _db()
    try:
        db.add(VehicleCatalog(id="spec-1", manufacturer="Fixture maker", model="Fixture model", variant=None,
            category="three_wheeler", subtype=None, battery_capacity_kwh=1, certified_range_km=None,
            consumption_kwh_per_km=None, consumption_basis=None, charging_method=None, connector_type=None,
            charging_power_kw=None, payload_capacity_kg=None, verified=True, source_url="https://example.invalid/model",
            retrieved_at=datetime(2026,1,1,tzinfo=timezone.utc), conflicts=[], segment="three_wheeler", state_available=["Madhya Pradesh"], city_available=[]))
        db.commit()
        spec = {"id":"spec-1","manufacturer":"Changed","model":"Changed","battery_capacity_kwh":2,"category":"three_wheeler",
            "state":"Madhya Pradesh","source_url":"https://example.invalid/model","source_name":"manual","verification_status":"estimated",
            "last_updated":NOW,"retrieved_at":NOW,"verified_by":None,"verified_on":None,"state_available":["Madhya Pradesh"]}
        station = {**_station("station-1", "manual"), "licence": "ODbL-1.0"}
        result = import_records(db, {"ev_specs":[spec], "charging_stations":[station]}, bounds=BOUNDS)
        import_records(db, {"ev_specs":[spec], "charging_stations":[station]}, bounds=BOUNDS)
        db.expire_all()
        assert db.get(VehicleCatalog,"spec-1").manufacturer == "Fixture maker"
        assert db.get(Station,"station-1").availability == "unknown"
        assert db.get(Station,"station-1").licence == "ODbL-1.0"
        assert result["imported"]["ev_specs"] == 0
        assert db.query(Station).filter(Station.id=="station-1").count() == 1
    finally:
        db.close(); engine.dispose()

def test_three_wheeler_speed_mapping_and_manual_scope_exclusion():
    assert speed_key("three_wheeler", "other") == "3W"
    row = {"id":"bad","source_url":"https://example.invalid","source_name":"manual","state":"Rajasthan",
           "verification_status":"estimated","last_updated":NOW,"retrieved_at":NOW}
    assert validate_record("ev_manufacturers", {**row,"name":"Fixture"})[0]
    assert in_city_scope({**row,"city":"Test"}, BOUNDS)[0] is False

def test_fetch_requires_reviewed_city_bbox_before_network():
    from scripts.regional_fetch import bbox_for
    with pytest.raises(SystemExit, match="not configured"):
        bbox_for("mp", "Nowhere")


def test_regional_import_endpoint_queues_and_completes_local_data_job():
    import time
    from fastapi.testclient import TestClient
    from app.main import app

    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login", json={"email": "demo@ever.app", "password": "demo1234"}
        ).json()
        headers = {"Authorization": f"Bearer {login['access_token']}"}
        queued = client.post(
            "/api/admin/ingest",
            headers=headers,
            json={"sources": ["regional_json"], "region": {"state": "both"}},
        )
        assert queued.status_code == 202, queued.text
        job_id = queued.json()["job_id"]
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            jobs = client.get("/api/admin/ingest/status", headers=headers).json()["jobs"]
            job = next(row for row in jobs if row["job_id"] == job_id)
            if job["status"] in {"succeeded", "failed"}:
                break
            time.sleep(0.01)
        assert job["status"] == "succeeded", job
        assert "charging_stations" in job["report"]["imported"]

def test_regional_endpoints_and_station_catalog_filters():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.db import SessionLocal
    from app.models import EvDealer, EvGovernmentSource
    with TestClient(app) as client:
        login=client.post("/api/auth/login",json={"email":"demo@ever.app","password":"demo1234"}).json()
        headers={"Authorization":f"Bearer {login['access_token']}"}
        vehicle=client.post("/api/vehicles",headers=headers,json={"display_name":"Regional filter test","category":"two_wheeler","subtype":"scooter","battery_capacity_kwh":3,"current_soc_percent":50,"payload_capacity_kg":80,"connector_type":"type2"}).json()
        now=datetime.now(timezone.utc)
        with SessionLocal() as db:
            db.add_all([
                Station(id="test_fixture_unknown_station",name="Fixture unknown",latitude=23,longitude=80,type="charger",operator="Fixture operator",connector_types=[],power_kw=None,availability="unknown",source="manual",sources=["test_fixture"],data_confidence="low",city="Fixture City",state="Madhya Pradesh",charging_type="dc",access="public",source_url="https://example.invalid/station",verification_status="unverified"),
                Station(id="test_fixture_known_station",name="Fixture known",latitude=23,longitude=80,type="charger",operator="Fixture operator",connector_types=["ccs2"],power_kw=40,availability="unknown",source="manual",sources=["test_fixture"],data_confidence="low",city="Fixture City",state="Madhya Pradesh",charging_type="dc",access="public",source_url="https://example.invalid/station-known",verification_status="unverified"),
                VehicleCatalog(id="test_fixture_model",manufacturer="Fixture maker",model="Fixture model",variant=None,category="three_wheeler",subtype=None,battery_capacity_kwh=10,certified_range_km=100,consumption_kwh_per_km=None,consumption_basis=None,charging_method=None,connector_type=None,charging_power_kw=None,payload_capacity_kg=None,verified=True,source_url="https://example.invalid/model",retrieved_at=now,conflicts=[],segment="three_wheeler",state_available=["Madhya Pradesh"],city_available=["Fixture City"]),
                EvDealer(id="test_fixture_dealer",name="Fixture dealer",manufacturer="Fixture maker",address="Fixture address",city="Fixture City",state="Madhya Pradesh",pin_code=None,latitude=23,longitude=80,phone=None,website_url=None,category="sales",verification_status="unverified",source_url="https://example.invalid/dealer",source_name="test_fixture",last_updated=now),
                EvGovernmentSource(id="test_fixture_policy",state="Madhya Pradesh",topic="policy",title="Fixture policy",publisher="Fixture publisher",url="https://example.invalid/policy",published_on=now.date(),policy_status="as_of_publication_date",summary_note="Fixture only",retrieved_at=now),
                EvManufacturer(id="test_fixture_manufacturer",name="Fixture maker",segments=["three_wheeler"],website=None,source_url="https://example.invalid/manufacturer",state_presence=["Madhya Pradesh"],source_name="test_fixture",verification_status="unverified",last_updated=now,retrieved_at=now),
            ])
            db.commit()
        params={"state":"Madhya Pradesh","city":"Fixture City","operator":"Fixture operator","compatible_with_vehicle_id":vehicle["id"]}
        stations=client.get("/api/stations",params=params).json()["items"]
        assert len(stations)==2
        by_id={s["id"]:s for s in stations}
        assert by_id["test_fixture_unknown_station"]["connector_compatible"] is None
        assert by_id["test_fixture_unknown_station"]["availability"] == "unknown"
        assert by_id["test_fixture_known_station"]["connector_compatible"] is False
        filtered=client.get("/api/stations",params={**params,"charging_type":"dc","min_power_kw":30,"connectors_min":1,"access":"public"}).json()["items"]
        assert [s["id"] for s in filtered]==["test_fixture_known_station"]
        catalog=client.get("/api/catalog/vehicles",params={"segment":"three_wheeler","state_available":"Madhya Pradesh","verified":"true","min_range_km":50,"min_battery_kwh":5,"sort":"range"}).json()
        assert [m["id"] for m in catalog["items"]]==["test_fixture_model"]
        dealers=client.get("/api/dealers",params={"state":"Madhya Pradesh","city":"Fixture City","manufacturer":"Fixture maker","category":"sales","q":"Fixture"}).json()
        assert dealers["count"]==1 and dealers["items"][0]["source_url"]=="https://example.invalid/dealer"
        assert client.get("/api/gov-sources",params={"state":"Madhya Pradesh","topic":"policy"}).json()[0]["policy_status"]=="as_of_publication_date"
        manufacturers=client.get("/api/manufacturers",params={"state":"Madhya Pradesh"}).json()
        assert any(m["id"]=="test_fixture_manufacturer" for m in manufacturers)
        coverage=client.get("/api/regional/coverage").json()
        mp=next(s for s in coverage["states"] if s["state"]=="Madhya Pradesh")
        assert mp["stations"]["total"]>=2 and mp["models"]["verified"]>=1
