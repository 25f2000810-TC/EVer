// Copied exactly from contract/enums.json (contract_version: "1.0")

export const CONTRACT_VERSION = '1.0' as const;

export const VEHICLE_CATEGORY = ['two_wheeler', 'three_wheeler', 'four_wheeler'] as const;
export type VehicleCategory = (typeof VEHICLE_CATEGORY)[number];

export const VEHICLE_SUBTYPE = [
  'scooter',
  'motorcycle',
  'cargo_two_wheeler',
  'car',
  'van',
  'other',
] as const;
export type VehicleSubtype = (typeof VEHICLE_SUBTYPE)[number];

export const VEHICLE_AVAILABILITY = [
  'available',
  'in_use',
  'charging',
  'maintenance',
] as const;
export type VehicleAvailability = (typeof VEHICLE_AVAILABILITY)[number];

export const STATION_AVAILABILITY = [
  'available',
  'unavailable',
  'unknown',
] as const;
export type StationAvailability = (typeof STATION_AVAILABILITY)[number];

export const CHARGING_METHOD = ['plug_in', 'swap', 'other'] as const;
export type ChargingMethod = (typeof CHARGING_METHOD)[number];

export const STATION_TYPE = ['charger', 'swap'] as const;
export type StationType = (typeof STATION_TYPE)[number];

export const CONNECTOR_TYPE = [
  'type2',
  'ccs2',
  'chademo',
  'gbt',
  'bharat_ac001',
  'bharat_dc001',
  'leccs',
  'ac_15a_socket',
  'proprietary',
  'other',
  'unknown',
] as const;
export type ConnectorType = (typeof CONNECTOR_TYPE)[number];

export const PRIORITY = ['normal', 'high', 'urgent'] as const;
export type Priority = (typeof PRIORITY)[number];

export const OBJECTIVE = [
  'balanced',
  'distance',
  'time',
  'energy',
  'battery_wear',
] as const;
export type Objective = (typeof OBJECTIVE)[number];

export const OPTIMIZE_MODE = ['standard', 'ever', 'compare'] as const;
export type OptimizeMode = (typeof OPTIMIZE_MODE)[number];

export const RECOMMEND_MODE = ['ever', 'compare'] as const;
export type RecommendMode = (typeof RECOMMEND_MODE)[number];

export const RESULT_STATUS = ['success', 'partial', 'infeasible'] as const;
export type ResultStatus = (typeof RESULT_STATUS)[number];

export const DATA_SOURCE = ['live', 'cached', 'demo'] as const;
export type DataSource = (typeof DATA_SOURCE)[number];

export const DATA_QUALITY = ['verified', 'estimated', 'user_provided'] as const;
export type DataQuality = (typeof DATA_QUALITY)[number];

export const DATA_CONFIDENCE = ['high', 'medium', 'low'] as const;
export type DataConfidence = (typeof DATA_CONFIDENCE)[number];

export const STATION_SOURCE = [
  'ocm',
  'osm',
  'govt_dataset',
  'manual',
  'seed',
] as const;
export type StationSource = (typeof STATION_SOURCE)[number];

export const GEOMETRY_SOURCE = [
  'osrm',
  'cache',
  'straight_line',
  'none',
] as const;
export type GeometrySource = (typeof GEOMETRY_SOURCE)[number];

export const DISTANCE_SOURCE = ['osrm', 'cache', 'estimated'] as const;
export type DistanceSource = (typeof DISTANCE_SOURCE)[number];

export const MATRIX_SOURCE = ['osrm', 'cache', 'haversine'] as const;
export type MatrixSource = (typeof MATRIX_SOURCE)[number];

export const ADVISOR_OPTION_TYPE = ['continue', 'charge', 'swap'] as const;
export type AdvisorOptionType = (typeof ADVISOR_OPTION_TYPE)[number];

export const DELIVERY_STATUS = ['pending', 'assigned', 'done'] as const;
export type DeliveryStatus = (typeof DELIVERY_STATUS)[number];

export const FLEET_ROLE = [
  'owner',
  'fleet_manager',
  'dispatcher',
  'other',
] as const;
export type FleetRole = (typeof FLEET_ROLE)[number];

export const REASON_CODE = [
  'PAYLOAD_TOO_HEAVY',
  'NO_BATTERY_RANGE',
  'DEADLINE_MISSED',
  'NO_COMPATIBLE_STATION',
  'VEHICLE_UNAVAILABLE',
  'CONNECTOR_INCOMPATIBLE',
  'BELOW_RESERVE',
  'STRANDING_RISK_TOO_HIGH',
] as const;
export type ReasonCode = (typeof REASON_CODE)[number];

export const ERROR_CODE = [
  'UNAUTHENTICATED',
  'FORBIDDEN',
  'NOT_FOUND',
  'CONFLICT',
  'VALIDATION_ERROR',
  'RATE_LIMITED',
  'UPSTREAM_UNAVAILABLE',
  'INTERNAL',
] as const;
export type ErrorCode = (typeof ERROR_CODE)[number];
