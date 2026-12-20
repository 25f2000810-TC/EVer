import json
from datetime import date, datetime
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ENUMS = json.loads((Path(__file__).resolve().parents[2] / "contract" / "enums.json").read_text(encoding="utf-8"))

VehicleCategory = Literal["two_wheeler", "three_wheeler", "four_wheeler"]
VehicleSegment = Literal["two_wheeler", "three_wheeler", "four_wheeler", "commercial"]
VehicleSubtype = Literal["scooter", "motorcycle", "cargo_two_wheeler", "car", "van", "other"]
VehicleAvailability = Literal["available", "in_use", "charging", "maintenance"]
ChargingMethod = Literal["plug_in", "swap", "other"]
DataQuality = Literal["verified", "estimated", "user_provided"]
StationAvailability = Literal["available", "unavailable", "unknown"]
StationType = Literal["charger", "swap"]
ConnectorType = Literal["type2", "ccs2", "chademo", "gbt", "bharat_ac001", "bharat_dc001", "leccs", "ac_15a_socket", "proprietary", "other", "unknown"]
StationSource = Literal["ocm", "osm", "govt_dataset", "manual", "seed"]
DataConfidence = Literal["high", "medium", "low"]
Priority = Literal["normal", "high", "urgent"]
Objective = Literal["balanced", "distance", "time", "energy", "battery_wear"]
OptimizeMode = Literal["standard", "ever", "compare"]
RecommendMode = Literal["ever", "compare"]
ResultStatus = Literal["success", "partial", "infeasible"]
DataSource = Literal["live", "cached", "demo"]
GeometrySource = Literal["osrm", "cache", "straight_line", "none"]
DistanceSource = Literal["osrm", "cache", "estimated"]
MatrixSource = Literal["osrm", "cache", "haversine"]
AdvisorOptionType = Literal["continue", "charge", "swap"]
DeliveryStatus = Literal["pending", "assigned", "done"]
FleetRole = Literal["owner", "fleet_manager", "dispatcher", "other"]
UserRole = Literal["user", "admin"]
ReasonCode = Literal[
    "PAYLOAD_TOO_HEAVY", "NO_BATTERY_RANGE", "DEADLINE_MISSED", "NO_COMPATIBLE_STATION",
    "VEHICLE_UNAVAILABLE", "CONNECTOR_INCOMPATIBLE", "BELOW_RESERVE", "STRANDING_RISK_TOO_HIGH",
]
ErrorCode = Literal[
    "UNAUTHENTICATED", "FORBIDDEN", "NOT_FOUND", "CONFLICT", "VALIDATION_ERROR",
    "RATE_LIMITED", "UPSTREAM_UNAVAILABLE", "INTERNAL",
]


class LatLngInput(BaseModel):
    latitude: float
    longitude: float
    label: str | None = None


class LatLng(BaseModel):
    latitude: float
    longitude: float
    label: str | None


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    onboarding_completed: bool
    is_demo: bool
    role: UserRole


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    full_name: str = Field(min_length=1, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes.")
        if not any(char.isalpha() for char in value) or not any(char.isdigit() for char in value):
            raise ValueError("Password must contain at least one letter and one number.")
        return value


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes.")
        return value


class AuthResponse(BaseModel):
    user: UserOut
    access_token: str
    token_type: Literal["bearer"]


class AuthMeResponse(BaseModel):
    user: UserOut


class ProfileOut(BaseModel):
    user_id: int
    organization_name: str | None
    phone: str | None
    city: str | None
    fleet_role: FleetRole | None
    depot: LatLng | None
    onboarding_completed: bool


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    organization_name: str | None = None
    phone: str | None = None
    city: str | None = None
    fleet_role: FleetRole | None = None
    depot: LatLngInput | None = None
    onboarding_completed: bool | None = None


class VehicleCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=120)
    registration_no: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    category: VehicleCategory
    subtype: VehicleSubtype | None = None
    battery_capacity_kwh: float = Field(gt=0)
    current_soc_percent: float = Field(ge=0, le=100)
    soh_percent: float | None = Field(default=None, ge=0, le=100)
    range_km: float | None = Field(default=None, gt=0)
    consumption_kwh_per_km: float | None = Field(default=None, gt=0)
    payload_capacity_kg: float = Field(gt=0)
    charging_method: ChargingMethod | None = None
    connector_type: ConnectorType | None = None
    charging_power_kw: float | None = Field(default=None, gt=0)
    swap_compatible: bool = False
    swap_network: str | None = None
    availability: VehicleAvailability = "available"
    data_quality: DataQuality = "user_provided"
    catalog_id: str | None = None
    source_url: str | None = None
    segment: VehicleSegment | None = None


class VehiclePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    registration_no: str | None = None
    manufacturer: str | None = None
    model: str | None = None
    category: VehicleCategory | None = None
    subtype: VehicleSubtype | None = None
    battery_capacity_kwh: float | None = Field(default=None, gt=0)
    current_soc_percent: float | None = Field(default=None, ge=0, le=100)
    soh_percent: float | None = Field(default=None, ge=0, le=100)
    range_km: float | None = Field(default=None, gt=0)
    consumption_kwh_per_km: float | None = Field(default=None, gt=0)
    payload_capacity_kg: float | None = Field(default=None, gt=0)
    charging_method: ChargingMethod | None = None
    connector_type: ConnectorType | None = None
    charging_power_kw: float | None = Field(default=None, gt=0)
    swap_compatible: bool | None = None
    swap_network: str | None = None
    availability: VehicleAvailability | None = None
    data_quality: DataQuality | None = None
    catalog_id: str | None = None
    source_url: str | None = None
    segment: VehicleSegment | None = None


class VehicleOut(BaseModel):
    id: int
    display_name: str
    registration_no: str | None
    manufacturer: str | None
    model: str | None
    category: VehicleCategory
    subtype: VehicleSubtype | None
    battery_capacity_kwh: float
    current_soc_percent: float
    soh_percent: float | None
    range_km: float | None
    consumption_kwh_per_km: float | None
    payload_capacity_kg: float
    charging_method: ChargingMethod | None
    connector_type: ConnectorType | None
    charging_power_kw: float | None
    swap_compatible: bool
    swap_network: str | None
    availability: VehicleAvailability
    data_quality: DataQuality
    catalog_id: str | None
    source_url: str | None
    segment: VehicleSegment | None = None


class VehicleListOut(BaseModel):
    items: list[VehicleOut]
    count: int


class CatalogConflictValue(BaseModel):
    source: str
    value: float | str


class CatalogConflict(BaseModel):
    field: str
    values: list[CatalogConflictValue]


class CatalogVehicleOut(BaseModel):
    id: str
    manufacturer: str
    model: str
    variant: str | None
    category: VehicleCategory
    subtype: VehicleSubtype | None
    battery_capacity_kwh: float
    certified_range_km: float | None
    consumption_kwh_per_km: float | None
    consumption_basis: Literal["manufacturer", "derived_from_certified_range"] | None
    charging_method: ChargingMethod | None
    connector_type: ConnectorType | None
    charging_power_kw: float | None
    payload_capacity_kg: float | None
    verified: bool
    source_url: str
    retrieved_at: datetime
    conflicts: list[CatalogConflict]
    segment: VehicleSegment | None = None
    state_available: list[str] = []
    city_available: list[str] = []
    source_name: str | None = None
    verification_status: str | None = None
    attribution: str | None = None


class CatalogListOut(BaseModel):
    items: list[CatalogVehicleOut]
    count: int


class DeliveryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    destination: LatLngInput
    payload_kg: float = Field(gt=0)
    priority: Priority = "normal"
    deadline_at: datetime | None = None
    service_minutes: int = Field(default=0, ge=0)


class DeliveryOut(BaseModel):
    id: int
    destination: LatLng
    payload_kg: float
    priority: Priority
    deadline_at: datetime | None
    service_minutes: int
    status: DeliveryStatus


class DeliveryListOut(BaseModel):
    items: list[DeliveryOut]
    count: int


class StationOut(BaseModel):
    id: str
    name: str
    latitude: float
    longitude: float
    type: StationType
    operator: str | None
    connector_types: list[ConnectorType]
    power_kw: float | None
    tariff_inr_per_kwh: float | None
    swap_price_inr_per_kwh: float | None
    swap_networks: list[str]
    availability: StationAvailability
    availability_as_of: datetime | None
    source: StationSource
    sources: list[str]
    data_confidence: DataConfidence
    last_verified_at: datetime | None
    attribution: str | None
    city: str | None
    state: str | None
    address: str | None = None
    charging_type: Literal["ac", "dc", "swap"] | None = None
    connector_count: int | None = None
    operating_hours: str | None = None
    access: Literal["public", "restricted", "unknown"] | None = None
    source_url: str | None = None
    connector_compatible: bool | None = None
    verification_status: str | None = None
    source_name: str | None = None
    licence: str | None = None
    retrieved_at: datetime | None = None
    trust_score: float = 0
    trust_band: Literal["high", "moderate", "low", "very_low"] = "very_low"
    verification_freshness: Literal["unknown", "very_recent", "recent", "aging", "stale"] = "unknown"
    report_count: int = 0
    recent_report_count: int = 0
    negative_reports: int = 0
    is_operational_guarantee: bool = False


class StationReportCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    report_category: Literal["working", "not_working", "non_existent", "permanently_closed", "temporarily_inaccessible", "connector_unavailable", "incorrect_location"]
    reported_status: Literal["working", "out_of_service", "non_existent", "temporarily_closed", "permanently_closed", "connector_unavailable", "incorrect_location"]
    connector_types: list[str] = Field(default_factory=list, max_length=12)
    description: str | None = Field(default=None, max_length=500)
    evidence_url: str | None = Field(default=None, max_length=1000)


class StationReportOut(BaseModel):
    id: int
    station_id: str
    report_category: str
    reported_status: str
    connector_types: list[str]
    description: str | None
    evidence_url: str | None
    review_status: str
    created_at: datetime


class StationVerificationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verification_source: str = Field(min_length=2, max_length=80)
    verification_result: Literal["operational", "out_of_service", "non_existent", "temporarily_closed", "permanently_closed"]
    confidence: float = Field(ge=0, le=1)
    expiry_at: datetime | None = None


class StationOverrideOut(StationOut):
    overridden: bool


class StationListOut(BaseModel):
    items: list[StationOut]
    count: int
    data_as_of: datetime | None


class StationPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    availability: StationAvailability


class GeocodeItem(BaseModel):
    label: str
    latitude: float
    longitude: float
    source: Literal["nominatim", "cache", "seed"]


class GeocodeResponse(BaseModel):
    items: list[GeocodeItem]


class LineStringGeometry(BaseModel):
    type: Literal["LineString"]
    coordinates: list[list[float]]


class RouteBlock(BaseModel):
    distance_km: float
    duration_minutes: float
    geometry: LineStringGeometry | None
    geometry_source: GeometrySource
    distance_source: DistanceSource


class EnergyBlock(BaseModel):
    estimated_kwh: float
    start_soc_percent: float
    arrival_soc_percent: float | None
    reserve_soc_percent: float
    reserve_satisfied: bool


class BatteryLifeBlock(BaseModel):
    relative_wear_score: float
    wear_cost_inr: float | None
    explanation: str
    is_heuristic: Literal[True]


class Ledger(BaseModel):
    energy_inr: float
    wear_inr: float
    time_inr: float
    late_penalty_inr: float
    total_inr: float
    co2_g: float
    assumptions_version: str


class AdvisorOption(BaseModel):
    type: AdvisorOptionType
    station_id: str | None
    feasible: bool
    reject_reason_code: str | None
    reject_reason: str | None
    detour_km: float
    added_time_minutes: float
    energy_kwh: float
    energy_inr: float
    wear_inr: float
    time_inr: float
    late_penalty_inr: float
    total_inr: float
    co2_g: float
    stranding_risk: float | None
    warning: str | None = None
    trust_score: float | None = None
    trust_status: str | None = None
    trust_penalty_inr: float = 0
    objective_inr: float | None = None
    relative_wear_score: float | None = None
    tariff_inr_per_kwh: float | None = None


class EnergyAdvisor(BaseModel):
    required: bool
    chosen: AdvisorOptionType | None
    options: list[AdvisorOption]
    assumptions_version: str


class ChargingStop(BaseModel):
    station_id: str
    name: str
    latitude: float
    longitude: float
    type: StationType
    operator: str | None
    connector_types: list[str]
    connector_compatible: bool | None
    availability: StationAvailability
    availability_as_of: datetime | None
    source: StationSource
    detour_km: float | None
    estimated_charge_minutes: float | None
    soc_arrival_percent: float | None
    soc_departure_percent: float | None
    source_url: str | None = None
    warning: str | None = None


class NearbyStation(StationOut):
    connector_compatible: bool | None


class VehicleRanking(BaseModel):
    vehicle_id: int
    rank: int | None
    score: float | None
    feasible: bool
    reason_codes: list[ReasonCode]
    reasons: list[str]
    total_inr: float | None
    relative_wear_score: float | None
    energy_kwh: float | None = None
    energy_inr: float | None = None
    wear_cost_inr: float | None = None
    duration_minutes: float | None = None
    arrival_soc_percent: float | None = None
    co2_g: float | None = None
    needs_energy_stop: bool = False
    distance_km: float | None = None
    start_soc_percent: float | None = None
    reserve_soc_percent: float | None = None
    reserve_satisfied: bool | None = None
    time_inr: float | None = None
    late_penalty_inr: float | None = None
    geometry: dict[str, Any] | None = None
    geometry_source: str | None = None
    distance_source: str | None = None
    charging_stops: list[ChargingStop] = Field(default_factory=list)
    energy_advisor: EnergyAdvisor | None = None
    explanation: list[str] = Field(default_factory=list)


class RecommendComparison(BaseModel):
    standard_vehicle_id: int | None
    ever_vehicle_id: int | None
    changed: bool
    delta_total_inr: float | None
    delta_relative_wear: float | None
    delta_minutes: float | None
    explanations: list[str]


class RouteRecommendRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    origin: LatLngInput
    destination: LatLngInput
    payload_kg: float | None = Field(default=None, gt=0)
    priority: Priority = "normal"
    deadline_at: datetime | None = None
    reserve_soc_percent: float | None = Field(default=None, ge=0, le=100)
    vehicle_ids: list[int] | None = None
    objective: Objective = "balanced"
    mode: RecommendMode = "ever"
    allow_charging_stops: bool = True


class RouteRecommendResponse(BaseModel):
    optimization_id: int
    status: ResultStatus
    data_source: DataSource
    recommended_vehicle_id: int | None
    suitability_score: float | None
    route: RouteBlock | None
    energy: EnergyBlock | None
    battery_life: BatteryLifeBlock | None
    energy_advisor: EnergyAdvisor | None
    ledger: Ledger | None
    charging_stops: list[ChargingStop]
    nearby_stations: list[NearbyStation]
    vehicle_rankings: list[VehicleRanking]
    explanation: list[str]
    comparison: RecommendComparison | None
    warnings: list[str]


class OptimizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    depot: LatLngInput
    delivery_ids: list[int] = Field(min_length=1)
    mode: OptimizeMode = "compare"
    objective: Objective = "balanced"
    reserve_soc_percent: float | None = Field(default=None, ge=0, le=100)
    allow_charging_stops: bool = True
    shift_start_at: datetime | None = None
    max_solve_seconds: int | None = Field(default=8, ge=1, le=60)


class StopOut(BaseModel):
    type: Literal["depot", "delivery", "charge", "swap"]
    ref_id: str | None
    latitude: float
    longitude: float
    eta_minutes: float
    soc_arrival_percent: float | None
    soc_departure_percent: float | None


class RouteResult(BaseModel):
    vehicle_id: int
    delivery_ids: list[int]
    route: RouteBlock
    energy: EnergyBlock
    battery_life: BatteryLifeBlock
    energy_advisor: EnergyAdvisor | None
    ledger: Ledger
    charging_stops: list[ChargingStop]
    stops: list[StopOut]
    suitability_score: float | None
    explanation: list[str]


class FleetSummary(BaseModel):
    vehicles_used: int
    deliveries_assigned: int
    distance_km: float
    energy_kwh: float
    duration_minutes: float
    relative_wear_score: float
    total_inr: float
    co2_g: float


class UnassignedItem(BaseModel):
    delivery_id: int
    reason_codes: list[ReasonCode]
    reasons: list[str]


class FleetResult(BaseModel):
    summary: FleetSummary
    routes: list[RouteResult]
    unassigned: list[UnassignedItem]


class OptimizeComparison(BaseModel):
    delta_total_inr: float
    delta_relative_wear: float
    delta_minutes: float
    changed_vehicle_ids: list[int]
    explanations: list[str]
    totals: dict[str, dict[str, float]]


class OptimizeResponse(BaseModel):
    optimization_id: int
    status: ResultStatus
    data_source: DataSource
    matrix_source: MatrixSource
    results: dict[str, FleetResult]
    comparison: OptimizeComparison | None
    warnings: list[str]


class BreakevenResponse(BaseModel):
    vehicle_id: int
    km: list[float]
    charge_inr_per_km: list[float]
    swap_inr_per_km: list[float]
    crossover_km: float | None
    crossover_reason: str | None = None
    assumptions_version: str


class ScenarioOut(BaseModel):
    id: Literal["A", "B", "C", "D", "E"]
    name: str
    description: str
    route_request: dict[str, Any] | None = None
    optimize_request: dict[str, Any] | None = None
    station_id: str | None = None
    station_name: str | None = None
    van_vehicle_id: int | None = None
    vehicle_ids: list[int] | None = None
    charging_schedule_request: dict[str, Any] | None = None


class ScenariosResponse(BaseModel):
    items: list[ScenarioOut]
    depot_presets: list[dict[str, Any]] = Field(default_factory=list)


class ChargingScheduleRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    optimization_id: int | None = None
    window_start_at: datetime | None = None
    window_end_at: datetime | None = None
    charger_count: int | None = Field(default=None, ge=1, le=100)
    charger_kw: float | None = Field(default=None, gt=0)
    site_power_limit_kw: float | None = Field(default=None, gt=0)
    target_soc_percent: float | None = Field(default=None, ge=0, le=100)
    slot_minutes: int = Field(default=15, ge=5, le=60)
    mode: Literal["uncoordinated", "coordinated", "compare"] = "compare"


class ChargingSessionOut(BaseModel):
    vehicle_id: int
    charger_index: int
    start_at: datetime
    end_at: datetime
    energy_kwh: float
    start_soc_percent: float
    end_soc_percent: float
    cost_inr: float
    co2_g: float
    ready_by_at: datetime
    met_deadline: bool
    queued_minutes: float


class ChargingLoadSlot(BaseModel):
    slot_start_at: datetime
    total_kw: float
    band: Literal["offpeak", "standard", "peak"]
    limit_kw: float


class UnscheduledVehicle(BaseModel):
    vehicle_id: int
    reason: str


class ChargingSummary(BaseModel):
    total_kwh: float
    total_cost_inr: float
    effective_inr_per_kwh: float | None
    peak_kw: float
    peak_limit_kw: float
    offpeak_share_percent: float
    charger_utilization_percent: float
    vehicles_ready_percent: float
    total_queue_minutes: float
    co2_g: float


class ScheduleResult(BaseModel):
    sessions: list[ChargingSessionOut]
    load_profile: list[ChargingLoadSlot]
    unscheduled: list[UnscheduledVehicle]
    summary: ChargingSummary


class ScheduleComparison(BaseModel):
    delta_cost_inr: float
    delta_peak_kw: float
    delta_offpeak_share_percent: float
    peak_limit_exceeded_uncoordinated: bool
    explanations: list[str]


class ChargingScheduleResponse(BaseModel):
    schedule_id: int
    status: Literal["success", "partial"]
    data_source: DataSource
    assumptions_version: str
    results: dict[str, ScheduleResult]
    comparison: ScheduleComparison | None
    warnings: list[str]


class WhatIfSetVehicle(BaseModel):
    type: Literal["set_vehicle"]
    vehicle_id: int
    current_soc_percent: float | None = Field(default=None, ge=0, le=100)
    soh_percent: float | None = Field(default=None, ge=0, le=100)


class WhatIfStationUnavailable(BaseModel):
    type: Literal["station_unavailable"]
    station_id: str


class WhatIfAddDelivery(BaseModel):
    type: Literal["add_delivery"]
    destination: LatLngInput
    payload_kg: float = Field(gt=0)
    priority: Priority = "normal"
    deadline_at: datetime | None = None


class WhatIfScalePayload(BaseModel):
    type: Literal["scale_payload"]
    factor: float = Field(gt=0)


WhatIfMutation = WhatIfSetVehicle | WhatIfStationUnavailable | WhatIfAddDelivery | WhatIfScalePayload


class WhatIfRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_optimization_id: int
    mutations: list[WhatIfMutation]


class WhatIfDiff(BaseModel):
    changed_vehicle_ids: list[int]
    delta_total_inr: float
    delta_minutes: float
    notes: list[str]


class WhatIfResponse(OptimizeResponse):
    diff: WhatIfDiff


class EnergyByVehicle(BaseModel):
    vehicle_id: int
    display_name: str
    estimated_kwh: float | None


class ChargingSwapShare(BaseModel):
    charge: float | None
    swap: float | None


class AnalyticsBasis(BaseModel):
    optimization_id: int | None
    schedule_id: int | None


class AnalyticsBucket(BaseModel):
    label: str
    count: int


class FleetAnalyticsBlock(BaseModel):
    vehicles_total: int
    vehicles_available: int
    avg_soc_percent: float | None
    avg_soh_percent: float | None
    vehicles_below_reserve: int
    soc_buckets: list[AnalyticsBucket]
    soh_buckets: list[AnalyticsBucket]


class EnergyVehicleMetric(BaseModel):
    vehicle_id: int
    display_name: str
    km: float
    kwh: float
    kwh_per_km: float | None
    deliveries: int
    share_percent: float | None


class EnergyAnalyticsBlock(BaseModel):
    total_kwh: float | None
    total_km: float | None
    kwh_per_km: float | None
    kwh_per_delivery: float | None
    co2_g: float | None
    by_vehicle: list[EnergyVehicleMetric]


class BatteryVehicleMetric(BaseModel):
    vehicle_id: int
    display_name: str
    usable_kwh: float | None
    kwh_used: float | None
    usable_capacity_used_percent: float | None
    route_dod_percent: float | None
    soc_start_percent: float | None
    soc_end_percent: float | None
    soh_percent: float | None
    relative_wear_score: float | None
    wear_cost_inr: float | None
    equivalent_cycles: float | None


class BatteryUtilizationBlock(BaseModel):
    is_heuristic: Literal[True]
    by_vehicle: list[BatteryVehicleMetric]


class EnergyMethodBlock(BaseModel):
    depot_kwh: float | None
    en_route_charge_kwh: float | None
    swap_kwh: float | None


class ChargingEfficiencyBlock(BaseModel):
    energy_by_method: EnergyMethodBlock
    effective_inr_per_kwh: float | None
    offpeak_share_percent: float | None
    charger_utilization_percent: float | None
    peak_kw: float | None
    uncoordinated_peak_kw: float | None
    cost_saved_inr: float | None
    queue_minutes: float | None
    charging_idle_minutes: float | None
    definition: str


class InfrastructureStationMetric(BaseModel):
    station_id: str
    name: str
    type: str | None
    vehicles_routed: int
    kwh: float


class DepotInfrastructureMetric(BaseModel):
    peak_kw: float | None
    limit_kw: float | None
    utilization_percent: float | None


class InfrastructureBlock(BaseModel):
    stations: list[InfrastructureStationMetric]
    depot: DepotInfrastructureMetric


class AnalyticsFleetResponse(BaseModel):
    as_of: datetime
    data_source: DataSource
    basis: AnalyticsBasis | None
    fleet: FleetAnalyticsBlock
    energy: EnergyAnalyticsBlock
    battery_utilization: BatteryUtilizationBlock
    charging_efficiency: ChargingEfficiencyBlock
    infrastructure: InfrastructureBlock
    warnings: list[str]
    # Retained for compatibility with the original dashboard payload.
    vehicles_count: int
    deliveries_count: int
    available_vehicles: int
    average_soc_percent: float | None
    average_soh_percent: float | None
    energy_by_vehicle: list[EnergyByVehicle]
    charging_vs_swap_share: ChargingSwapShare
    inr_per_delivery: float | None
    co2_g: float | None
    assumptions_version: str


class AdminResetResponse(BaseModel):
    status: Literal["ok"]
    vehicles_count: int
    deliveries_count: int
    stations_count: int
    catalog_count: int
    seeded_at: datetime


class IngestRegion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["mp", "mh", "both"] = "both"
    city: str | None = Field(default=None, min_length=1, max_length=100)


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sources: list[Literal["ocm", "osm", "regional_json"]] = Field(min_length=1)
    region: IngestRegion = Field(default_factory=IngestRegion)


class IngestJobOut(BaseModel):
    job_id: str
    status: Literal["queued", "running", "succeeded", "failed"]
    sources: list[str]
    submitted_at: datetime
    completed_at: datetime | None
    error: str | None
    report: dict[str, Any] | None


class IngestSourceStatus(BaseModel):
    source: str
    status: Literal["queued", "running", "succeeded", "failed"]
    last_run_at: datetime | None


class IngestStatusResponse(BaseModel):
    jobs: list[IngestJobOut]


class Capabilities(BaseModel):
    auth: bool
    catalog: bool
    geocode: bool
    route_recommend: bool
    fleet_optimize: bool
    whatif: bool
    breakeven: bool
    osrm: bool
    charging_schedule: bool = False
    regional_data: bool = False


class HealthData(BaseModel):
    stations_count: int
    stations_last_ingested_at: datetime | None
    catalog_count: int
    catalog_last_ingested_at: datetime | None


class HealthResponse(BaseModel):
    status: Literal["ok"]
    api_version: str
    capabilities: Capabilities
    data: HealthData
    config_version: str


class ReadinessResponse(BaseModel):
    status: Literal["ready"]
    database: Literal["ok"]


class ErrorBody(BaseModel):
    code: ErrorCode
    message: str
    fields: dict[str, str] | None
    request_id: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


class ConfigModel(BaseModel):
    model_config = ConfigDict(extra="allow")
    config_version: str

class ManufacturerOut(BaseModel):
    id: str; name: str; segments: list[str]; website: str | None
    source_url: str; state_presence: list[str]; source_name: str | None = None
    verification_status: str | None = None; last_updated: datetime | None = None
    retrieved_at: datetime | None = None

class DealerOut(BaseModel):
    id: str; name: str; manufacturer: str | None; address: str | None
    city: str; state: str; pin_code: str | None; latitude: float | None
    longitude: float | None; phone: str | None; website_url: str | None
    category: Literal["sales", "service", "both"]
    verification_status: Literal["verified", "estimated", "community_reported", "unverified", "unavailable"]
    source_url: str; source_name: str; last_updated: datetime; retrieved_at: datetime | None = None
    licence: str | None = None; attribution: str | None = None

class DealerListOut(BaseModel):
    items: list[DealerOut]; count: int; page: int; page_size: int; data_as_of: datetime | None

class GovernmentSourceOut(BaseModel):
    id: str; state: str; topic: Literal["policy", "registration_stats", "incentive", "charging_programme", "other"]
    title: str; publisher: str; url: str; published_on: date | None
    policy_status: str; summary_note: str | None; retrieved_at: datetime
    source_name: str | None = None; verification_status: str | None = None
    last_updated: datetime | None = None; licence: str | None = None; attribution: str | None = None

class CoverageCount(BaseModel):
    total: int; verified: int; unverified: int

class CoverageCity(BaseModel):
    city: str; stations: CoverageCount; dealers: CoverageCount; models: CoverageCount

class CoverageState(BaseModel):
    state: str; stations: CoverageCount; dealers: CoverageCount; models: CoverageCount
    cities: list[CoverageCity]

class RegionalCoverageOut(BaseModel):
    states: list[CoverageState]; data_as_of: datetime | None


def assert_contract_enums():
    from . import schemas as s
    mappings = {
        "vehicle_category": ("VehicleCategory", s.VehicleCategory),
        "vehicle_segment": ("VehicleSegment", s.VehicleSegment),
        "vehicle_subtype": ("VehicleSubtype", s.VehicleSubtype),
        "vehicle_availability": ("VehicleAvailability", s.VehicleAvailability),
        "station_availability": ("StationAvailability", s.StationAvailability),
        "station_type": ("StationType", s.StationType),
        "connector_type": ("ConnectorType", s.ConnectorType),
        "charging_method": ("ChargingMethod", s.ChargingMethod),
        "priority": ("Priority", s.Priority),
        "objective": ("Objective", s.Objective),
        "optimize_mode": ("OptimizeMode", s.OptimizeMode),
        "recommend_mode": ("RecommendMode", s.RecommendMode),
        "result_status": ("ResultStatus", s.ResultStatus),
        "data_source": ("DataSource", s.DataSource),
        "data_quality": ("DataQuality", s.DataQuality),
        "data_confidence": ("DataConfidence", s.DataConfidence),
        "station_source": ("StationSource", s.StationSource),
        "geometry_source": ("GeometrySource", s.GeometrySource),
        "distance_source": ("DistanceSource", s.DistanceSource),
        "matrix_source": ("MatrixSource", s.MatrixSource),
        "advisor_option_type": ("AdvisorOptionType", s.AdvisorOptionType),
        "delivery_status": ("DeliveryStatus", s.DeliveryStatus),
        "fleet_role": ("FleetRole", s.FleetRole),
        "user_role": ("UserRole", s.UserRole),
    }
    from typing import get_args
    for contract_name, (_, alias) in mappings.items():
        assert list(get_args(alias)) == ENUMS[contract_name], f"contract enum mismatch: {contract_name}"
    reason_values = [str(v) for v in ENUMS["reason_code"]]
    assert list(get_args(s.ReasonCode)) == reason_values, "contract enum mismatch: reason_code"
    assert list(get_args(s.ErrorCode)) == [str(v) for v in ENUMS["error_code"]], "contract enum mismatch: error_code"
