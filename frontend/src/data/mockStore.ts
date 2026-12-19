// Stateful in-memory mock backend store so demo mode feels live and cohesive.
// Every response strictly follows api-contract.md v1.0.

import type {
  AdvisorOption,
  BreakevenResponse,
  Delivery,
  DeliveryCreateRequest,
  FleetAnalytics,
  FleetResult,
  GeocodeItem,
  OptimizeRequest,
  OptimizeResponse,
  Profile,
  ProfileUpdateRequest,
  RouteRecommendRequest,
  RouteRecommendResponse,
  RouteResult,
  Station,
  User,
  Vehicle,
  VehicleCreateRequest,
  VehicleRanking,
  VehicleUpdateRequest,
  WhatIfRequest,
  WhatIfResponse,
} from '@/types/api';
import { haversineKm } from '@/utils/geo';
import {
  fetchRealRoadRoute,
  orderStopsNearestRoad,
  type RoadRouteResult,
} from '@/services/osrmMockRouter';
import {
  DEMO_PLACES,
  DEMO_PROFILE,
  DEMO_USER,
  FIXTURE_BREAKEVEN,
  FIXTURE_CATALOG,
  FIXTURE_DELIVERIES,
  FIXTURE_STATIONS,
  FIXTURE_VEHICLES,
} from './fixtures';

const clone = <T,>(v: T): T => JSON.parse(JSON.stringify(v)) as T;

let userState: User = clone(DEMO_USER);
let profileState: Profile = clone(DEMO_PROFILE);
let vehiclesState: Vehicle[] = clone(FIXTURE_VEHICLES);
let stationsState: Station[] = clone(FIXTURE_STATIONS);
let deliveriesState: Delivery[] = clone(FIXTURE_DELIVERIES);
let nextVehicleId = Math.max(...vehiclesState.map((v) => v.id)) + 1;
let nextDeliveryId = Math.max(...deliveriesState.map((d) => d.id)) + 1;
let nextOptId = 300;
const optimizationsMap = new Map<number, OptimizeResponse | RouteRecommendResponse>();
const routeAlternativesMap = new Map<number, RoadRouteResult[]>();

export const mockStore = {
  resetDemo(): void {
    userState = clone(DEMO_USER);
    profileState = clone(DEMO_PROFILE);
    vehiclesState = clone(FIXTURE_VEHICLES);
    stationsState = clone(FIXTURE_STATIONS);
    deliveriesState = clone(FIXTURE_DELIVERIES);
    nextVehicleId = Math.max(...vehiclesState.map((v) => v.id)) + 1;
    nextDeliveryId = Math.max(...deliveriesState.map((d) => d.id)) + 1;
    optimizationsMap.clear();
    routeAlternativesMap.clear();
  },

  getUser(): User {
    return clone(userState);
  },

  login(email: string, password: string): { user: User; token: string } | null {
    const normalized = email.trim().toLowerCase();
    if (normalized === 'demo@ever.app' && password === 'demo1234') {
      userState = clone(DEMO_USER);
      return { user: clone(userState), token: 'demo-jwt-ever-user-1' };
    }
    if (normalized === userState.email.toLowerCase() && password.length >= 6) {
      return { user: clone(userState), token: `demo-jwt-ever-user-${userState.id}` };
    }
    return null;
  },

  register(fullName: string, email: string): { user: User; token: string } {
    userState = {
      id: Date.now() % 100000,
      full_name: fullName.trim(),
      email: email.trim().toLowerCase(),
      onboarding_completed: false,
      is_demo: true,
    };
    profileState = {
      organization_name: null,
      phone: null,
      city: null,
      fleet_role: null,
      depot: null,
      onboarding_completed: false,
    };
    return { user: clone(userState), token: `demo-jwt-ever-user-${userState.id}` };
  },

  getProfile(): Profile {
    return clone(profileState);
  },

  updateProfile(patch: ProfileUpdateRequest): Profile {
    profileState = {
      ...profileState,
      ...patch,
      onboarding_completed:
        patch.onboarding_completed ?? profileState.onboarding_completed,
    };
    if (patch.onboarding_completed !== undefined) {
      userState = {
        ...userState,
        onboarding_completed: patch.onboarding_completed,
      };
    }
    return clone(profileState);
  },

  getVehicles(): Vehicle[] {
    return clone(vehiclesState);
  },

  addVehicle(body: VehicleCreateRequest): Vehicle {
    const created: Vehicle = {
      ...clone(body),
      id: nextVehicleId++,
    };
    vehiclesState.push(created);
    return clone(created);
  },

  updateVehicle(id: number, patch: VehicleUpdateRequest): Vehicle | null {
    const idx = vehiclesState.findIndex((v) => v.id === id);
    if (idx === -1) return null;
    vehiclesState[idx] = { ...vehiclesState[idx], ...clone(patch), id };
    return clone(vehiclesState[idx]);
  },

  deleteVehicle(id: number): { ok: boolean; conflict?: boolean } {
    const idx = vehiclesState.findIndex((v) => v.id === id);
    if (idx === -1) return { ok: false };
    // Simulate 409 conflict only if user tries to delete the last remaining vehicle when assigned
    const hasAssigned = deliveriesState.some((d) => d.status === 'assigned');
    if (hasAssigned && id === 3) {
      return { ok: false, conflict: true };
    }
    vehiclesState.splice(idx, 1);
    return { ok: true };
  },

  getCatalog(q?: string, category?: string, manufacturer?: string) {
    let items = clone(FIXTURE_CATALOG);
    if (q) {
      const needle = q.toLowerCase();
      items = items.filter(
        (c) =>
          c.model.toLowerCase().includes(needle) ||
          c.manufacturer.toLowerCase().includes(needle) ||
          (c.variant ?? '').toLowerCase().includes(needle),
      );
    }
    if (category) items = items.filter((c) => c.category === category);
    if (manufacturer) {
      items = items.filter(
        (c) => c.manufacturer.toLowerCase() === manufacturer.toLowerCase(),
      );
    }
    return { items, count: items.length };
  },

  getStations(params?: {
    type?: string;
    connector?: string;
    min_confidence?: string;
  }): Station[] {
    let items = clone(stationsState);
    if (params?.type) items = items.filter((s) => s.type === params.type);
    if (params?.connector) {
      items = items.filter((s) => s.connector_types.includes(params.connector!));
    }
    if (params?.min_confidence === 'high') {
      items = items.filter((s) => s.data_confidence === 'high');
    } else if (params?.min_confidence === 'medium') {
      items = items.filter(
        (s) => s.data_confidence === 'high' || s.data_confidence === 'medium',
      );
    }
    return items;
  },

  overrideStation(
    id: string,
    availability: Station['availability'],
  ): Station | null {
    const idx = stationsState.findIndex((s) => s.id === id);
    if (idx === -1) return null;
    stationsState[idx] = {
      ...stationsState[idx],
      availability,
      availability_as_of: new Date().toISOString(),
      overridden: true,
    };
    return clone(stationsState[idx]);
  },

  getDeliveries(): Delivery[] {
    return clone(deliveriesState);
  },

  addDelivery(body: DeliveryCreateRequest): Delivery {
    const created: Delivery = {
      ...clone(body),
      id: nextDeliveryId++,
      status: 'pending',
    };
    deliveriesState.push(created);
    return clone(created);
  },

  deleteDelivery(id: number): boolean {
    const idx = deliveriesState.findIndex((d) => d.id === id);
    if (idx === -1) return false;
    deliveriesState.splice(idx, 1);
    return true;
  },

  geocode(q: string): GeocodeItem[] {
    const needle = q.trim().toLowerCase();
    if (!needle) return clone(DEMO_PLACES.slice(0, 6));
    const matches = DEMO_PLACES.filter((p) =>
      p.label.toLowerCase().includes(needle),
    );
    return clone(matches.length > 0 ? matches : DEMO_PLACES.slice(0, 4));
  },

  async recommendRoute(req: RouteRecommendRequest): Promise<RouteRecommendResponse> {
    const base = await fetchRealRoadRoute(
      [req.origin, req.destination],
      req.objective ?? 'balanced',
      true,
    );
    const resp = buildMockRecommendation(
      req,
      vehiclesState,
      stationsState,
      base.primary,
      base.alternatives,
    );
    if (resp.charging_stops.length > 0 && resp.route) {
      const stop = resp.charging_stops[0];
      const routed = await fetchRealRoadRoute(
        [
          req.origin,
          { latitude: stop.latitude, longitude: stop.longitude },
          req.destination,
        ],
        req.objective ?? 'balanced',
        false,
      );
      resp.route = {
        distance_km: routed.primary.distanceKm,
        duration_minutes: Math.max(
          resp.route.duration_minutes,
          Math.round(
            routed.primary.durationMinutes +
              (stop.estimated_charge_minutes ?? 0),
          ),
        ),
        geometry: {
          type: 'LineString',
          coordinates: routed.primary.coordinates,
        },
        geometry_source: routed.primary.geometrySource,
        distance_source: routed.primary.distanceSource,
      };
      if (routed.primary.geometrySource === 'straight_line') {
        resp.warnings = [
          ...resp.warnings.filter((w) => !w.includes('Road routing')),
          'Road routing unreachable — showing straight-line fallback estimate.',
        ];
      }
      routeAlternativesMap.set(resp.optimization_id, []);
      optimizationsMap.set(resp.optimization_id, clone(resp));
    }
    return resp;
  },

  getRouteAlternatives(optimizationId: number): RoadRouteResult[] {
    return clone(routeAlternativesMap.get(optimizationId) ?? []);
  },

  async optimizeFleet(req: OptimizeRequest): Promise<OptimizeResponse> {
    const resp = buildMockOptimize(
      req,
      vehiclesState,
      deliveriesState,
      stationsState,
    );
    return hydrateOptimizeWithRealRoads(resp, req, deliveriesState);
  },

  getOptimization(id: number): OptimizeResponse | RouteRecommendResponse | null {
    const found = optimizationsMap.get(id);
    return found ? clone(found) : null;
  },

  getBreakeven(vehicleId: number, kmMin = 40, kmMax = 200): BreakevenResponse {
    const v = vehiclesState.find((x) => x.id === vehicleId) ?? vehiclesState[0];
    const base = FIXTURE_BREAKEVEN;
    const isHeavy = v?.category === 'four_wheeler';
    const sohFactor = v?.soh_percent ? Math.max(0.85, 1.15 - v.soh_percent / 300) : 1;
    const mult = (isHeavy ? 1.48 : 1.0) * sohFactor;
    const filteredKm: number[] = [];
    const chargeArr: number[] = [];
    const swapArr: number[] = [];
    let crossover: number | null = null;

    for (let i = 0; i < base.km.length; i++) {
      const kmVal = base.km[i];
      if (kmVal < kmMin || kmVal > kmMax) continue;
      filteredKm.push(kmVal);
      const c = Number((base.charge_inr_per_km[i] * mult).toFixed(3));
      const s = Number(
        (base.swap_inr_per_km[i] * (isHeavy ? 1.75 : 1.0) * (1.02)).toFixed(3),
      );
      chargeArr.push(c);
      swapArr.push(s);
      if (crossover === null && i > 0 && chargeArr.length > 1) {
        const prevDiff = chargeArr[chargeArr.length - 2] - swapArr[swapArr.length - 2];
        const currDiff = c - s;
        if (prevDiff <= 0 && currDiff > 0) {
          crossover = kmVal;
        }
      }
    }

    return {
      vehicle_id: v?.id ?? vehicleId,
      km: filteredKm.length ? filteredKm : base.km,
      charge_inr_per_km: chargeArr.length ? chargeArr : base.charge_inr_per_km,
      swap_inr_per_km: swapArr.length ? swapArr : base.swap_inr_per_km,
      crossover_km: crossover ?? (isHeavy ? 88.0 : base.crossover_km),
      assumptions_version: 'demo-0.1',
    };
  },

  async runWhatIf(req: WhatIfRequest): Promise<WhatIfResponse> {
    const tempVehicles = clone(vehiclesState);
    const tempStations = clone(stationsState);
    const tempDeliveries = clone(deliveriesState);
    const notes: string[] = [];
    let payloadScale = 1;

    for (const m of req.mutations) {
      if (m.type === 'set_vehicle') {
        const target = tempVehicles.find((v) => v.id === m.vehicle_id);
        if (target) {
          if (m.current_soc_percent !== undefined) {
            target.current_soc_percent = m.current_soc_percent;
          }
          if (m.soh_percent !== undefined) {
            target.soh_percent = m.soh_percent;
          }
          notes.push(
            `Updated ${target.display_name} to SoC ${target.current_soc_percent}% / SoH ${target.soh_percent ?? 'Unknown'}% (simulated copy).`,
          );
        }
      } else if (m.type === 'station_unavailable') {
        const st = tempStations.find((s) => s.id === m.station_id);
        if (st) {
          st.availability = 'unavailable';
          notes.push(`Marked ${st.name} unavailable in simulated copy.`);
        }
      } else if (m.type === 'scale_payload') {
        payloadScale = m.factor;
        for (const d of tempDeliveries) {
          d.payload_kg = Math.round(d.payload_kg * m.factor);
        }
        notes.push(`Scaled payloads by ${m.factor.toFixed(2)}× in simulated copy.`);
      } else if (m.type === 'add_delivery') {
        tempDeliveries.push({
          id: 900 + tempDeliveries.length,
          destination: m.destination,
          payload_kg: m.payload_kg,
          priority: m.priority,
          deadline_at: m.deadline_at,
          service_minutes: 8,
          status: 'pending',
        });
        notes.push(
          `Added simulated ${m.priority} delivery (${m.payload_kg} kg) to ${m.destination.label ?? 'custom location'}.`,
        );
      }
    }

    const base = optimizationsMap.get(req.base_optimization_id);
    if (base && 'vehicle_rankings' in base) {
      const simReq: RouteRecommendRequest = {
        origin: profileState.depot ?? DEMO_PLACES[0],
        destination: DEMO_PLACES[3],
        payload_kg: Math.round(65 * payloadScale),
        priority: 'high',
        deadline_at: null,
        reserve_soc_percent: 15,
        vehicle_ids: null,
        objective: 'balanced',
        mode: 'compare',
        allow_charging_stops: true,
      };
      const simRoad = await fetchRealRoadRoute(
        [simReq.origin, simReq.destination],
        simReq.objective ?? 'balanced',
        true,
      );
      const sim = buildMockRecommendation(
        simReq,
        tempVehicles,
        tempStations,
        simRoad.primary,
        simRoad.alternatives,
      );
      const baseInr = base.ledger?.total_inr ?? 0;
      const simInr = sim.ledger?.total_inr ?? 0;
      const baseMin = base.route?.duration_minutes ?? 0;
      const simMin = sim.route?.duration_minutes ?? 0;
      const changedIds: number[] = [];
      if (base.recommended_vehicle_id !== sim.recommended_vehicle_id) {
        if (base.recommended_vehicle_id) changedIds.push(base.recommended_vehicle_id);
        if (sim.recommended_vehicle_id) changedIds.push(sim.recommended_vehicle_id);
      }
      return {
        ...sim,
        diff: {
          changed_vehicle_ids: changedIds,
          delta_total_inr: Number((simInr - baseInr).toFixed(2)),
          delta_minutes: Number((simMin - baseMin).toFixed(1)),
          notes:
            notes.length > 0
              ? notes
              : ['Simulated run completed without modifying live fleet data.'],
        },
      };
    }

    const simOptReq: OptimizeRequest = {
      depot: profileState.depot ?? DEMO_PLACES[0],
      delivery_ids: tempDeliveries.map((d) => d.id),
      mode: 'compare',
      objective: 'balanced',
      reserve_soc_percent: 15,
      allow_charging_stops: true,
      shift_start_at: null,
      max_solve_seconds: 8,
    };
    const simOpt = await hydrateOptimizeWithRealRoads(
      buildMockOptimize(
        simOptReq,
        tempVehicles,
        tempDeliveries,
        tempStations,
      ),
      simOptReq,
      tempDeliveries,
    );

    const baseOpt = base && 'results' in base ? base : null;
    const baseInr = baseOpt?.results.ever?.summary.total_inr ?? 0;
    const simInr = simOpt.results.ever?.summary.total_inr ?? 0;
    const baseMin = baseOpt?.results.ever?.summary.duration_minutes ?? 0;
    const simMin = simOpt.results.ever?.summary.duration_minutes ?? 0;

    return {
      ...simOpt,
      diff: {
        changed_vehicle_ids: simOpt.comparison?.changed_vehicle_ids ?? [],
        delta_total_inr: Number((simInr - baseInr).toFixed(2)),
        delta_minutes: Number((simMin - baseMin).toFixed(1)),
        notes:
          notes.length > 0
            ? notes
            : ['Simulated run completed without modifying live fleet data.'],
      },
    };
  },

  getAnalytics(): FleetAnalytics {
    const total = vehiclesState.length;
    const available = vehiclesState.filter((v) => v.availability === 'available').length;
    const avgSoc =
      total > 0
        ? vehiclesState.reduce((acc, v) => acc + v.current_soc_percent, 0) / total
        : null;
    const sohVehicles = vehiclesState.filter((v) => v.soh_percent !== null);
    const avgSoh =
      sohVehicles.length > 0
        ? sohVehicles.reduce((acc, v) => acc + (v.soh_percent ?? 0), 0) /
          sohVehicles.length
        : null;
    return {
      total_vehicles: total,
      available_vehicles: available,
      average_soc_percent: avgSoc !== null ? Number(avgSoc.toFixed(1)) : null,
      average_soh_percent: avgSoh !== null ? Number(avgSoh.toFixed(1)) : null,
      energy_by_vehicle: vehiclesState.map((v) => ({
        vehicle_id: v.id,
        display_name: v.display_name,
        kwh: Number(((v.battery_capacity_kwh * v.current_soc_percent) / 100).toFixed(2)),
      })),
      charge_vs_swap_share: { charge_percent: 62, swap_percent: 38 },
      inr_per_delivery: 42.8,
      co2_g: 910,
    };
  },
};

function interpolateRoute(
  origin: { latitude: number; longitude: number },
  destination: { latitude: number; longitude: number },
  waypoint?: { latitude: number; longitude: number },
): [number, number][] {
  // Returns GeoJSON [lon, lat] coordinates
  const mid1 = waypoint
    ? [waypoint.longitude, waypoint.latitude] as [number, number]
    : [
        origin.longitude + (destination.longitude - origin.longitude) * 0.35 + 0.0025,
        origin.latitude + (destination.latitude - origin.latitude) * 0.32 - 0.0012,
      ] as [number, number];
  const mid2 = [
    origin.longitude + (destination.longitude - origin.longitude) * 0.68 - 0.0018,
    origin.latitude + (destination.latitude - origin.latitude) * 0.72 + 0.0016,
  ] as [number, number];
  return [
    [origin.longitude, origin.latitude],
    mid1,
    mid2,
    [destination.longitude, destination.latitude],
  ];
}

function buildMockRecommendation(
  req: RouteRecommendRequest,
  vehicles: Vehicle[],
  stations: Station[],
  roadRoute?: RoadRouteResult,
  alternativeRoutes: RoadRouteResult[] = [],
): RouteRecommendResponse {
  const payload = req.payload_kg ?? 0;
  const reserve = req.reserve_soc_percent ?? 15;
  const airKm = haversineKm(req.origin, req.destination);
  const distanceKm = roadRoute
    ? Number(Math.max(0.5, roadRoute.distanceKm).toFixed(2))
    : Number(Math.max(2.4, airKm * 1.32).toFixed(1));
  const pool =
    req.vehicle_ids && req.vehicle_ids.length > 0
      ? vehicles.filter((v) => req.vehicle_ids!.includes(v.id))
      : vehicles;

  const swapStation =
    stations.find((s) => s.type === 'swap' && s.availability !== 'unavailable') ??
    stations[0];
  const chargerStation =
    stations.find(
      (s) =>
        s.type === 'charger' &&
        s.availability !== 'unavailable' &&
        s.connector_types.includes('ccs2'),
    ) ?? stations.find((s) => s.type === 'charger' && s.availability !== 'unavailable');

  type Eval = {
    v: Vehicle;
    feasible: boolean;
    reasonCodes: string[];
    reasons: string[];
    energyKwh: number;
    arrivalSoc: number;
    wearScore: number;
    totalInr: number;
    durationMin: number;
    needsStop: boolean;
    stopType: 'charge' | 'swap' | null;
    score: number;
  };

  const evals: Eval[] = pool.map((v) => {
    const reasonCodes: string[] = [];
    const reasons: string[] = [];
    const consumption = v.consumption_kwh_per_km ?? (v.category === 'four_wheeler' ? 0.19 : 0.055);
    const loadFactor = 1 + Math.min(0.28, (payload / Math.max(1, v.payload_capacity_kg)) * 0.22);
    const energyKwh = Number((distanceKm * consumption * loadFactor).toFixed(2));
    const usableKwh = v.battery_capacity_kwh * ((v.soh_percent ?? 90) / 100);
    const socDrop = (energyKwh / Math.max(0.5, usableKwh)) * 100;
    const rawArrival = Number((v.current_soc_percent - socDrop).toFixed(1));

    if (v.availability !== 'available') {
      reasonCodes.push('VEHICLE_UNAVAILABLE');
      reasons.push(`Vehicle status is ${v.availability.replace('_', ' ')}`);
    }
    if (payload > v.payload_capacity_kg) {
      reasonCodes.push('PAYLOAD_TOO_HEAVY');
      reasons.push(
        `Payload (${payload} kg) exceeds capacity (${v.payload_capacity_kg} kg)`,
      );
    }

    let needsStop = false;
    let stopType: 'charge' | 'swap' | null = null;
    if (rawArrival < reserve) {
      if (req.allow_charging_stops && (v.swap_compatible ? swapStation : chargerStation)) {
        needsStop = true;
        stopType = v.swap_compatible ? 'swap' : 'charge';
      } else if (!req.allow_charging_stops) {
        reasonCodes.push('BELOW_RESERVE');
        reasons.push(
          `Arrival SoC (${Math.max(0, rawArrival).toFixed(0)}%) falls below ${reserve}% reserve with charging stops disabled`,
        );
      } else {
        reasonCodes.push('NO_COMPATIBLE_STATION');
        reasons.push('No available compatible charging or swap station along route');
      }
    }

    const avgSpeed = v.category === 'two_wheeler' ? 23 : 28;
    const baseDriveMin = roadRoute
      ? roadRoute.durationMinutes * (v.category === 'two_wheeler' ? 1.08 : 1.0)
      : (distanceKm / avgSpeed) * 60;
    const durationMin = Math.round(
      baseDriveMin +
        (needsStop ? (stopType === 'swap' ? 5 : 22) : 0) +
        (req.priority === 'urgent' ? -2 : 0),
    );
    const sohPenalty = v.soh_percent ? (100 - v.soh_percent) * 0.08 : 1.0;
    const wearBase =
      (v.category === 'four_wheeler' ? 2.1 : 1.2) *
      (1 + distanceKm / 28) *
      (1 + sohPenalty * 0.14);
    const wearScore = Number(wearBase.toFixed(2));
    const energyInr = Math.round(energyKwh * 8 + (stopType === 'swap' ? 32 : 0));
    const wearInr = Math.round(wearScore * 8.2);
    const timeInr = Math.round(durationMin * 2.0);
    const totalInr = energyInr + wearInr + timeInr;

    const feasible = reasonCodes.length === 0;
    let score = 0;
    if (feasible) {
      const payloadFit =
        payload === 0
          ? v.category === 'two_wheeler'
            ? 88
            : 72
          : Math.max(
              38,
              100 - Math.abs(payload / v.payload_capacity_kg - 0.6) * 85,
            );
      const batteryMargin = Math.min(100, Math.max(20, (rawArrival - reserve) * 1.4 + 45));
      const efficiency = v.category === 'two_wheeler' ? 92 : 68;
      const wearComponent = Math.max(25, 100 - wearScore * 16);
      const objBonus =
        req.objective === 'battery_wear'
          ? wearComponent * 0.2
          : req.objective === 'energy'
            ? efficiency * 0.2
            : req.objective === 'time'
              ? (100 - Math.min(70, durationMin)) * 0.2
              : 0;
      score = Number(
        Math.min(
          98,
          Math.max(
            42,
            0.25 * batteryMargin +
              0.25 * payloadFit +
              0.25 * efficiency +
              0.15 * wearComponent +
              0.1 * (v.swap_compatible ? 92 : 80) +
              objBonus * 0.18,
          ),
        ).toFixed(1),
      );
      reasons.push(`Payload fits (${payload} / ${v.payload_capacity_kg} kg)`);
      reasons.push(
        needsStop
          ? `Includes ${stopType === 'swap' ? 'battery swap' : 'charging'} stop to preserve ${reserve}% reserve`
          : `Reserve respected on arrival (${Math.max(0, rawArrival).toFixed(0)}% ≥ ${reserve}%)`,
      );
      if ((v.soh_percent ?? 100) >= 90) {
        reasons.push(`Strong battery health (${v.soh_percent}% SoH, prototype estimate)`);
      }
    }

    return {
      v,
      feasible,
      reasonCodes,
      reasons,
      energyKwh,
      arrivalSoc: needsStop ? Math.max(reserve + 32, 58) : Math.max(0, rawArrival),
      wearScore,
      totalInr,
      durationMin: Math.max(8, durationMin),
      needsStop,
      stopType,
      score,
    };
  });

  const feasibleSorted = evals
    .filter((e) => e.feasible)
    .sort((a, b) => {
      if (req.objective === 'battery_wear') return a.wearScore - b.wearScore;
      if (req.objective === 'energy') return a.energyKwh - b.energyKwh;
      if (req.objective === 'time') return a.durationMin - b.durationMin;
      return b.score - a.score;
    });

  const infeasible = evals.filter((e) => !e.feasible);

  const rankings: VehicleRanking[] = [
    ...feasibleSorted.map((e, i) => ({
      vehicle_id: e.v.id,
      rank: i + 1,
      score: e.score,
      feasible: true,
      reason_codes: e.reasonCodes,
      reasons: e.reasons,
      total_inr: e.totalInr,
      relative_wear_score: e.wearScore,
    })),
    ...infeasible.map((e) => ({
      vehicle_id: e.v.id,
      rank: null,
      score: null,
      feasible: false,
      reason_codes: e.reasonCodes,
      reasons: e.reasons,
      total_inr: null,
      relative_wear_score: null,
    })),
  ];

  const optId = nextOptId++;
  const winner = feasibleSorted[0] ?? null;

  const nearbyStations = stations.slice(0, 12).map((s) => {
    const compat = !winner
      ? null
      : s.type === 'swap'
        ? winner.v.swap_compatible
        : winner.v.connector_type
          ? s.connector_types.includes(winner.v.connector_type)
          : null;
    return { ...clone(s), connector_compatible: compat };
  });

  if (!winner) {
    const resp: RouteRecommendResponse = {
      optimization_id: optId,
      status: 'infeasible',
      data_source: 'demo',
      recommended_vehicle_id: null,
      suitability_score: null,
      route: null,
      energy: null,
      battery_life: null,
      energy_advisor: null,
      ledger: null,
      charging_stops: [],
      nearby_stations: nearbyStations,
      vehicle_rankings: rankings,
      explanation: [
        'No vehicle in the current fleet satisfies payload, availability, and battery reserve constraints for this trip.',
        'One-way trip evaluated from origin to destination.',
      ],
      comparison: null,
      warnings: [
        'Demo data: not produced by the live optimizer.',
        'Reduce payload, allow charging stops, or adjust vehicle availability/SoC.',
      ],
    };
    optimizationsMap.set(optId, resp);
    return clone(resp);
  }

  const chosenStopStation =
    winner.stopType === 'swap' ? swapStation : chargerStation;
  const activeChargingStops =
    winner.needsStop && chosenStopStation
      ? [
          {
            station_id: chosenStopStation.id,
            name: chosenStopStation.name,
            latitude: chosenStopStation.latitude,
            longitude: chosenStopStation.longitude,
            type: chosenStopStation.type,
            operator: chosenStopStation.operator,
            connector_types: chosenStopStation.connector_types,
            connector_compatible: true,
            availability: chosenStopStation.availability,
            availability_as_of: chosenStopStation.availability_as_of,
            source: chosenStopStation.source,
            detour_km: winner.stopType === 'swap' ? 0.9 : 1.4,
            estimated_charge_minutes: winner.stopType === 'swap' ? 4 : 22,
            soc_arrival_percent: Math.max(12, Math.round(reserve - 3)),
            soc_departure_percent: winner.stopType === 'swap' ? 92 : 76,
          },
        ]
      : [];

  const energyInr = Math.round(winner.energyKwh * 8 + (winner.stopType === 'swap' ? 32 : 0));
  const wearInr = Math.round(winner.wearScore * 8.2);
  const timeInr = Math.round(winner.durationMin * 2.0);
  const totalInr = energyInr + wearInr + timeInr;
  const co2G = Math.round(winner.energyKwh * 700);

  const advisorOptions: AdvisorOption[] = [
    {
      type: 'continue',
      station_id: null,
      feasible: !winner.needsStop,
      reject_reason_code: winner.needsStop ? 'BELOW_RESERVE' : null,
      reject_reason: winner.needsStop
        ? `Estimated arrival SoC drops below ${reserve}% reserve`
        : null,
      detour_km: 0,
      added_time_minutes: 0,
      energy_kwh: winner.energyKwh,
      energy_inr: Math.round(winner.energyKwh * 8),
      wear_inr: wearInr,
      time_inr: timeInr,
      late_penalty_inr: 0,
      total_inr: Math.round(winner.energyKwh * 8) + wearInr + timeInr,
      co2_g: co2G,
      stranding_risk: winner.needsStop ? 0.42 : 0.02,
    },
    {
      type: 'charge',
      station_id: chargerStation?.id ?? null,
      feasible: Boolean(chargerStation && !winner.v.swap_compatible),
      reject_reason_code: winner.v.swap_compatible
        ? 'CONNECTOR_INCOMPATIBLE'
        : !chargerStation
          ? 'NO_COMPATIBLE_STATION'
          : null,
      reject_reason: winner.v.swap_compatible
        ? 'Swappable pack fleet uses swap cabinets for faster turn-around'
        : !chargerStation
          ? 'No compatible charger found'
          : null,
      detour_km: 1.4,
      added_time_minutes: 22,
      energy_kwh: Number((winner.energyKwh + 0.35).toFixed(2)),
      energy_inr: Math.round((winner.energyKwh + 0.35) * 9),
      wear_inr: Math.round(wearInr * 1.08),
      time_inr: timeInr + 44,
      late_penalty_inr: req.priority === 'urgent' ? 40 : 0,
      total_inr:
        Math.round((winner.energyKwh + 0.35) * 9) +
        Math.round(wearInr * 1.08) +
        timeInr +
        44 +
        (req.priority === 'urgent' ? 40 : 0),
      co2_g: Math.round((winner.energyKwh + 0.35) * 700),
      stranding_risk: 0.01,
    },
    {
      type: 'swap',
      station_id: swapStation?.id ?? null,
      feasible: Boolean(swapStation && winner.v.swap_compatible),
      reject_reason_code: !winner.v.swap_compatible
        ? 'CONNECTOR_INCOMPATIBLE'
        : !swapStation
          ? 'NO_COMPATIBLE_STATION'
          : null,
      reject_reason: !winner.v.swap_compatible
        ? `${winner.v.display_name} does not support battery swap`
        : !swapStation
          ? 'Swap station unavailable'
          : null,
      detour_km: 0.9,
      added_time_minutes: 4,
      energy_kwh: Number((winner.energyKwh + 0.15).toFixed(2)),
      energy_inr: Math.round(winner.energyKwh * 34),
      wear_inr: Math.round(wearInr * 0.72),
      time_inr: timeInr + 8,
      late_penalty_inr: 0,
      total_inr:
        Math.round(winner.energyKwh * 34) +
        Math.round(wearInr * 0.72) +
        timeInr +
        8,
      co2_g: Math.round((winner.energyKwh + 0.15) * 700),
      stranding_risk: 0.01,
    },
  ];

  const chosenAdvisorType: 'continue' | 'charge' | 'swap' = winner.needsStop
    ? winner.stopType ?? 'charge'
    : 'continue';

  // Standard baseline picks highest-capacity/closest older vehicle ignoring wear
  const standardCandidate =
    feasibleSorted.find((e) => e.v.id !== winner.v.id && (e.v.soh_percent ?? 100) < 88) ??
    feasibleSorted[Math.min(1, feasibleSorted.length - 1)] ??
    winner;

  const comparison =
    req.mode === 'compare'
      ? {
          standard_vehicle_id: standardCandidate.v.id,
          ever_vehicle_id: winner.v.id,
          changed: standardCandidate.v.id !== winner.v.id,
          delta_total_inr: Number((winner.totalInr - standardCandidate.totalInr).toFixed(2)),
          delta_relative_wear: Number(
            (winner.wearScore - standardCandidate.wearScore).toFixed(2),
          ),
          delta_minutes: Number(
            (winner.durationMin - standardCandidate.durationMin).toFixed(1),
          ),
          explanations:
            standardCandidate.v.id !== winner.v.id
              ? [
                  `Standard baseline picked ${standardCandidate.v.display_name} (${standardCandidate.v.soh_percent ?? 'Unknown'}% SoH), whereas EVer assigned ${winner.v.display_name} (${winner.v.soh_percent ?? 'Unknown'}% SoH) to balance energy and relative battery wear.`,
                  `Estimated route cost delta: ₹${(winner.totalInr - standardCandidate.totalInr).toFixed(0)} under prototype assumptions.`,
                ]
              : [
                  'Both Standard baseline and EVer selected the same vehicle for this payload and trip distance.',
                ],
        }
      : null;

  const resp: RouteRecommendResponse = {
    optimization_id: optId,
    status: 'success',
    data_source: 'demo',
    recommended_vehicle_id: winner.v.id,
    suitability_score: winner.score,
    route: {
      distance_km: distanceKm,
      duration_minutes: winner.durationMin,
      geometry: {
        type: 'LineString',
        coordinates:
          roadRoute && roadRoute.coordinates.length >= 2
            ? roadRoute.coordinates
            : interpolateRoute(
                req.origin,
                req.destination,
                activeChargingStops[0],
              ),
      },
      geometry_source: roadRoute ? roadRoute.geometrySource : 'straight_line',
      distance_source: roadRoute ? roadRoute.distanceSource : 'estimated',
    },
    energy: {
      estimated_kwh: winner.energyKwh,
      start_soc_percent: winner.v.current_soc_percent,
      arrival_soc_percent: winner.arrivalSoc,
      reserve_soc_percent: reserve,
      reserve_satisfied: true,
    },
    battery_life: {
      relative_wear_score: winner.wearScore,
      wear_cost_inr: wearInr,
      explanation:
        'Illustrative heuristic proxy balancing vehicle load, SoH, and trip distance. Relative wear score is not a measured degradation percentage.',
      is_heuristic: true,
    },
    energy_advisor: {
      required: winner.needsStop,
      chosen: chosenAdvisorType,
      options: advisorOptions,
      assumptions_version: 'demo-0.1',
    },
    ledger: {
      energy_inr: energyInr,
      wear_inr: wearInr,
      time_inr: timeInr,
      late_penalty_inr: 0,
      total_inr: totalInr,
      co2_g: co2G,
      assumptions_version: 'demo-0.1',
    },
    charging_stops: activeChargingStops,
    nearby_stations: nearbyStations,
    vehicle_rankings: rankings,
    explanation: [
      `Recommended ${winner.v.display_name} for ${payload} kg payload across ${distanceKm} km (one-way trip from origin to destination).`,
      ...(roadRoute && roadRoute.geometrySource !== 'straight_line'
        ? [
            `Selected best road route via ${roadRoute.geometrySource === 'cache' ? 'cached OSRM' : 'OSRM'}${roadRoute.summary ? ` (${roadRoute.summary})` : ''}${alternativeRoutes.length > 0 ? `; ${alternativeRoutes.length} alternative route(s) shown on map` : ''}.`,
          ]
        : ['Road routing unavailable — showing labelled straight-line estimate.']),
      `Chosen advisor action: ${chosenAdvisorType === 'continue' ? 'Continue without charging stop' : chosenAdvisorType === 'swap' ? 'Battery swap stop' : 'Plug-in charge stop'}.`,
    ],
    comparison,
    warnings: [
      'Demo data: illustrative output for UI development.',
      'One-way trip assumption: return leg is not included in single-route recommendation.',
      ...(!roadRoute || roadRoute.geometrySource === 'straight_line'
        ? ['Road routing unreachable — showing straight-line fallback estimate.']
        : []),
    ],
  };

  routeAlternativesMap.set(optId, alternativeRoutes);
  optimizationsMap.set(optId, resp);
  return clone(resp);
}

function buildMockOptimize(
  req: OptimizeRequest,
  vehicles: Vehicle[],
  allDeliveries: Delivery[],
  stations: Station[],
): OptimizeResponse {
  const selected = allDeliveries.filter((d) => req.delivery_ids.includes(d.id));
  const maxCap = Math.max(0, ...vehicles.map((v) => v.payload_capacity_kg));
  const unassigned = selected
    .filter((d) => d.payload_kg > maxCap)
    .map((d) => ({
      delivery_id: d.id,
      reason_codes: ['PAYLOAD_TOO_HEAVY'],
      reasons: [
        `Payload (${d.payload_kg} kg) exceeds largest vehicle capacity (${maxCap} kg).`,
      ],
    }));

  const assignable = selected.filter((d) => d.payload_kg <= maxCap);
  const swapStation =
    stations.find((s) => s.type === 'swap' && s.availability !== 'unavailable') ??
    null;
  const fallbackSwap = stations.find((s) => s.type === 'swap' && s.id === 'seed-006');
  const activeSwap =
    swapStation ??
    (stations.find((s) => s.type === 'charger' && s.availability !== 'unavailable') ??
      null);

  const vanStd = vehicles.find((v) => v.id === 5) ?? vehicles[vehicles.length - 1];
  const vanEv = vehicles.find((v) => v.id === 4) ?? vehicles[vehicles.length - 1];
  const cargoEv = vehicles.find((v) => v.id === 3) ?? vehicles[0];
  const scooterEv = vehicles.find((v) => v.id === 1) ?? vehicles[0];

  const makeRoute = (
    vehicle: Vehicle,
    delivs: Delivery[],
    includeSwap: boolean,
    wearScore: number,
  ): RouteResult => {
    const coords: [number, number][] = [[req.depot.longitude, req.depot.latitude]];
    const stops: RouteResult['stops'] = [
      {
        type: 'depot',
        ref_id: null,
        latitude: req.depot.latitude,
        longitude: req.depot.longitude,
        eta_minutes: 0,
        soc_arrival_percent: vehicle.current_soc_percent,
        soc_departure_percent: vehicle.current_soc_percent,
      },
    ];
    let eta = 0;
    let soc = vehicle.current_soc_percent;
    let totalDist = 0;
    let prev = req.depot;

    const chargingStops: RouteResult['charging_stops'] = [];

    delivs.forEach((d, idx) => {
      const legKm = Number((haversineKm(prev, d.destination) * 1.3).toFixed(2));
      totalDist += legKm;
      eta += Math.round((legKm / (vehicle.category === 'two_wheeler' ? 22 : 27)) * 60 + d.service_minutes);
      const drop = vehicle.category === 'two_wheeler' ? legKm * 1.35 : legKm * 0.9;
      soc = Math.max(18, Number((soc - drop).toFixed(1)));
      coords.push([d.destination.longitude, d.destination.latitude]);
      stops.push({
        type: 'delivery',
        ref_id: String(d.id),
        latitude: d.destination.latitude,
        longitude: d.destination.longitude,
        eta_minutes: eta,
        soc_arrival_percent: soc,
        soc_departure_percent: soc,
      });
      prev = d.destination;

      if (includeSwap && idx === 0 && activeSwap) {
        const stopLeg = Number((haversineKm(prev, activeSwap) * 1.3).toFixed(2));
        totalDist += stopLeg;
        eta += Math.round((stopLeg / 22) * 60 + (activeSwap.type === 'swap' ? 4 : 18));
        const depSoc = activeSwap.type === 'swap' ? 94 : 80;
        coords.push([activeSwap.longitude, activeSwap.latitude]);
        stops.push({
          type: activeSwap.type === 'swap' ? 'swap' : 'charge',
          ref_id: activeSwap.id,
          latitude: activeSwap.latitude,
          longitude: activeSwap.longitude,
          eta_minutes: eta,
          soc_arrival_percent: Math.max(16, soc - 2),
          soc_departure_percent: depSoc,
        });
        chargingStops.push({
          station_id: activeSwap.id,
          name: activeSwap.name,
          latitude: activeSwap.latitude,
          longitude: activeSwap.longitude,
          type: activeSwap.type,
          operator: activeSwap.operator,
          connector_types: activeSwap.connector_types,
          connector_compatible: true,
          availability: activeSwap.availability,
          availability_as_of: activeSwap.availability_as_of,
          source: activeSwap.source,
          detour_km: 1.1,
          estimated_charge_minutes: activeSwap.type === 'swap' ? 4 : 18,
          soc_arrival_percent: Math.max(16, soc - 2),
          soc_departure_percent: depSoc,
        });
        soc = depSoc;
        prev = {
          latitude: activeSwap.latitude,
          longitude: activeSwap.longitude,
          label: activeSwap.name,
        };
      }
    });

    const retKm = Number((haversineKm(prev, req.depot) * 1.3).toFixed(2));
    totalDist = Number((totalDist + retKm).toFixed(2));
    eta += Math.round((retKm / 24) * 60);
    coords.push([req.depot.longitude, req.depot.latitude]);
    const finalSoc = Math.max(req.reserve_soc_percent ?? 15, Number((soc - retKm * 0.9).toFixed(1)));
    stops.push({
      type: 'depot',
      ref_id: null,
      latitude: req.depot.latitude,
      longitude: req.depot.longitude,
      eta_minutes: eta,
      soc_arrival_percent: finalSoc,
      soc_departure_percent: null,
    });

    const energyKwh = Number(
      (totalDist * (vehicle.consumption_kwh_per_km ?? 0.08)).toFixed(2),
    );
    const energyInr = Number((energyKwh * 8 + (includeSwap ? 24 : 0)).toFixed(2));
    const wearInr = Number((wearScore * 8.0).toFixed(2));
    const timeInr = Number((eta * 2.0).toFixed(2));
    const totalInr = Number((energyInr + wearInr + timeInr).toFixed(2));
    const co2G = Number((energyKwh * 700).toFixed(1));

    const advisor = includeSwap
      ? {
          required: true,
          chosen: (activeSwap?.type === 'swap' ? 'swap' : 'charge') as
            | 'swap'
            | 'charge',
          assumptions_version: 'demo-0.1',
          options: [
            {
              type: 'continue' as const,
              station_id: null,
              feasible: false,
              reject_reason_code: 'BELOW_RESERVE',
              reject_reason: 'Round-trip return leg dips near minimum reserve',
              detour_km: 0,
              added_time_minutes: 0,
              energy_kwh: energyKwh,
              energy_inr: Number((energyKwh * 8).toFixed(2)),
              wear_inr: Number((wearInr * 1.15).toFixed(2)),
              time_inr: timeInr,
              late_penalty_inr: 0,
              total_inr: Number((energyKwh * 8 + wearInr * 1.15 + timeInr).toFixed(2)),
              co2_g: co2G,
              stranding_risk: 0.28,
            },
            {
              type: 'charge' as const,
              station_id: 'seed-002',
              feasible: true,
              reject_reason_code: null,
              reject_reason: null,
              detour_km: 1.8,
              added_time_minutes: 18,
              energy_kwh: Number((energyKwh + 0.3).toFixed(2)),
              energy_inr: Number(((energyKwh + 0.3) * 8).toFixed(2)),
              wear_inr: Number((wearInr * 1.1).toFixed(2)),
              time_inr: Number((timeInr + 36).toFixed(2)),
              late_penalty_inr: 0,
              total_inr: Number(((energyKwh + 0.3) * 8 + wearInr * 1.1 + timeInr + 36).toFixed(2)),
              co2_g: Number(((energyKwh + 0.3) * 700).toFixed(1)),
              stranding_risk: 0.02,
            },
            {
              type: 'swap' as const,
              station_id: activeSwap?.id ?? fallbackSwap?.id ?? null,
              feasible: activeSwap?.type === 'swap',
              reject_reason_code:
                activeSwap?.type === 'swap' ? null : 'NO_COMPATIBLE_STATION',
              reject_reason:
                activeSwap?.type === 'swap'
                  ? null
                  : 'All swap cabinets were marked unavailable — rerouted to charger',
              detour_km: 1.1,
              added_time_minutes: 4,
              energy_kwh: energyKwh,
              energy_inr: energyInr,
              wear_inr: wearInr,
              time_inr: timeInr,
              late_penalty_inr: 0,
              total_inr: totalInr,
              co2_g: co2G,
              stranding_risk: 0.01,
            },
          ],
        }
      : null;

    return {
      vehicle_id: vehicle.id,
      delivery_ids: delivs.map((d) => d.id),
      route: {
        distance_km: totalDist,
        duration_minutes: eta,
        geometry: { type: 'LineString', coordinates: coords },
        geometry_source: 'straight_line',
        distance_source: 'estimated',
      },
      energy: {
        estimated_kwh: energyKwh,
        start_soc_percent: vehicle.current_soc_percent,
        arrival_soc_percent: finalSoc,
        reserve_soc_percent: req.reserve_soc_percent ?? 15,
        reserve_satisfied: true,
      },
      battery_life: {
        relative_wear_score: wearScore,
        wear_cost_inr: wearInr,
        explanation:
          'Relative wear score (heuristic, not measured degradation).',
        is_heuristic: true,
      },
      energy_advisor: advisor,
      ledger: {
        energy_inr: energyInr,
        wear_inr: wearInr,
        time_inr: timeInr,
        late_penalty_inr: 0,
        total_inr: totalInr,
        co2_g: co2G,
        assumptions_version: 'demo-0.1',
      },
      charging_stops: chargingStops,
      stops,
      suitability_score: null,
      explanation: [
        'Route starts and ends at depot; energy includes return leg.',
        ...(includeSwap && activeSwap
          ? [`Includes ${activeSwap.type === 'swap' ? 'battery swap' : 'charging'} stop at ${activeSwap.name}.`]
          : []),
      ],
    };
  };

  const sumFleet = (routes: RouteResult[]): FleetResult => ({
    summary: {
      vehicles_used: routes.length,
      deliveries_assigned: routes.reduce((a, r) => a + r.delivery_ids.length, 0),
      distance_km: Number(
        routes.reduce((a, r) => a + r.route.distance_km, 0).toFixed(2),
      ),
      energy_kwh: Number(
        routes.reduce((a, r) => a + r.energy.estimated_kwh, 0).toFixed(2),
      ),
      duration_minutes: Number(
        routes.reduce((a, r) => a + r.route.duration_minutes, 0).toFixed(1),
      ),
      relative_wear_score: Number(
        routes.reduce((a, r) => a + r.battery_life.relative_wear_score, 0).toFixed(2),
      ),
      total_inr: Number(
        routes.reduce((a, r) => a + r.ledger.total_inr, 0).toFixed(2),
      ),
      co2_g: Number(routes.reduce((a, r) => a + r.ledger.co2_g, 0).toFixed(1)),
    },
    routes,
    unassigned,
  });

  // Standard: single older van carries everything
  const stdRoutes = assignable.length > 0 ? [makeRoute(vanStd, assignable, false, 2.81)] : [];
  // EVer: splits light urban deliveries to scooter (with swap stop) + heavier to healthier EV-03 / EV-04
  const light = assignable.filter((d) => d.payload_kg <= 45);
  const medium = assignable.filter((d) => d.payload_kg > 45 && d.payload_kg <= 180);
  const heavy = assignable.filter((d) => d.payload_kg > 180);
  const evRoutes: RouteResult[] = [];
  if (light.length > 0) evRoutes.push(makeRoute(scooterEv, light, true, 0.72));
  if (medium.length > 0) evRoutes.push(makeRoute(cargoEv, medium, false, 0.94));
  if (heavy.length > 0) evRoutes.push(makeRoute(vanEv, heavy, false, 1.38));

  const standard = sumFleet(stdRoutes);
  const ever = sumFleet(evRoutes);
  const optId = nextOptId++;
  const status = unassigned.length > 0 ? 'partial' : 'success';
  const overriddenNames = stations
    .filter((s) => s.availability === 'unavailable')
    .map((s) => s.name);

  const resp: OptimizeResponse = {
    optimization_id: optId,
    status,
    data_source: 'demo',
    matrix_source: 'haversine',
    results: {
      ...(req.mode === 'standard' || req.mode === 'compare' ? { standard } : {}),
      ...(req.mode === 'ever' || req.mode === 'compare' ? { ever } : {}),
    },
    comparison:
      req.mode === 'compare'
        ? {
            delta_total_inr: Number(
              (ever.summary.total_inr - standard.summary.total_inr).toFixed(2),
            ),
            delta_relative_wear: Number(
              (
                ever.summary.relative_wear_score -
                standard.summary.relative_wear_score
              ).toFixed(2),
            ),
            delta_minutes: Number(
              (
                ever.summary.duration_minutes -
                standard.summary.duration_minutes
              ).toFixed(1),
            ),
            changed_vehicle_ids: Array.from(
              new Set([
                ...stdRoutes.map((r) => r.vehicle_id),
                ...evRoutes.map((r) => r.vehicle_id),
              ]),
            ),
            explanations: [
              `Standard assigned all feasible deliveries to ${vanStd.display_name} (${vanStd.soh_percent ?? 'Unknown'}% SoH).`,
              `EVer shifted lightweight drops to ${scooterEv.display_name}${activeSwap ? ` with a ${activeSwap.type} stop at ${activeSwap.name}` : ''} and matched heavier cargo to ${cargoEv.display_name} / ${vanEv.display_name}.`,
              ...(overriddenNames.length > 0
                ? [`Rerouted around unavailable station override(s): ${overriddenNames.join(', ')}.`]
                : []),
            ],
          }
        : null,
    warnings: [
      'Demo data: distance uses haversine × 1.3; routes are straight-line estimates.',
      ...(unassigned.length > 0
        ? [`${unassigned.length} delivery could not be assigned due to vehicle constraints.`]
        : []),
      ...(overriddenNames.length > 0
        ? [`Station availability override active for ${overriddenNames.length} station(s).`]
        : []),
    ],
  };

  optimizationsMap.set(optId, resp);
  return clone(resp);
}

async function hydrateOptimizeWithRealRoads(
  resp: OptimizeResponse,
  req: OptimizeRequest,
  allDeliveries: Delivery[],
): Promise<OptimizeResponse> {
  const deliveryServiceMin = new Map<string, number>();
  allDeliveries.forEach((d) => deliveryServiceMin.set(String(d.id), d.service_minutes));

  const hydrateRoute = async (routeRes: RouteResult): Promise<RouteResult> => {
    if (routeRes.stops.length < 2) return routeRes;

    const startStop = routeRes.stops[0];
    const endStop = routeRes.stops[routeRes.stops.length - 1];
    const middleStops = routeRes.stops.slice(1, -1);
    const orderedMiddle = orderStopsNearestRoad(startStop, middleStops);
    const orderedStops = [startStop, ...orderedMiddle, endStop];

    const road = await fetchRealRoadRoute(
      orderedStops.map((s) => ({ latitude: s.latitude, longitude: s.longitude })),
      req.objective ?? 'balanced',
      false,
    );

    const totalServiceMin = orderedMiddle.reduce((acc, s) => {
      if (s.type === 'delivery' && s.ref_id) {
        return acc + (deliveryServiceMin.get(s.ref_id) ?? 8);
      }
      if (s.type === 'swap') return acc + 4;
      if (s.type === 'charge') return acc + 18;
      return acc;
    }, 0);

    const totalDuration = Number(
      Math.max(routeRes.route.duration_minutes * 0.6, road.primary.durationMinutes + totalServiceMin).toFixed(1),
    );

    // Distribute ETAs proportionally across ordered stops
    const legAir: number[] = [];
    let airSum = 0;
    for (let i = 1; i < orderedStops.length; i++) {
      const d = Math.max(0.1, haversineKm(orderedStops[i - 1], orderedStops[i]));
      legAir.push(d);
      airSum += d;
    }

    let elapsed = 0;
    const updatedStops = orderedStops.map((s, idx) => {
      if (idx === 0) return { ...s, eta_minutes: 0 };
      const share = airSum > 0 ? legAir[idx - 1] / airSum : 1 / Math.max(1, legAir.length);
      elapsed += road.primary.durationMinutes * share;
      const service =
        idx < orderedStops.length - 1
          ? s.type === 'delivery' && s.ref_id
            ? (deliveryServiceMin.get(s.ref_id) ?? 8)
            : s.type === 'swap'
              ? 4
              : s.type === 'charge'
                ? 18
                : 0
          : 0;
      const eta = Math.round(elapsed + service);
      elapsed += service;
      return { ...s, eta_minutes: eta };
    });

    const isRoad = road.primary.geometrySource !== 'straight_line';
    return {
      ...routeRes,
      route: {
        distance_km: road.primary.distanceKm,
        duration_minutes: Math.max(1, Math.round(totalDuration)),
        geometry: {
          type: 'LineString',
          coordinates: road.primary.coordinates,
        },
        geometry_source: road.primary.geometrySource,
        distance_source: road.primary.distanceSource,
      },
      stops: updatedStops,
      explanation: isRoad
        ? [
            ...routeRes.explanation,
            `Road geometry fetched via ${road.primary.geometrySource === 'cache' ? 'cached OSRM' : 'OSRM'}${road.primary.summary ? ` (${road.primary.summary})` : ''}.`,
          ]
        : [
            ...routeRes.explanation,
            'Road routing unavailable — showing straight-line fallback estimate.',
          ],
    };
  };

  const recomputeSummary = (fleet: FleetResult): FleetResult => ({
    ...fleet,
    summary: {
      ...fleet.summary,
      distance_km: Number(
        fleet.routes.reduce((a, r) => a + r.route.distance_km, 0).toFixed(2),
      ),
      duration_minutes: Number(
        fleet.routes.reduce((a, r) => a + r.route.duration_minutes, 0).toFixed(1),
      ),
    },
  });

  const [stdRoutes, evRoutes] = await Promise.all([
    resp.results.standard
      ? Promise.all(resp.results.standard.routes.map(hydrateRoute))
      : Promise.resolve(null),
    resp.results.ever
      ? Promise.all(resp.results.ever.routes.map(hydrateRoute))
      : Promise.resolve(null),
  ]);

  const updatedResults: OptimizeResponse['results'] = {
    ...(resp.results.standard && stdRoutes
      ? { standard: recomputeSummary({ ...resp.results.standard, routes: stdRoutes }) }
      : {}),
    ...(resp.results.ever && evRoutes
      ? { ever: recomputeSummary({ ...resp.results.ever, routes: evRoutes }) }
      : {}),
  };

  const allRoutes = [
    ...(updatedResults.standard?.routes ?? []),
    ...(updatedResults.ever?.routes ?? []),
  ];
  const anyOsrm = allRoutes.some((r) => r.route.geometry_source === 'osrm');
  const anyCache = allRoutes.some((r) => r.route.geometry_source === 'cache');
  const anyFallback = allRoutes.some(
    (r) => r.route.geometry_source === 'straight_line' || r.route.geometry_source === 'none',
  );

  const matrixSource: OptimizeResponse['matrix_source'] = anyOsrm
    ? 'osrm'
    : anyCache
      ? 'cache'
      : 'haversine';

  const updatedComparison =
    resp.comparison && updatedResults.standard && updatedResults.ever
      ? {
          ...resp.comparison,
          delta_minutes: Number(
            (
              updatedResults.ever.summary.duration_minutes -
              updatedResults.standard.summary.duration_minutes
            ).toFixed(1),
          ),
        }
      : resp.comparison;

  const warnings = [
    ...resp.warnings.filter((w) => !w.includes('haversine')),
    ...(matrixSource === 'osrm' || matrixSource === 'cache'
      ? [
          `Demo data: fleet route geometries fetched from ${matrixSource === 'cache' ? 'cached OSRM' : 'OSRM'} real road network.`,
        ]
      : ['Demo data: road routing unreachable; distance uses haversine × 1.3 and straight-line fallback.']),
    ...(anyFallback && (anyOsrm || anyCache)
      ? ['One or more routes fell back to straight-line estimate due to routing timeout.']
      : []),
  ];

  const finalResp: OptimizeResponse = {
    ...resp,
    matrix_source: matrixSource,
    results: updatedResults,
    comparison: updatedComparison,
    warnings,
  };

  optimizationsMap.set(finalResp.optimization_id, clone(finalResp));
  return clone(finalResp);
}
