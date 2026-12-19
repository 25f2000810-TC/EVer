from app.optimizer.compare import compare_fleets, fleet_totals


def test_compare_uses_each_fleets_ledger_rows_and_evision_minus_standard():
    standard = {"routes": [{"vehicle_id": 4, "delivery_ids": [1], "ledger": {"total_inr": 10.004, "co2_g": 2.25},
        "battery_life": {"relative_wear_score": 3.1}, "route": {"duration_minutes": 5.25, "distance_km": 2.1},
        "energy": {"estimated_kwh": 1.25}}]}
    evision = {"routes": [{"vehicle_id": 5, "delivery_ids": [1], "ledger": {"total_inr": 8.995, "co2_g": 1.8},
        "battery_life": {"relative_wear_score": 2.3}, "route": {"duration_minutes": 6.0, "distance_km": 2.4},
        "energy": {"estimated_kwh": 1.1}}]}
    result = compare_fleets(standard, evision)
    a, b = fleet_totals(standard), fleet_totals(evision)
    assert result["delta_total_inr"] == round(b["total_inr"] - a["total_inr"], 2)
    assert result["delta_relative_wear"] == round(b["relative_wear_score"] - a["relative_wear_score"], 2)
    assert result["delta_minutes"] == round(b["duration_minutes"] - a["duration_minutes"], 2)
    assert result["changed_vehicle_ids"] == [4, 5]


def test_identical_assignment_is_described_as_no_difference():
    result = {"routes": [{"vehicle_id": 4, "delivery_ids": [1], "ledger": {"total_inr": 10},
        "battery_life": {"relative_wear_score": 2}, "route": {"duration_minutes": 5, "distance_km": 2},
        "energy": {"estimated_kwh": 1}}]}
    comparison = compare_fleets(result, result)
    assert comparison["changed_vehicle_ids"] == []
    assert comparison["explanations"] == ["same assignment: no difference for this input"]
