from app.config import load_config
from app.core.advisor import advise
from app.core.risk import stranding_risk


def case():
    vehicle={"battery_capacity_kwh":4,"soh_percent":100,"current_soc_percent":40,
      "swap_compatible":True,"swap_network":"Demo Network","connector_type":"type2","charging_power_kw":7,
      "category":"two_wheeler","subtype":"scooter"}
    leg={"usable_kwh":4,"current_soc_percent":40,"reserve_soc_percent":15,
      "energy_kwh":2.5,"current_location":(0,0),"destination":(0,.04)}
    return vehicle,leg


def test_advisor_continue_when_comfortable():
    vehicle,leg=case(); vehicle["current_soc_percent"]=95; leg["current_soc_percent"]=95; leg["energy_kwh"]=.4
    result=advise(vehicle,leg,[],load_config())
    assert result["chosen"]=="continue"
    assert result["options"][0]["feasible"] is True


def test_advisor_can_choose_swap_when_charge_is_slow():
    vehicle,leg=case()
    stations=[
      {"id":"slow","type":"charger","latitude":0,"longitude":.02,"availability":"available","connector_types":["type2"],"power_kw":.5,"tariff_inr_per_kwh":8,"data_confidence":"high"},
      {"id":"swap","type":"swap","latitude":0,"longitude":.02,"availability":"available","connector_types":[],"swap_networks":["Demo Network"],"swap_price_inr_per_kwh":34,"data_confidence":"high"},
    ]
    assert advise(vehicle,leg,stations,load_config())["chosen"]=="swap"


def test_advisor_can_choose_charge_when_charger_is_fast():
    vehicle,leg=case()
    stations=[
      {"id":"fast","type":"charger","latitude":0,"longitude":.02,"availability":"available","connector_types":["type2"],"power_kw":22,"tariff_inr_per_kwh":6,"data_confidence":"high"},
      {"id":"swap","type":"swap","latitude":0,"longitude":.02,"availability":"available","connector_types":[],"swap_networks":["Demo Network"],"swap_price_inr_per_kwh":34,"data_confidence":"high"},
    ]
    assert advise(vehicle,leg,stations,load_config())["chosen"]=="charge"


def test_advisor_lists_connector_incompatibility():
    vehicle,leg=case()
    result=advise(vehicle,leg,[{"id":"bad","type":"charger","latitude":0,"longitude":.02,"availability":"available","connector_types":["ccs2"],"power_kw":22}],load_config())
    option=next(o for o in result["options"] if o["station_id"]=="bad")
    assert option["feasible"] is False
    assert option["reject_reason_code"]=="CONNECTOR_INCOMPATIBLE"

def test_unknown_connector_is_rejected_when_a_known_compatible_station_is_reachable():
    vehicle,leg=case()
    stations=[
      {"id":"known","type":"charger","latitude":0,"longitude":.02,"availability":"available","connector_types":["type2"],"power_kw":22},
      {"id":"unknown","type":"charger","latitude":0,"longitude":.021,"availability":"available","connector_types":[],"power_kw":22},
    ]
    result=advise(vehicle,leg,stations,load_config())
    unknown=next(o for o in result["options"] if o["station_id"]=="unknown")
    assert not unknown["feasible"]
    assert unknown["reject_reason_code"]=="CONNECTOR_INCOMPATIBLE"
    assert unknown["reject_reason"]=="connector data unknown"

def test_unknown_connector_can_be_suggested_with_warning_if_no_known_station_reachable():
    vehicle,leg=case()
    station={"id":"unknown","type":"charger","latitude":0,"longitude":.02,"availability":"available","connector_types":[],"power_kw":22}
    result=advise(vehicle,leg,[station],load_config())
    unknown=next(o for o in result["options"] if o["station_id"]=="unknown")
    assert unknown["feasible"]
    assert unknown["warning"]

def test_swap_requires_matching_known_network():
    vehicle,leg=case()
    station={"id":"swap","type":"swap","latitude":0,"longitude":.02,"availability":"available","swap_networks":["Other Network"]}
    option=next(o for o in advise(vehicle,leg,[station],load_config())["options"] if o["station_id"]=="swap")
    assert not option["feasible"]
    assert option["reject_reason_code"]=="NO_COMPATIBLE_STATION"


def test_stranding_risk_decreases_with_battery_margin():
    low=stranding_risk(2.0,4.0,55)
    high=stranding_risk(2.0,4.0,90)
    assert high<=low
