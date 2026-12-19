import { useEffect, useMemo, useRef, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';
import {
  AlertTriangle,
  FlaskConical,
  Loader2,
  Plus,
  RotateCcw,
  Route as RouteIcon,
} from 'lucide-react';
import type {
  LatLng,
  Station,
  Vehicle,
  VehicleCreateRequest,
  RouteRecommendRequest,
  Scenario,
  DepotPreset,
  CatalogVehicle,
} from '@/types/api';
import {
  OBJECTIVE,
  PRIORITY,
  RECOMMEND_MODE,
  type Objective,
  type Priority,
  type RecommendMode,
} from '@/types/enums';
import { useApp } from '@/app/providers';
import { DEMO_PLACES } from '@/data/fixtures';
import { vehicleService } from '@/services/vehicleService';
import { stationService } from '@/services/stationService';
import { optimizationService } from '@/services/optimizationService';
import { advisorService } from '@/services/advisorService';
import { ApiError } from '@/services/apiClient';
import {
  fmtCo2,
  fmtDuration,
  fmtInr,
  fmtNumber,
  fmtPercent,
  fmtSigned,
  fmtSignedInr,
  humanizeEnum,
} from '@/utils/format';
import { AppShell } from '@/components/layout/AppShell';
import {
  DemoDataBadge,
  EstimatedDistanceBadge,
  HeuristicWearNote,
  LedgerAssumptionsTooltip,
} from '@/components/common/Badges';
import {
  ConfirmDialog,
  EmptyState,
  ErrorState,
  LoadingState,
  StaleBanner,
} from '@/components/common/StateViews';
import { VehicleCard } from '@/components/vehicles/VehicleCard';
import { VehicleDetailDrawer } from '@/components/vehicles/VehicleDetailDrawer';
import { VehicleFormModal } from '@/components/vehicles/VehicleFormModal';
import { LocationPicker } from '@/components/route/LocationPicker';
import { RouteMap } from '@/components/route/RouteMap';
import { DecisionCard } from '@/components/route/DecisionCard';
import { WhatIfDrawer } from '@/components/route/WhatIfDrawer';

export function DashboardPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const routeState = location.state as { catalogVehicleId?: string; catalogVehicle?: CatalogVehicle } | null;
  const catalogVehicleId = routeState?.catalogVehicleId ?? null;
  const catalogVehicle = routeState?.catalogVehicle ?? null;
  const {
    user,
    profile,
    vehicles,
    vehiclesLoading,
    vehiclesError,
    refreshVehicles,
    lastRouteResult,
    setLastRouteResult,
    setLastOptimizeResult,
    showToast,
  } = useApp();

  // Vehicle management UI state
  const [categoryFilter, setCategoryFilter] = useState<'all' | 'two_wheeler' | 'four_wheeler'>('all');
  const [selectedVehicleId, setSelectedVehicleId] = useState<number | null>(null);
  const [detailVehicle, setDetailVehicle] = useState<Vehicle | null>(null);
  const [formModalOpen, setFormModalOpen] = useState(false);
  const [editingVehicle, setEditingVehicle] = useState<Vehicle | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<Vehicle | null>(null);
  const [deleteLoading, setDeleteLoading] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  // Route planner inputs
  const [origin, setOrigin] = useState<LatLng>(profile?.depot ?? DEMO_PLACES[0]);
  const [destination, setDestination] = useState<LatLng>(DEMO_PLACES[3]);
  const [payloadKg, setPayloadKg] = useState<string>('65');
  const [priority, setPriority] = useState<Priority>('normal');
  const [deadlineAt, setDeadlineAt] = useState<string>('');
  const [reserveSoc, setReserveSoc] = useState<string>('15');
  const [objective, setObjective] = useState<Objective>('balanced');
  const [mode, setMode] = useState<RecommendMode>('compare');
  const [allowStops, setAllowStops] = useState(true);

  // Stations & optimizer state
  const [stations, setStations] = useState<Station[]>([]);
  const [mapStationFilters, setMapStationFilters] = useState({ state: '', city: '', operator: '', connector: '', kind: '', minPower: '' });
  const [scenarios, setScenarios] = useState<Scenario[]>([]);
  const [depotPresets, setDepotPresets] = useState<DepotPreset[]>([]);
  const [scenarioBusy, setScenarioBusy] = useState<string | null>(null);
  const [scenarioOverride, setScenarioOverride] = useState<string | null>(null);
  const [optLoading, setOptLoading] = useState(false);
  const [optError, setOptError] = useState<{
    message: string;
    requestId?: string;
    retryable?: boolean;
  } | null>(null);
  const [isStale, setIsStale] = useState(false);
  const [whatIfOpen, setWhatIfOpen] = useState(false);
  const reqSeqRef = useRef(0);

  useEffect(() => {
    stationService
      .list({ limit: 24 })
      .then((res) => setStations(res.items))
      .catch(() => setStations([]));
  }, []);

  useEffect(() => {
    advisorService.scenarios().then((res) => { setScenarios(res.items); setDepotPresets(res.depot_presets ?? []); }).catch(() => { setScenarios([]); setDepotPresets([]); });
  }, []);

  useEffect(() => { if (catalogVehicleId) setFormModalOpen(true); }, [catalogVehicleId]);

  const markStale = () => {
    if (lastRouteResult) setIsStale(true);
  };

  const fleetStats = useMemo(() => {
    const total = vehicles.length;
    const available = vehicles.filter((v) => v.availability === 'available').length;
    const avgSoc =
      total > 0
        ? vehicles.reduce((acc, v) => acc + v.current_soc_percent, 0) / total
        : null;
    const withSoh = vehicles.filter((v) => v.soh_percent !== null);
    const avgSoh =
      withSoh.length > 0
        ? withSoh.reduce((acc, v) => acc + (v.soh_percent ?? 0), 0) / withSoh.length
        : null;
    return { total, available, avgSoc, avgSoh };
  }, [vehicles]);

  const filteredVehicles = useMemo(() => {
    if (categoryFilter === 'all') return vehicles;
    return vehicles.filter((v) => v.category === categoryFilter);
  }, [vehicles, categoryFilter]);

  const vehicleMap = useMemo(() => {
    const m = new Map<number, Vehicle>();
    vehicles.forEach((v) => m.set(v.id, v));
    return m;
  }, [vehicles]);

  const handleSaveVehicle = async (payload: VehicleCreateRequest) => {
    if (editingVehicle) {
      await vehicleService.update(editingVehicle.id, payload);
      showToast(`Updated ${payload.display_name}.`, 'success');
    } else {
      await vehicleService.create(payload);
      showToast(`Added ${payload.display_name} to your fleet.`, 'success');
    }
    setEditingVehicle(null);
    await refreshVehicles();
    markStale();
  };

  const handleConfirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleteLoading(true);
    setDeleteError(null);
    try {
      await vehicleService.remove(deleteTarget.id);
      showToast(`Removed ${deleteTarget.display_name}.`, 'info');
      setDeleteTarget(null);
      if (detailVehicle?.id === deleteTarget.id) setDetailVehicle(null);
      await refreshVehicles();
      markStale();
    } catch (err) {
      setDeleteError(
        err instanceof ApiError
          ? err.message
          : 'Unable to remove vehicle.',
      );
    } finally {
      setDeleteLoading(false);
    }
  };

  const handleRecommend = async (scenarioRequest?: RouteRecommendRequest) => {
    const seq = ++reqSeqRef.current;
    setOptLoading(true);
    setOptError(null);
    try {
      const parsedPayload =
        payloadKg.trim() === '' ? null : Math.max(0, Number(payloadKg));
      const parsedReserve =
        reserveSoc.trim() === ''
          ? null
          : Math.min(100, Math.max(0, Number(reserveSoc)));

      const res = await optimizationService.recommendRoute(scenarioRequest ?? {
        origin,
        destination,
        payload_kg: parsedPayload,
        priority,
        deadline_at: deadlineAt ? new Date(deadlineAt).toISOString() : null,
        reserve_soc_percent: parsedReserve,
        vehicle_ids: null,
        objective,
        mode,
        allow_charging_stops: allowStops,
      });

      // Guard against stale/out-of-order responses
      if (seq !== reqSeqRef.current) return;
      setLastRouteResult(res);
      setIsStale(false);
      if (res.recommended_vehicle_id) {
        setSelectedVehicleId(res.recommended_vehicle_id);
      }
      if (scenarioRequest) setScenarioOverride(null);
    } catch (err) {
      if (seq !== reqSeqRef.current) return;
      if (err instanceof ApiError) {
        setOptError({
          message: err.message,
          requestId: err.requestId,
          retryable: err.status === 503 || err.status === 429 || err.status === 0,
        });
      } else {
        setOptError({
          message: err instanceof Error ? err.message : 'Optimization failed.',
          retryable: true,
        });
      }
    } finally {
      if (seq === reqSeqRef.current) {
        setOptLoading(false);
      }
    }
  };

  const runScenario = async (scenario: Scenario) => {
    setScenarioBusy(scenario.id);
    try {
      if (scenario.id === 'B' && scenario.station_id) {
        const updated = await stationService.overrideAvailability(scenario.station_id, 'unavailable');
        setStations((current) => current.map((station) => station.id === updated.id ? { ...updated, overridden: true } : station));
        setScenarioOverride(`${scenario.station_name ?? updated.name} is overridden as Unavailable`);
      }
      if (scenario.route_request) {
        const request = scenario.route_request;
        setOrigin(request.origin); setDestination(request.destination);
        setPayloadKg(request.payload_kg == null ? '' : String(request.payload_kg));
        setPriority(request.priority); setDeadlineAt(request.deadline_at ? request.deadline_at.slice(0, 16) : '');
        setReserveSoc(request.reserve_soc_percent == null ? '' : String(request.reserve_soc_percent));
        setObjective(request.objective); setMode(request.mode); setAllowStops(request.allow_charging_stops);
        await handleRecommend(request);
      } else if (scenario.optimize_request) {
        const result = await optimizationService.optimizeFleet(scenario.optimize_request);
        setLastOptimizeResult(result);
        setIsStale(false);
      } else if (scenario.id === 'D') {
        const targetVehicle = scenario.vehicle_ids?.[0];
        if (targetVehicle != null) navigate(`/battery-advisor?vehicle_id=${targetVehicle}`);
      }
    } catch (err) {
      showToast(err instanceof Error ? err.message : `Scenario ${scenario.id} failed.`, 'error');
    } finally {
      setScenarioBusy(null);
    }
  };

  const handleResetRoute = () => {
    reqSeqRef.current++;
    setLastRouteResult(null);
    setIsStale(false);
    setOptError(null);
  };

  const rankingRecommended = useMemo(() => {
    if (!lastRouteResult?.recommended_vehicle_id) return null;
    const ranking = lastRouteResult.vehicle_rankings.find(
      (r) => r.vehicle_id === lastRouteResult.recommended_vehicle_id,
    );
    const vehicle = vehicleMap.get(lastRouteResult.recommended_vehicle_id);
    if (!vehicle || !ranking) return null;
    return { vehicle, ranking };
  }, [lastRouteResult, vehicleMap]);

  const rankingOtherFeasible = useMemo(() => {
    if (!lastRouteResult) return [];
    return lastRouteResult.vehicle_rankings
      .filter(
        (r) =>
          r.feasible &&
          r.vehicle_id !== lastRouteResult.recommended_vehicle_id,
      )
      .sort((a, b) => (a.rank ?? 999) - (b.rank ?? 999))
      .map((r) => ({ ranking: r, vehicle: vehicleMap.get(r.vehicle_id) }))
      .filter((x): x is { ranking: typeof x.ranking; vehicle: Vehicle } =>
        Boolean(x.vehicle),
      );
  }, [lastRouteResult, vehicleMap]);

  const rankingInfeasible = useMemo(() => {
    if (!lastRouteResult) return [];
    return lastRouteResult.vehicle_rankings
      .filter((r) => !r.feasible)
      .map((r) => ({ ranking: r, vehicle: vehicleMap.get(r.vehicle_id) }))
      .filter((x): x is { ranking: typeof x.ranking; vehicle: Vehicle } =>
        Boolean(x.vehicle),
      );
  }, [lastRouteResult, vehicleMap]);

  const mapStations = useMemo(() => {
    const available = lastRouteResult && lastRouteResult.nearby_stations.length > 0 ? lastRouteResult.nearby_stations : stations;
    return available.filter(s => (!mapStationFilters.state || s.state?.toLowerCase().includes(mapStationFilters.state.toLowerCase())) && (!mapStationFilters.city || s.city?.toLowerCase().includes(mapStationFilters.city.toLowerCase())) && (!mapStationFilters.operator || s.operator?.toLowerCase().includes(mapStationFilters.operator.toLowerCase())) && (!mapStationFilters.connector || s.connector_types.some(c => c.toLowerCase().includes(mapStationFilters.connector.toLowerCase()))) && (!mapStationFilters.kind || (s.charging_type ?? (s.type === 'swap' ? 'swap' : '')).toLowerCase() === mapStationFilters.kind) && (!mapStationFilters.minPower || (s.power_kw != null && s.power_kw >= Number(mapStationFilters.minPower))));
  }, [lastRouteResult, stations, mapStationFilters]);

  // Build the active Route Report from the selected vehicle's ranking entry so clicking
  // any vehicle card updates distance, duration, energy, SoC, wear, ledger, stops, and advisor.
  const activeReport = useMemo(() => {
    if (!lastRouteResult) return null;
    const targetId = selectedVehicleId ?? lastRouteResult.recommended_vehicle_id;
    const rk = lastRouteResult.vehicle_rankings.find((r) => r.vehicle_id === targetId) ?? null;
    const vehicle = rk ? vehicleMap.get(rk.vehicle_id) ?? null : null;
    const isRecommended =
      rk !== null && rk.vehicle_id === lastRouteResult.recommended_vehicle_id;

    if (!rk || (isRecommended && lastRouteResult.route)) {
      return {
        vehicle,
        ranking: rk,
        isRecommended,
        route: lastRouteResult.route,
        energy: lastRouteResult.energy,
        battery_life: lastRouteResult.battery_life,
        charging_stops: lastRouteResult.charging_stops,
        ledger: lastRouteResult.ledger,
        energy_advisor: lastRouteResult.energy_advisor,
        explanation: lastRouteResult.explanation,
        warnings: lastRouteResult.warnings,
      };
    }

    const route = rk.distance_km != null && rk.duration_minutes != null && rk.geometry_source != null && rk.distance_source != null
      ? { distance_km: rk.distance_km, duration_minutes: rk.duration_minutes, geometry: rk.geometry ?? null, geometry_source: rk.geometry_source, distance_source: rk.distance_source }
      : null;

    const energy =
      rk.energy_kwh !== undefined && rk.energy_kwh !== null
        ? {
            estimated_kwh: rk.energy_kwh,
            start_soc_percent: rk.start_soc_percent ?? null,
            arrival_soc_percent: rk.arrival_soc_percent ?? null,
            reserve_soc_percent: rk.reserve_soc_percent ?? null,
            reserve_satisfied: rk.reserve_satisfied ?? null,
          }
        : null;

    const battery_life =
      rk.relative_wear_score !== null && rk.relative_wear_score !== undefined
        ? {
            relative_wear_score: rk.relative_wear_score,
            wear_cost_inr: rk.wear_cost_inr ?? null,
            explanation: rk.explanation?.join(' ') ?? '',
            is_heuristic: true as const,
          }
        : null;

    const hasLedgerValue = [rk.energy_inr, rk.wear_cost_inr, rk.time_inr, rk.late_penalty_inr, rk.total_inr, rk.co2_g].some((value) => value !== undefined && value !== null);
    const ledger = hasLedgerValue ? {
      energy_inr: rk.energy_inr ?? null, wear_inr: rk.wear_cost_inr ?? null,
      time_inr: rk.time_inr ?? null, late_penalty_inr: rk.late_penalty_inr ?? null,
      total_inr: rk.total_inr, co2_g: rk.co2_g ?? null,
      assumptions_version: rk.energy_advisor?.assumptions_version ?? null,
    } : null;

    return {
      vehicle,
      ranking: rk,
      isRecommended,
      route,
      energy,
      battery_life,
      charging_stops: rk.charging_stops ?? [],
      ledger,
      energy_advisor: rk.energy_advisor ?? null,
      explanation: rk.explanation?.length
        ? rk.explanation
        : rk.reasons.length
          ? rk.reasons
          : lastRouteResult.explanation,
      warnings: lastRouteResult.warnings,
    };
  }, [lastRouteResult, selectedVehicleId, vehicleMap]);

  return (
    <AppShell>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Route Planner
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            {profile?.organization_name ?? user?.full_name ?? 'EVer Fleet'}
            {profile?.city ? ` · ${profile.city}` : ''}
            {' · '}Single-route vehicle recommendation and energy advisor
          </p>
        </div>

        <div className="flex items-center gap-2">
          {lastRouteResult && (
            <button
              type="button"
              onClick={() => setWhatIfOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-[#0f172a] px-3 py-2 text-xs font-medium text-slate-200 transition-colors hover:border-cyan-500/50 hover:text-cyan-200"
            >
              <FlaskConical className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
              What-if
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              setEditingVehicle(null);
              setFormModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-3.5 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400"
          >
            <Plus className="h-3.5 w-3.5" aria-hidden="true" />
            Add vehicle
          </button>
        </div>
      </div>

      {scenarios.length > 0 && <section className="mb-5 rounded-xl border border-slate-800 bg-[#0f172a] p-3" aria-label="Scenarios">
        <div className="flex flex-wrap items-center gap-2"><span className="mr-1 text-xs font-semibold text-slate-200">Scenarios</span>
          {scenarios.filter((s) => s.id !== 'E').map((scenario) => <button key={scenario.id} type="button" disabled={scenarioBusy !== null} title={scenario.description} onClick={() => void runScenario(scenario)} className="rounded-lg border border-slate-700 bg-white/5 px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-cyan-400/60 hover:text-white disabled:opacity-50">{scenarioBusy === scenario.id ? 'Running…' : `${scenario.id} · ${scenario.name}`}</button>)}
        </div>
        {scenarioOverride && <p className="mt-2 text-[11px] text-amber-200">Scenario B override: {scenarioOverride}</p>}
      </section>}

      {/* Main two-column workspace */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* LEFT COLUMN: My Fleet / Recommendation Ranking */}
        <section className="space-y-4 lg:col-span-5 xl:col-span-4">
          {/* Fleet KPI bar */}
          <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-2">
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] px-3.5 py-3">
              <p className="text-[11px] text-slate-400">Vehicles</p>
              <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-white">
                {fleetStats.total}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] px-3.5 py-3">
              <p className="text-[11px] text-slate-400">Available</p>
              <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-emerald-300">
                {fleetStats.available}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] px-3.5 py-3">
              <p className="text-[11px] text-slate-400">Avg SoC</p>
              <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-cyan-300">
                {fmtPercent(fleetStats.avgSoc, 0)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] px-3.5 py-3">
              <p className="text-[11px] text-slate-400">Avg SoH</p>
              <p className="mt-1 font-mono text-lg font-semibold tabular-nums text-slate-100">
                {fmtPercent(fleetStats.avgSoh, 0)}
              </p>
            </div>
          </div>

          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-white">
              {lastRouteResult ? 'Vehicle Ranking' : 'My Fleet'}
            </h2>
            {lastRouteResult ? (
              <button
                type="button"
                onClick={handleResetRoute}
                className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-cyan-300"
              >
                <RotateCcw className="h-3 w-3" aria-hidden="true" />
                Back to garage
              </button>
            ) : (
              <div className="flex items-center gap-1 rounded-lg bg-[#0f172a] p-0.5 text-[11px]">
                {(['all', 'two_wheeler', 'four_wheeler'] as const).map((cat) => (
                  <button
                    key={cat}
                    type="button"
                    onClick={() => setCategoryFilter(cat)}
                    className={`whitespace-nowrap rounded-md px-2 py-1 font-medium transition-colors ${
                      categoryFilter === cat
                        ? 'bg-slate-800 text-white'
                        : 'text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {cat === 'all' ? 'All' : cat === 'two_wheeler' ? '2W' : '4W'}
                  </button>
                ))}
              </div>
            )}
          </div>

          {vehiclesLoading ? (
            <LoadingState label="Loading fleet..." />
          ) : vehiclesError ? (
            <ErrorState message={vehiclesError} onRetry={() => void refreshVehicles()} />
          ) : vehicles.length === 0 ? (
            <EmptyState
              title="No vehicles registered"
              description="Add an electric two-wheeler or four-wheeler to run route recommendations."
              action={
                <button
                  type="button"
                  onClick={() => {
                    setEditingVehicle(null);
                    setFormModalOpen(true);
                  }}
                  className="rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-cyan-400"
                >
                  Add first vehicle
                </button>
              }
            />
          ) : lastRouteResult ? (
            <div className={`space-y-3 ${isStale ? 'opacity-75' : ''}`}>
              {rankingRecommended && (
                <VehicleCard
                  vehicle={rankingRecommended.vehicle}
                  enlarged
                  selected={selectedVehicleId === rankingRecommended.vehicle.id}
                  highlightLabel="Recommended for this route"
                  score={rankingRecommended.ranking.score}
                  reasons={rankingRecommended.ranking.reasons}
                  onSelect={() => setSelectedVehicleId(rankingRecommended.vehicle.id)}
                  onView={() => setDetailVehicle(rankingRecommended.vehicle)}
                  onEdit={() => {
                    setEditingVehicle(rankingRecommended.vehicle);
                    setFormModalOpen(true);
                  }}
                  onRemove={() => {
                    setDeleteError(null);
                    setDeleteTarget(rankingRecommended.vehicle);
                  }}
                />
              )}

              {rankingOtherFeasible.length > 0 && (
                <div className="space-y-2 pt-1">
                  <p className="text-[11px] font-medium text-slate-400">
                    Other feasible vehicles
                  </p>
                  {rankingOtherFeasible.map(({ ranking, vehicle }) => (
                    <VehicleCard
                      key={vehicle.id}
                      vehicle={vehicle}
                      selected={selectedVehicleId === vehicle.id}
                      highlightLabel={`Rank #${ranking.rank ?? '—'}`}
                      score={ranking.score}
                      reasons={ranking.reasons}
                      onSelect={() => setSelectedVehicleId(vehicle.id)}
                      onView={() => setDetailVehicle(vehicle)}
                      onEdit={() => {
                        setEditingVehicle(vehicle);
                        setFormModalOpen(true);
                      }}
                      onRemove={() => {
                        setDeleteError(null);
                        setDeleteTarget(vehicle);
                      }}
                    />
                  ))}
                </div>
              )}

              {rankingInfeasible.length > 0 && (
                <div className="space-y-2 pt-2">
                  <p className="text-[11px] font-medium text-red-300/90">
                    Infeasible vehicles
                  </p>
                  {rankingInfeasible.map(({ ranking, vehicle }) => (
                    <div
                      key={vehicle.id}
                      role="button"
                      tabIndex={0}
                      onClick={() => setSelectedVehicleId(vehicle.id)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter' || e.key === ' ') {
                          e.preventDefault();
                          setSelectedVehicleId(vehicle.id);
                        }
                      }}
                      className={`cursor-pointer rounded-xl border p-3 transition-colors ${
                        selectedVehicleId === vehicle.id
                          ? 'border-red-400/70 bg-red-950/30'
                          : 'border-red-900/50 bg-red-950/15 hover:border-red-700/70'
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <p className="text-sm font-medium text-slate-200">
                            {vehicle.display_name}
                          </p>
                          <div className="mt-1 flex flex-wrap gap-1.5">
                            {ranking.reason_codes.map((code) => (
                              <span
                                key={code}
                                className="rounded border border-red-500/35 bg-red-500/10 px-1.5 py-0.5 font-mono text-[10px] text-red-300"
                              >
                                {code}
                              </span>
                            ))}
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            setDetailVehicle(vehicle);
                          }}
                          className="text-[11px] text-slate-400 hover:text-white"
                        >
                          Details
                        </button>
                      </div>
                      <ul className="mt-2 space-y-0.5 text-[11px] text-slate-300">
                        {ranking.reasons.map((r, i) => (
                          <li key={i}>· {r}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : (
            <div className="space-y-2.5">
              {filteredVehicles.map((vehicle) => (
                <VehicleCard
                  key={vehicle.id}
                  vehicle={vehicle}
                  selected={selectedVehicleId === vehicle.id}
                  onSelect={() => setSelectedVehicleId(vehicle.id)}
                  onView={() => setDetailVehicle(vehicle)}
                  onEdit={() => {
                    setEditingVehicle(vehicle);
                    setFormModalOpen(true);
                  }}
                  onRemove={() => {
                    setDeleteError(null);
                    setDeleteTarget(vehicle);
                  }}
                />
              ))}
            </div>
          )}
        </section>

        {/* RIGHT COLUMN: Route Planner + Map + Report + Decision Card */}
        <section className="space-y-4 lg:col-span-7 xl:col-span-8">
          {/* Route input form */}
          <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <RouteIcon className="h-4 w-4 text-cyan-400" aria-hidden="true" />
                <h2 className="text-sm font-semibold text-white">Route Planner</h2>
              </div>
              <span className="text-[11px] text-slate-400">
                Single-route trip (one-way from origin to destination)
              </span>
            </div>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              <LocationPicker
                idPrefix="origin"
                label="Origin"
                value={origin}
                onChange={(next) => {
                  setOrigin(next);
                  markStale();
                }}
              />
              <LocationPicker
                idPrefix="dest"
                label="Destination"
                value={destination}
                onChange={(next) => {
                  setDestination(next);
                  markStale();
                }}
              />
            </div>
            {depotPresets.length > 0 && <label className="mt-3 block max-w-md text-[11px] text-slate-400">Depot preset from backend scenarios<select className="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-xs text-white" value="" onChange={e=>{const p=depotPresets[Number(e.target.value)];if(p){const next={latitude:p.latitude,longitude:p.longitude,label:p.label};setOrigin(next);markStale();}}}><option value="">Choose a configured depot</option>{depotPresets.map((p,i)=><option key={`${p.label}-${i}`} value={i}>{p.label}</option>)}</select></label>}

            <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-5">
              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">
                  Payload (kg)
                </label>
                <input
                  type="number"
                  min={0}
                  step="5"
                  value={payloadKg}
                  onChange={(e) => {
                    setPayloadKg(e.target.value);
                    markStale();
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-xs text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">
                  Priority
                </label>
                <select
                  value={priority}
                  onChange={(e) => {
                    setPriority(e.target.value as Priority);
                    markStale();
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"
                >
                  {PRIORITY.map((p) => (
                    <option key={p} value={p}>
                      {humanizeEnum(p)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">
                  Reserve SoC (%)
                </label>
                <input
                  type="number"
                  min={0}
                  max={80}
                  value={reserveSoc}
                  onChange={(e) => {
                    setReserveSoc(e.target.value);
                    markStale();
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-xs text-white"
                />
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">
                  Objective
                </label>
                <select
                  value={objective}
                  onChange={(e) => {
                    setObjective(e.target.value as Objective);
                    markStale();
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"
                >
                  {OBJECTIVE.map((o) => (
                    <option key={o} value={o}>
                      {humanizeEnum(o)}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="mb-1 block text-[11px] font-medium text-slate-400">
                  Mode
                </label>
                <select
                  value={mode}
                  onChange={(e) => {
                    setMode(e.target.value as RecommendMode);
                    markStale();
                  }}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"
                >
                  {RECOMMEND_MODE.map((m) => (
                    <option key={m} value={m}>
                      {m === 'compare' ? 'Compare vs Standard' : 'EVer only'}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800/80 pt-3">
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex cursor-pointer items-center gap-2 text-xs text-slate-300">
                  <input
                    type="checkbox"
                    checked={allowStops}
                    onChange={(e) => {
                      setAllowStops(e.target.checked);
                      markStale();
                    }}
                    className="h-4 w-4 accent-cyan-500"
                  />
                  Allow charging / swap stops
                </label>

                <div className="flex items-center gap-2 text-xs text-slate-400">
                  <label htmlFor="route-deadline">Deadline</label>
                  <input
                    id="route-deadline"
                    type="datetime-local"
                    value={deadlineAt}
                    onChange={(e) => {
                      setDeadlineAt(e.target.value);
                      markStale();
                    }}
                    className="rounded-md border border-slate-700 bg-[#0b1322] px-2 py-1 text-[11px] text-slate-200"
                  />
                </div>
              </div>

              <button
                type="button"
                disabled={optLoading || vehicles.length === 0}
                onClick={() => void handleRecommend()}
                className="inline-flex items-center gap-2 whitespace-nowrap rounded-lg bg-cyan-500 px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400 disabled:opacity-50"
              >
                {optLoading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Find Best Route &amp; EV
              </button>
            </div>
          </div>

          {lastRouteResult && (
            <section className="overflow-hidden rounded-xl border border-slate-800 bg-[#0f172a] p-4" aria-label="Vehicle comparison">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white">Vehicle comparison</h3>
                <span className="text-[11px] text-slate-400">Select a row to inspect that vehicle’s route</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[1050px] text-left text-[11px]">
                  <thead className="border-b border-slate-700 text-slate-400"><tr>{['Rank / vehicle','Score','Total ₹','Energy','Arrival SoC','Duration','Wear cost','CO₂','Energy stop','Reasons'].map((h) => <th key={h} className="px-2 py-2 font-medium">{h}</th>)}</tr></thead>
                  <tbody>{lastRouteResult.vehicle_rankings.map((r) => {
                    const picked = r.vehicle_id === selectedVehicleId;
                    const best = r.feasible && r.rank === 1;
                    return <tr key={r.vehicle_id} aria-selected={picked} className={`border-b border-slate-800/70 transition-colors ${!r.feasible ? 'text-slate-500' : best ? 'bg-emerald-400/10 text-slate-100' : 'text-slate-300'} ${picked ? 'ring-1 ring-inset ring-cyan-400/60' : 'hover:bg-white/5'}`}>
                      <td className="px-2 py-2 font-semibold"><button type="button" onClick={() => setSelectedVehicleId(r.vehicle_id)} aria-pressed={picked} className="text-left underline-offset-2 hover:underline">{r.rank == null ? '—' : `#${r.rank}`} · {vehicleMap.get(r.vehicle_id)?.display_name ?? `Vehicle #${r.vehicle_id}`}</button></td>
                      <td className="px-2 py-2">{fmtNumber(r.score, 1)}</td><td className="px-2 py-2">{fmtInr(r.total_inr, 2)}</td><td className="px-2 py-2">{fmtNumber(r.energy_kwh, 2, 'kWh')}</td><td className="px-2 py-2">{fmtPercent(r.arrival_soc_percent, 0)}</td><td className="px-2 py-2">{fmtDuration(r.duration_minutes)}</td><td className="px-2 py-2">{fmtInr(r.wear_cost_inr, 2)}</td><td className="px-2 py-2">{fmtCo2(r.co2_g)}</td><td className="px-2 py-2">{r.needs_energy_stop === undefined ? 'Unknown' : r.needs_energy_stop ? 'Yes' : 'No'}</td>
                      <td className="max-w-72 px-2 py-2"><span className="block">{r.reasons.join(' ') || (r.feasible ? '—' : 'Infeasible')}</span>{!r.feasible && <span className="mt-1 flex flex-wrap gap-1">{r.reason_codes.map((code) => <span key={code} className="rounded bg-slate-700/60 px-1.5 py-0.5 font-mono">{code}</span>)}</span>}</td>
                    </tr>;
                  })}</tbody>
                </table>
              </div>
            </section>
          )}

          {optError && (
            <ErrorState
              title="Route recommendation error"
              message={optError.message}
              requestId={optError.requestId}
              onRetry={optError.retryable ? () => void handleRecommend() : undefined}
            />
          )}

          {isStale && lastRouteResult && (
            <StaleBanner onRerun={() => void handleRecommend()} />
          )}

          {/* Infeasible normal status banner */}
          {lastRouteResult?.status === 'infeasible' && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-950/25 p-4 text-xs text-amber-100">
              <div className="flex items-center gap-2 font-semibold text-amber-200">
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                Infeasible route — no vehicle satisfies all constraints
              </div>
              <p className="mt-1 text-amber-100/85">
                This is a normal optimizer outcome. Review the per-vehicle reason codes on the left panel.
              </p>
              <ul className="mt-2 space-y-0.5 text-[11px] text-amber-200/90">
                {lastRouteResult.explanation.map((line, i) => (
                  <li key={i}>· {line}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Map + Route Report */}
          <div className="mb-3 grid grid-cols-2 gap-2 rounded-xl border border-slate-800 bg-[#0f172a] p-3 sm:grid-cols-3 xl:grid-cols-6"><input aria-label="Filter stations by state" placeholder="State" value={mapStationFilters.state} onChange={e=>setMapStationFilters({...mapStationFilters,state:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"/><input aria-label="Filter stations by city" placeholder="City" value={mapStationFilters.city} onChange={e=>setMapStationFilters({...mapStationFilters,city:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"/><input aria-label="Filter stations by operator" placeholder="Operator" value={mapStationFilters.operator} onChange={e=>setMapStationFilters({...mapStationFilters,operator:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"/><input aria-label="Filter stations by connector" placeholder="Connector" value={mapStationFilters.connector} onChange={e=>setMapStationFilters({...mapStationFilters,connector:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"/><select aria-label="Filter stations by charging type" value={mapStationFilters.kind} onChange={e=>setMapStationFilters({...mapStationFilters,kind:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"><option value="">AC / DC / swap</option>{['ac','dc','swap'].map(k=><option key={k}>{k}</option>)}</select><input aria-label="Filter by minimum power" type="number" placeholder="Min kW" value={mapStationFilters.minPower} onChange={e=>setMapStationFilters({...mapStationFilters,minPower:e.target.value})} className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"/></div>
          <div className="grid grid-cols-1 gap-4 xl:grid-cols-12">
            <div className={activeReport?.route ? 'xl:col-span-7' : 'xl:col-span-12'}>
              <RouteMap
                origin={origin}
                destination={destination}
                route={activeReport?.route ?? lastRouteResult?.route ?? null}
                alternativeRoutes={
                  lastRouteResult?.data_source === 'demo'
                    ? optimizationService.getMockAlternatives(
                        lastRouteResult.optimization_id,
                      )
                    : []
                }
                chargingStops={activeReport?.charging_stops ?? []}
                stations={mapStations}
                heightClass={activeReport?.route ? 'h-[380px]' : 'h-[320px]'}
              />
            </div>

            {lastRouteResult && activeReport && activeReport.route && (
              <div
                className={`flex flex-col gap-3 rounded-xl border border-slate-800 bg-[#0f172a] p-4 xl:col-span-5 ${
                  isStale ? 'opacity-75' : ''
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-white">Route Report</h3>
                    {activeReport.vehicle && (
                      <p className="mt-0.5 text-[11px] text-cyan-300">
                        {activeReport.vehicle.display_name}
                        {activeReport.ranking?.rank
                          ? ` · Rank #${activeReport.ranking.rank}`
                          : activeReport.ranking && !activeReport.ranking.feasible
                            ? ' · Infeasible'
                            : ''}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <DemoDataBadge source={lastRouteResult.data_source} compact />
                    {activeReport.route.distance_source === 'estimated' && (
                      <EstimatedDistanceBadge />
                    )}
                  </div>
                </div>

                {activeReport.ranking && !activeReport.ranking.feasible && (
                  <div className="rounded-lg border border-red-500/35 bg-red-950/25 p-2.5 text-[11px] text-red-200">
                    Infeasible: {activeReport.ranking.reasons.join(' ')}
                  </div>
                )}

                <div className="grid grid-cols-2 gap-2 text-xs">
                  <div className="rounded-lg bg-[#0b1322] p-2.5">
                    <p className="text-[11px] text-slate-400">Distance</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                      {fmtNumber(activeReport.route.distance_km, 1, 'km')}
                    </p>
                  </div>
                  <div className="rounded-lg bg-[#0b1322] p-2.5">
                    <p className="text-[11px] text-slate-400">Est. duration</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                      {fmtDuration(activeReport.route.duration_minutes)}
                    </p>
                  </div>
                  <div className="rounded-lg bg-[#0b1322] p-2.5">
                    <p className="text-[11px] text-slate-400">Estimated energy</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-cyan-300">
                      {fmtNumber(activeReport.energy?.estimated_kwh, 2, 'kWh')}
                    </p>
                  </div>
                  <div className="rounded-lg bg-[#0b1322] p-2.5">
                    <p className="text-[11px] text-slate-400">SoC (Start → Arrival)</p>
                    <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                      {fmtPercent(activeReport.energy?.start_soc_percent, 0)} →{' '}
                      {fmtPercent(activeReport.energy?.arrival_soc_percent, 0)}
                    </p>
                    <p className="mt-0.5 text-[10px] text-slate-400">
                      Reserve {fmtPercent(activeReport.energy?.reserve_soc_percent, 0)}:{' '}
                      <span
                        className={
                          activeReport.energy?.reserve_satisfied === true
                            ? 'text-emerald-300'
                            : activeReport.energy?.reserve_satisfied === false ? 'text-red-300' : 'text-slate-400'
                        }
                      >
                        {activeReport.energy?.reserve_satisfied === true ? 'Satisfied' : activeReport.energy?.reserve_satisfied === false ? 'Not met' : 'Unknown'}
                      </span>
                    </p>
                  </div>
                </div>

                {/* BatteryLife block */}
                {activeReport.battery_life && (
                  <div className="rounded-lg border border-amber-500/25 bg-amber-950/15 p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-amber-200">
                        BatteryLife relative wear
                      </span>
                      <span className="font-mono font-semibold tabular-nums text-amber-100">
                        {fmtNumber(activeReport.battery_life.relative_wear_score, 2)}
                      </span>
                    </div>
                    <HeuristicWearNote className="mt-1 block" />
                    <p className="mt-1 text-[11px] text-slate-300">
                      {activeReport.battery_life.explanation}
                    </p>
                  </div>
                )}

                {/* Charging stops */}
                {activeReport.charging_stops.length > 0 && (
                  <div className="rounded-lg border border-slate-800 bg-[#0b1322] p-3 text-xs">
                    <p className="font-medium text-slate-200">
                      Planned charging / swap stops ({activeReport.charging_stops.length})
                    </p>
                    <ul className="mt-1.5 space-y-1 text-[11px] text-slate-300">
                      {activeReport.charging_stops.map((st) => (
                        <li key={st.station_id}>
                          <strong>{st.name}</strong> ({humanizeEnum(st.type)}) · Detour{' '}
                          {fmtNumber(st.detour_km, 1, 'km')} ·{' '}
                          {st.estimated_charge_minutes !== null
                            ? `${Math.round(st.estimated_charge_minutes)} min`
                            : 'Unknown time'} · Connector {st.connector_compatible === true ? 'Known compatible' : st.connector_compatible === false ? 'Incompatible' : 'Unknown'} · Availability {st.availability === 'unknown' ? 'unknown' : st.availability}
                          {st.warning && <span className="block text-amber-200">{st.warning}</span>}
                          {st.source_url ? <a className="ml-2 text-emerald-200 underline" href={st.source_url} target="_blank" rel="noreferrer">{st.source || 'Station source'}</a> : <span className="ml-2 text-slate-500">Source: Unknown</span>}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                {/* Ledger */}
                {activeReport.ledger && (
                  <div className="rounded-lg border border-slate-800 bg-[#0b1322] p-3 text-xs">
                    <div className="mb-1.5 flex items-center justify-between">
                      <span className="font-medium text-slate-200">
                        Cost &amp; CO₂ ledger
                      </span>
                      {activeReport.ledger.assumptions_version && <LedgerAssumptionsTooltip
                        version={activeReport.ledger.assumptions_version}
                      />}
                    </div>
                    <div className="grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-[11px] tabular-nums text-slate-300">
                      <span>Energy: {fmtInr(activeReport.ledger.energy_inr, 2)}</span>
                      <span>Wear: {fmtInr(activeReport.ledger.wear_inr, 2)}</span>
                      <span>Time: {fmtInr(activeReport.ledger.time_inr, 2)}</span>
                      <span>CO₂: {fmtCo2(activeReport.ledger.co2_g)}</span>
                    </div>
                    <div className="mt-2 flex items-center justify-between border-t border-slate-800 pt-1.5 font-mono text-xs font-semibold tabular-nums text-white">
                      <span>Total</span>
                      <span>{fmtInr(activeReport.ledger.total_inr, 2)}</span>
                    </div>
                  </div>
                )}

                {/* Explanations & warnings */}
                {activeReport.explanation.length > 0 && (
                  <ul className="space-y-1 text-[11px] text-slate-300">
                    {activeReport.explanation.map((line, i) => (
                      <li key={i}>· {line}</li>
                    ))}
                  </ul>
                )}
                {activeReport.warnings.length > 0 && (
                  <div className="space-y-0.5 border-t border-slate-800 pt-2 text-[11px] text-amber-300/90">
                    {activeReport.warnings.map((w, i) => (
                      <p key={i}>Warning: {w}</p>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Standard vs EVer comparison */}
          {lastRouteResult?.comparison && (
            <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
              <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-sm font-semibold text-white">
                  Standard vs EVer comparison
                </h3>
                <span className="text-xs text-slate-400">
                  {lastRouteResult.comparison.changed
                    ? 'Vehicle assignment changed'
                    : 'Same vehicle selected'}
                </span>
              </div>
              <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">Delta total ₹</p>
                    <p className={`mt-0.5 font-mono text-sm font-semibold tabular-nums ${lastRouteResult.comparison.delta_total_inr !== null && lastRouteResult.comparison.delta_total_inr < 0 ? 'text-emerald-300' : lastRouteResult.comparison.delta_total_inr !== null && lastRouteResult.comparison.delta_total_inr > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {lastRouteResult.comparison.delta_total_inr === null ? 'Unknown' : lastRouteResult.comparison.delta_total_inr < 0 ? `saves ${fmtInr(Math.abs(lastRouteResult.comparison.delta_total_inr), 2)}` : lastRouteResult.comparison.delta_total_inr > 0 ? `+${fmtInr(lastRouteResult.comparison.delta_total_inr, 2)}` : fmtInr(0, 2)}
                  </p>
                </div>
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">Delta relative wear</p>
                    <p className={`mt-0.5 font-mono text-sm font-semibold tabular-nums ${lastRouteResult.comparison.delta_relative_wear !== null && lastRouteResult.comparison.delta_relative_wear < 0 ? 'text-emerald-300' : lastRouteResult.comparison.delta_relative_wear !== null && lastRouteResult.comparison.delta_relative_wear > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {lastRouteResult.comparison.delta_relative_wear === null ? 'Unknown' : lastRouteResult.comparison.delta_relative_wear < 0 ? `wear −${Math.abs(lastRouteResult.comparison.delta_relative_wear).toFixed(2)}` : lastRouteResult.comparison.delta_relative_wear > 0 ? `+${lastRouteResult.comparison.delta_relative_wear.toFixed(2)}` : '0.00'}
                  </p>
                  <HeuristicWearNote className="mt-0.5 block text-[10px]" />
                </div>
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">Delta time</p>
                    <p className={`mt-0.5 font-mono text-sm font-semibold tabular-nums ${lastRouteResult.comparison.delta_minutes !== null && lastRouteResult.comparison.delta_minutes < 0 ? 'text-emerald-300' : lastRouteResult.comparison.delta_minutes !== null && lastRouteResult.comparison.delta_minutes > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {lastRouteResult.comparison.delta_minutes === null ? 'Unknown' : lastRouteResult.comparison.delta_minutes < 0 ? `faster by ${Math.abs(lastRouteResult.comparison.delta_minutes).toFixed(1)} min` : lastRouteResult.comparison.delta_minutes > 0 ? `+${lastRouteResult.comparison.delta_minutes.toFixed(1)} min` : '0 min'}
                  </p>
                </div>
              </div>
              <ul className="mt-3 space-y-1 text-xs text-slate-300">
                {lastRouteResult.comparison.explanations.map((e, i) => (
                  <li key={i}>· {e}</li>
                ))}
              </ul>
            </div>
          )}

          {/* Energy Advisor Decision Card */}
          <DecisionCard
            advisor={activeReport?.energy_advisor ?? lastRouteResult?.energy_advisor}
            title={
              activeReport?.vehicle
                ? `Energy Advisor Decision (${activeReport.vehicle.display_name})`
                : 'Energy Advisor Decision'
            }
          />
        </section>
      </div>

      {/* Modals & Drawers */}
      <VehicleDetailDrawer
        vehicle={detailVehicle}
        onClose={() => setDetailVehicle(null)}
        onEdit={(v) => {
          setDetailVehicle(null);
          setEditingVehicle(v);
          setFormModalOpen(true);
        }}
        onRemove={(v) => {
          setDeleteError(null);
          setDeleteTarget(v);
        }}
      />

      <VehicleFormModal
        open={formModalOpen}
        initial={editingVehicle}
        catalogVehicleId={catalogVehicleId}
        catalogPreset={catalogVehicle}
        onClose={() => {
          setFormModalOpen(false);
          setEditingVehicle(null);
        }}
        onSubmit={handleSaveVehicle}
      />

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Remove vehicle"
        message={`Are you sure you want to remove ${deleteTarget?.display_name ?? 'this vehicle'} from your fleet?`}
        confirmLabel="Remove vehicle"
        destructive
        loading={deleteLoading}
        error={deleteError}
        onCancel={() => {
          setDeleteTarget(null);
          setDeleteError(null);
        }}
        onConfirm={() => void handleConfirmDelete()}
      />

      {lastRouteResult && (
        <WhatIfDrawer
          open={whatIfOpen}
          onClose={() => setWhatIfOpen(false)}
          baseOptimizationId={lastRouteResult.optimization_id}
          vehicles={vehicles}
          stations={stations}
        />
      )}
    </AppShell>
  );
}
