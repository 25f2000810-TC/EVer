// Hand-copied EXACTLY from api-contract.md v1.0.
// Replace with openapi-typescript generated output when syncing against the backend.

import type {
  AdvisorOptionType,
  ChargingMethod,
  ConnectorType,
  DataConfidence,
  DataQuality,
  DataSource,
  DeliveryStatus,
  DistanceSource,
  ErrorCode,
  FleetRole,
  GeometrySource,
  MatrixSource,
  Objective,
  OptimizeMode,
  Priority,
  ReasonCode,
  RecommendMode,
  ResultStatus,
  StationAvailability,
  StationSource,
  StationType,
  VehicleAvailability,
  VehicleCategory,
  VehicleSubtype,
} from './enums';

export type LatLng = {
  latitude: number;
  longitude: number;
  label: string | null;
};

export type ListResponse<T> = {
  items: T[];
  count: number;
};

export type ErrorEnvelope = {
  error: {
    code: ErrorCode;
    message: string;
    fields?: Record<string, string>;
    request_id?: string;
  };
};

export type Vehicle = {
  id: number;
  display_name: string;
  registration_no: string | null;
  manufacturer: string | null;
  model: string | null;
  category: VehicleCategory;
  subtype: VehicleSubtype | null;
  battery_capacity_kwh: number;
  current_soc_percent: number; // 0-100
  soh_percent: number | null; // 0-100
  range_km: number | null;
  consumption_kwh_per_km: number | null;
  payload_capacity_kg: number;
  charging_method: ChargingMethod | null;
  connector_type: ConnectorType | string | null;
  charging_power_kw: number | null;
  swap_compatible: boolean;
  swap_network: string | null;
  availability: VehicleAvailability;
  data_quality: DataQuality;
  catalog_id: string | null;
  source_url: string | null;
  segment?: string | null;
};

export type VehicleCreateRequest = Omit<Vehicle, 'id'>;
export type VehicleUpdateRequest = Partial<Omit<Vehicle, 'id'>>;

export type CatalogVehicle = {
  id: string;
  manufacturer: string;
  model: string;
  variant: string | null;
  category: VehicleCategory;
  subtype: VehicleSubtype | null;
  battery_capacity_kwh: number;
  certified_range_km: number | null;
  consumption_kwh_per_km: number | null;
  consumption_basis: 'manufacturer' | 'derived_from_certified_range' | null;
  charging_method: ChargingMethod | null;
  connector_type: string | null;
  charging_power_kw: number | null;
  payload_capacity_kg: number | null;
  verified: boolean;
  source_url: string;
  retrieved_at: string;
  conflicts: {
    field: string;
    values: { source: string; value: number | string }[];
  }[];
  segment?: string | null;
  state_available?: string[];
  city_available?: string[];
  source_name?: string | null;
  verification_status?: string | null;
  trust_score?: number;
  trust_band?: 'high' | 'moderate' | 'low' | 'very_low';
  verification_freshness?: 'unknown' | 'very_recent' | 'recent' | 'aging' | 'stale';
  report_count?: number;
  recent_report_count?: number;
  negative_reports?: number;
  is_operational_guarantee?: boolean;
  attribution?: string | null;
};

export type RegionalProvenance = { source_name: string | null; source_url: string; last_updated?: string | null; retrieved_at?: string | null; verification_status?: string | null };
export type Dealer = RegionalProvenance & { id: string; name: string; manufacturer: string | null; address: string | null; city: string; state: string; pin_code: string | null; latitude: number | null; longitude: number | null; phone: string | null; website_url: string | null; category: string };
export type Manufacturer = RegionalProvenance & { id: string; name: string; segments: string[]; website: string | null; state_presence: string[] };
export type GovernmentSource = RegionalProvenance & { id: string; state: string; topic: string; title: string; publisher: string; url: string; published_on: string | null; policy_status: string; summary_note: string | null };
export type CoverageCount = { total: number; verified: number; unverified: number };
export type CoverageCity = { city: string; stations: CoverageCount; dealers: CoverageCount; models: CoverageCount };
export type CoverageState = { state: string; stations: CoverageCount; dealers: CoverageCount; models: CoverageCount; cities: CoverageCity[] };
export type RegionalCoverage = { states: CoverageState[]; data_as_of: string | null };

export type Station = {
  id: string;
  name: string;
  latitude: number;
  longitude: number;
  type: StationType;
  operator: string | null;
  connector_types: string[];
  power_kw: number | null;
  tariff_inr_per_kwh: number | null;
  swap_price_inr_per_kwh: number | null;
  swap_networks: string[];
  availability: StationAvailability; // "unknown" unless a source says otherwise
  availability_as_of: string | null;
  source: StationSource;
  sources: string[];
  data_confidence: DataConfidence;
  last_verified_at: string | null;
  attribution: string | null;
  city: string | null;
  state: string | null;
  overridden?: boolean;
  source_url?: string | null;
  source_name?: string | null;
  address?: string | null;
  hours?: string | null;
  operating_hours?: string | null;
  access?: string | null;
  verification_status?: string | null;
  trust_score?: number;
  trust_band?: 'high' | 'moderate' | 'low' | 'very_low';
  verification_freshness?: 'unknown' | 'very_recent' | 'recent' | 'aging' | 'stale';
  report_count?: number;
  recent_report_count?: number;
  negative_reports?: number;
  is_operational_guarantee?: boolean;
  charging_type?: string | null;
  connector_compatible?: boolean | null;
};

export type StationListResponse = {
  items: Station[];
  count: number;
  data_as_of: string | null;
};

export type StationTrustReport = {
  id: number; station_id: string; report_category: string; reported_status: string;
  connector_types: string[]; description: string | null; evidence_url: string | null;
  review_status: string; created_at: string;
};

export type ChargingStop = {
  station_id: string;
  name: string;
  latitude: number;
  longitude: number;
  type: StationType;
  operator: string | null;
  connector_types: string[];
  connector_compatible: boolean | null; // null = unknown
  availability: StationAvailability;
  availability_as_of: string | null;
  source: StationSource;
  detour_km: number | null;
  estimated_charge_minutes: number | null; // swap time for swap stops
  soc_arrival_percent: number | null;
  soc_departure_percent: number | null;
  source_url?: string | null;
  warning?: string | null;
};

export type AdvisorOption = {
  type: AdvisorOptionType;
  station_id: string | null;
  feasible: boolean;
  reject_reason_code: string | null;
  reject_reason: string | null;
  detour_km: number;
  added_time_minutes: number;
  energy_kwh: number;
  energy_inr: number;
  wear_inr: number;
  time_inr: number;
  late_penalty_inr: number;
  total_inr: number;
  co2_g: number;
  stranding_risk: number | null; // probability 0-1
  warning?: string | null;
  trust_score?: number | null;
  trust_status?: string | null;
  trust_penalty_inr?: number;
};

export type EnergyAdvisor = {
  required: boolean;
  chosen: AdvisorOptionType | null;
  options: AdvisorOption[];
  assumptions_version: string;
};

export type Ledger = {
  energy_inr: number;
  wear_inr: number;
  time_inr: number;
  late_penalty_inr: number;
  total_inr: number;
  co2_g: number;
  assumptions_version: string;
};

export type RouteBlock = {
  distance_km: number;
  duration_minutes: number;
  geometry: { type: 'LineString'; coordinates: [number, number][] } | null;
  geometry_source: GeometrySource;
  distance_source: DistanceSource;
};

export type EnergyBlock = {
  estimated_kwh: number;
  start_soc_percent: number | null;
  arrival_soc_percent: number | null;
  reserve_soc_percent: number | null;
  reserve_satisfied: boolean | null;
};

export type BatteryLifeBlock = {
  relative_wear_score: number; // relative optimisation score, NOT % degradation
  wear_cost_inr: number | null;
  explanation: string;
  is_heuristic: true;
};

export type VehicleRanking = {
  vehicle_id: number;
  rank: number | null; // null when infeasible
  score: number | null; // suitability 0-100
  feasible: boolean;
  reason_codes: (ReasonCode | string)[];
  reasons: string[];
  total_inr: number | null;
  relative_wear_score: number | null;
  energy_kwh?: number | null;
  energy_inr?: number | null;
  wear_cost_inr?: number | null;
  time_inr?: number | null;
  late_penalty_inr?: number | null;
  duration_minutes?: number | null;
  start_soc_percent?: number | null;
  arrival_soc_percent?: number | null;
  reserve_soc_percent?: number | null;
  reserve_satisfied?: boolean | null;
  distance_km?: number | null;
  co2_g?: number | null;
  needs_energy_stop?: boolean;
  geometry?: RouteBlock['geometry'];
  geometry_source?: RouteBlock['geometry_source'] | null;
  distance_source?: RouteBlock['distance_source'] | null;
  charging_stops?: ChargingStop[];
  energy_advisor?: EnergyAdvisor | null;
  explanation?: string[];
};

export type HealthResponse = {
  status: 'ok';
  api_version: '1.0';
  capabilities: {
    auth: boolean;
    catalog: boolean;
    geocode: boolean;
    route_recommend: boolean;
    fleet_optimize: boolean;
    whatif: boolean;
    breakeven: boolean;
    osrm: boolean;
    regional_data?: boolean;
  };
  data: {
    stations_count: number;
    stations_last_ingested_at: string | null;
    catalog_count: number;
    catalog_last_ingested_at: string | null;
  };
  config_version: string;
};

export type User = {
  id: number;
  full_name: string;
  email: string;
  onboarding_completed: boolean;
  is_demo: boolean;
};

export type AuthResponse = {
  user: User;
  access_token: string;
  token_type: 'bearer';
};

export type Profile = {
  organization_name: string | null;
  phone: string | null;
  city: string | null;
  fleet_role: FleetRole | null;
  depot: LatLng | null;
  onboarding_completed: boolean;
};

export type ProfileUpdateRequest = {
  organization_name?: string | null;
  phone?: string | null;
  city?: string | null;
  fleet_role?: FleetRole | null;
  depot?: LatLng | null;
  onboarding_completed?: boolean;
};

export type Delivery = {
  id: number;
  destination: LatLng;
  payload_kg: number;
  priority: Priority;
  deadline_at: string | null;
  service_minutes: number;
  status: DeliveryStatus;
};

export type DeliveryCreateRequest = Omit<Delivery, 'id' | 'status'>;

export type GeocodeItem = {
  label: string;
  latitude: number;
  longitude: number;
  source: 'nominatim' | 'cache' | 'seed';
};

export type RouteRecommendRequest = {
  origin: LatLng;
  destination: LatLng;
  payload_kg: number | null;
  priority: Priority;
  deadline_at: string | null;
  reserve_soc_percent: number | null;
  vehicle_ids: number[] | null;
  objective: Objective;
  mode: RecommendMode;
  allow_charging_stops: boolean;
};

export type RouteComparison = {
  standard_vehicle_id: number | null;
  ever_vehicle_id: number | null;
  changed: boolean;
  delta_total_inr: number | null;
  delta_relative_wear: number | null;
  delta_minutes: number | null;
  explanations: string[];
};

export type RouteRecommendResponse = {
  optimization_id: number;
  status: ResultStatus;
  data_source: DataSource;
  recommended_vehicle_id: number | null;
  suitability_score: number | null;
  route: RouteBlock | null;
  energy: EnergyBlock | null;
  battery_life: BatteryLifeBlock | null;
  energy_advisor: EnergyAdvisor | null;
  ledger: Ledger | null;
  charging_stops: ChargingStop[];
  nearby_stations: (Station & { connector_compatible: boolean | null })[];
  vehicle_rankings: VehicleRanking[];
  explanation: string[];
  comparison: RouteComparison | null;
  warnings: string[];
};

export type OptimizeRequest = {
  depot: LatLng;
  delivery_ids: number[];
  mode: OptimizeMode;
  objective: Objective;
  reserve_soc_percent: number | null;
  allow_charging_stops: boolean;
  shift_start_at: string | null;
  max_solve_seconds: number | null;
};

export type RouteStop = {
  type: 'depot' | 'delivery' | 'charge' | 'swap';
  ref_id: string | null;
  latitude: number;
  longitude: number;
  eta_minutes: number;
  soc_arrival_percent: number | null;
  soc_departure_percent: number | null;
};

export type RouteResult = {
  vehicle_id: number;
  delivery_ids: number[];
  route: RouteBlock;
  energy: EnergyBlock;
  battery_life: BatteryLifeBlock;
  energy_advisor: EnergyAdvisor | null;
  ledger: Ledger;
  charging_stops: ChargingStop[];
  stops: RouteStop[];
  suitability_score: number | null;
  explanation: string[];
};

export type UnassignedDelivery = {
  delivery_id: number;
  reason_codes: (ReasonCode | string)[];
  reasons: string[];
};

export type FleetResult = {
  summary: {
    vehicles_used: number;
    deliveries_assigned: number;
    distance_km: number;
    energy_kwh: number;
    duration_minutes: number;
    relative_wear_score: number;
    total_inr: number;
    co2_g: number;
  };
  routes: RouteResult[];
  unassigned: UnassignedDelivery[];
};

export type FleetComparison = {
  delta_total_inr: number;
  delta_relative_wear: number;
  delta_minutes: number;
  changed_vehicle_ids: number[];
  explanations: string[];
  totals?: Record<string, {standard:number;evision:number;delta:number}>;
};

export type OptimizeResponse = {
  optimization_id: number;
  status: ResultStatus;
  data_source: DataSource;
  matrix_source: MatrixSource;
  results: {
    standard?: FleetResult;
    ever?: FleetResult;
  };
  comparison: FleetComparison | null;
  warnings: string[];
};

export type BreakevenResponse = {
  vehicle_id: number;
  km: number[];
  charge_inr_per_km: number[];
  swap_inr_per_km: number[];
  crossover_km: number | null;
  crossover_reason?: string | null;
  assumptions_version: string;
};

export type WhatIfMutation =
  | {
      type: 'set_vehicle';
      vehicle_id: number;
      current_soc_percent?: number;
      soh_percent?: number;
    }
  | { type: 'station_unavailable'; station_id: string }
  | {
      type: 'add_delivery';
      destination: LatLng;
      payload_kg: number;
      priority: Priority;
      deadline_at: string | null;
    }
  | { type: 'scale_payload'; factor: number };

export type WhatIfRequest = {
  base_optimization_id: number;
  mutations: WhatIfMutation[];
};

export type WhatIfDiff = {
  changed_vehicle_ids: number[];
  delta_total_inr: number;
  delta_minutes: number;
  notes: string[];
};

export type WhatIfResponse = (OptimizeResponse | RouteRecommendResponse) & {
  diff: WhatIfDiff;
};

export type FleetAnalytics = {
  total_vehicles: number;
  available_vehicles: number;
  average_soc_percent: number | null;
  average_soh_percent: number | null;
  energy_by_vehicle?: { vehicle_id: number; display_name: string; kwh: number }[];
  charge_vs_swap_share?: { charge_percent: number; swap_percent: number };
  inr_per_delivery?: number | null;
  co2_g?: number | null;
};

export type Scenario = {
  id: 'A' | 'B' | 'C' | 'D' | 'E';
  name: string;
  description: string;
  route_request: RouteRecommendRequest | null;
  optimize_request: OptimizeRequest | null;
  station_id: string | null;
  station_name: string | null;
  van_vehicle_id: number | null;
  vehicle_ids: number[] | null;
  charging_schedule_request: ChargingScheduleRequest | null;
};
export type DepotPreset = { label: string; latitude: number; longitude: number; is_preset?: boolean };
export type ScenariosResponse = { items: Scenario[]; depot_presets: DepotPreset[] };

export type AnalyticsFleetResponse = {
  as_of: string;
  data_source: DataSource;
  basis: { optimization_id: number; schedule_id: number } | null;
  fleet: { vehicles_total: number; vehicles_available: number; avg_soc_percent: number | null; avg_soh_percent: number | null; vehicles_below_reserve: number; soc_buckets: {label:string;count:number}[]; soh_buckets: {label:string;count:number}[] };
  energy: { total_kwh: number; total_km: number; kwh_per_km: number; kwh_per_delivery: number; co2_g: number; by_vehicle: {vehicle_id:number;display_name:string;km:number;kwh:number;kwh_per_km:number;deliveries:number;share_percent:number}[] };
  battery_utilization: { is_heuristic: boolean; by_vehicle: {vehicle_id:number;display_name:string;usable_kwh:number;kwh_used:number;usable_capacity_used_percent:number;soc_start_percent:number|null;soc_end_percent:number|null;soh_percent:number|null;route_dod_percent:number;relative_wear_score:number;wear_cost_inr:number|null;equivalent_cycles:number}[] };
  charging_efficiency: { energy_by_method:{depot_kwh:number|null;en_route_charge_kwh:number|null;swap_kwh:number|null};effective_inr_per_kwh:number|null;offpeak_share_percent:number|null;charger_utilization_percent:number|null;peak_kw:number|null;uncoordinated_peak_kw:number|null;cost_saved_inr:number|null;queue_minutes:number|null;charging_idle_minutes:number|null;definition:string };
  infrastructure: { stations:{station_id:string;name:string;type:string;vehicles_routed:number;kwh:number}[];depot:{peak_kw:number;limit_kw:number;utilization_percent:number} };
  warnings:string[]; vehicles_count:number; deliveries_count:number; available_vehicles:number; average_soc_percent:number|null; average_soh_percent:number|null; inr_per_delivery:number|null; assumptions_version:string;
};

export type ChargingScheduleRequest = {
  optimization_id:number|null; window_start_at:string; window_end_at:string; charger_count:number; charger_kw:number; site_power_limit_kw:number; target_soc_percent:number|null; slot_minutes:number; mode:'compare'|'uncoordinated'|'coordinated';
};
export type ChargingSession = { vehicle_id:number; charger_index:number; start_at:string; end_at:string; energy_kwh:number; start_soc_percent:number|null; end_soc_percent:number|null; cost_inr:number; co2_g:number; ready_by_at:string; met_deadline:boolean; queued_minutes:number };
export type ScheduleSummary = { total_kwh:number; total_cost_inr:number; effective_inr_per_kwh:number|null; peak_kw:number; peak_limit_kw:number; offpeak_share_percent:number; charger_utilization_percent:number; vehicles_ready_percent:number; total_queue_minutes:number; co2_g:number };
export type ChargingScheduleResponse = {
  schedule_id:number; status:'success'|'partial'; data_source:DataSource; assumptions_version:string;
  results: Record<string,{sessions:ChargingSession[];load_profile:{slot_start_at:string;total_kw:number;band:'offpeak'|'standard'|'peak';limit_kw:number}[];unscheduled:{vehicle_id:number;reason:string}[];summary:ScheduleSummary}>;
  comparison:{delta_cost_inr:number;delta_peak_kw:number;delta_offpeak_share_percent:number;peak_limit_exceeded_uncoordinated:boolean;explanations:string[]}|null; warnings:string[];
};
