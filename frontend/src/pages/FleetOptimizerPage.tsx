import { useEffect, useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
} from 'lucide-react';
import type {
  Delivery,
  FleetResult,
  LatLng,
  Station,
} from '@/types/api';
import {
  OBJECTIVE,
  OPTIMIZE_MODE,
  PRIORITY,
  type Objective,
  type OptimizeMode,
  type Priority,
} from '@/types/enums';
import { useApp } from '@/app/providers';
import { PLACE_PRESETS } from '@/utils/places';
import { deliveryService } from '@/services/deliveryService';
import { stationService } from '@/services/stationService';
import { optimizationService } from '@/services/optimizationService';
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
} from '@/components/common/Badges';
import {
  EmptyState,
  ErrorState,
  LoadingState,
  StaleBanner,
} from '@/components/common/StateViews';
import { LocationPicker } from '@/components/route/LocationPicker';
import { RouteMap, type MultiRouteLayer } from '@/components/route/RouteMap';
import { DecisionCard } from '@/components/route/DecisionCard';

const ROUTE_COLORS = ['#FFE600', '#FF6D00', '#76FF03', '#00E5FF', '#FF1744'];

export function FleetOptimizerPage() {
  const {
    profile,
    vehicles,
    lastOptimizeResult,
    setLastOptimizeResult,
    showToast,
  } = useApp();

  const [depot, setDepot] = useState<LatLng>(profile?.depot ?? PLACE_PRESETS[0]);
  const [deliveries, setDeliveries] = useState<Delivery[]>([]);
  const [deliveriesLoading, setDeliveriesLoading] = useState(true);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [mode, setMode] = useState<OptimizeMode>('compare');
  const [objective, setObjective] = useState<Objective>('balanced');
  const [reserveSoc, setReserveSoc] = useState('15');
  const [maxSolveSeconds, setMaxSolveSeconds] = useState('8');
  const [allowStops, setAllowStops] = useState(true);

  // Add delivery form
  const [newDest, setNewDest] = useState<LatLng>(PLACE_PRESETS[6]);
  const [newPayload, setNewPayload] = useState('50');
  const [newPriority, setNewPriority] = useState<Priority>('normal');
  const [newServiceMin, setNewServiceMin] = useState('8');
  const [addingDelivery, setAddingDelivery] = useState(false);

  // Stations & Scenario B override state
  const [stations, setStations] = useState<Station[]>([]);
  const [overriddenIds, setOverriddenIds] = useState<string[]>([]);
  const [needsReoptimize, setNeedsReoptimize] = useState(false);

  // Optimizer run state
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<{ message: string; requestId?: string } | null>(null);
  const [isStale, setIsStale] = useState(false);
  const [activeMapSet, setActiveMapSet] = useState<'ever' | 'standard'>('ever');
  const reqSeqRef = useRef(0);

  const loadDeliveries = async () => {
    setDeliveriesLoading(true);
    try {
      const res = await deliveryService.list();
      setDeliveries(res.items);
      setSelectedIds(res.items.filter((d) => d.status === 'pending').map((d) => d.id));
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : 'Unable to load deliveries.',
        'error',
      );
    } finally {
      setDeliveriesLoading(false);
    }
  };

  const loadStations = async () => {
    try {
      const res = await stationService.list({ limit: 24 });
      setStations(res.items);
      setOverriddenIds(
        res.items.filter((s) => s.availability === 'unavailable').map((s) => s.id),
      );
    } catch {
      setStations([]);
    }
  };

  useEffect(() => {
    void loadDeliveries();
    void loadStations();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const vehicleMap = useMemo(() => {
    const m = new Map<number, string>();
    vehicles.forEach((v) => m.set(v.id, v.display_name));
    return m;
  }, [vehicles]);

  const availableVehicleCount = useMemo(
    () => vehicles.filter((v) => v.availability === 'available').length,
    [vehicles],
  );
  const tooFewInputs = selectedIds.length < 5 || availableVehicleCount < 2;

  const markStale = () => {
    if (lastOptimizeResult) setIsStale(true);
  };

  const handleToggleDelivery = (id: number) => {
    setSelectedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
    markStale();
  };

  const handleAddDelivery = async () => {
    setAddingDelivery(true);
    try {
      const created = await deliveryService.create({
        destination: newDest,
        payload_kg: Math.max(1, Number(newPayload)),
        priority: newPriority,
        deadline_at: null,
        service_minutes: Math.max(1, Number(newServiceMin)),
      });
      setDeliveries((prev) => [...prev, created]);
      setSelectedIds((prev) => [...prev, created.id]);
      markStale();
      showToast(`Added delivery #${created.id}.`, 'success');
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : 'Failed to add delivery.',
        'error',
      );
    } finally {
      setAddingDelivery(false);
    }
  };

  const handleDeleteDelivery = async (id: number) => {
    try {
      await deliveryService.remove(id);
      setDeliveries((prev) => prev.filter((d) => d.id !== id));
      setSelectedIds((prev) => prev.filter((x) => x !== id));
      markStale();
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : 'Failed to delete delivery.',
        'error',
      );
    }
  };

  const handleOptimize = async () => {
    if (selectedIds.length === 0) {
      setError({ message: 'Select at least one delivery to optimize.' });
      return;
    }
    const seq = ++reqSeqRef.current;
    setRunning(true);
    setError(null);
    try {
      const res = await optimizationService.optimizeFleet({
        depot,
        delivery_ids: selectedIds,
        mode,
        objective,
        reserve_soc_percent: Number(reserveSoc),
        allow_charging_stops: allowStops,
        shift_start_at: null,
        max_solve_seconds: Math.max(1, Number(maxSolveSeconds)),
      });
      if (seq !== reqSeqRef.current) return;
      setLastOptimizeResult(res);
      window.dispatchEvent(new Event('evision:analytics-updated'));
      setIsStale(false);
      setNeedsReoptimize(false);
      setActiveMapSet(res.results.ever ? 'ever' : 'standard');
    } catch (err) {
      if (seq !== reqSeqRef.current) return;
      setError({
        message: err instanceof Error ? err.message : 'Fleet optimization failed.',
        requestId: err instanceof ApiError ? err.requestId : undefined,
      });
    } finally {
      if (seq === reqSeqRef.current) setRunning(false);
    }
  };

  const handleToggleStationUnavailable = async (station: Station) => {
    const nextAvail =
      station.availability === 'unavailable' ? 'unknown' : 'unavailable';
    try {
      const updated = await stationService.overrideAvailability(
        station.id,
        nextAvail,
      );
      setStations((prev) =>
        prev.map((s) => (s.id === updated.id ? { ...updated, overridden: true } : s)),
      );
      setOverriddenIds((prev) =>
        nextAvail === 'unavailable'
          ? Array.from(new Set([...prev, station.id]))
          : prev.filter((id) => id !== station.id),
      );
      setNeedsReoptimize(true);
      markStale();
      showToast(
        `${station.name} set to ${nextAvail === 'unavailable' ? 'Unavailable' : 'Unknown'} (station override).`,
        'info',
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : 'Failed to update station override.',
        'error',
      );
    }
  };

  const activeResult: FleetResult | undefined = lastOptimizeResult?.results[activeMapSet];

  const multiRouteLayers: MultiRouteLayer[] = useMemo(() => {
    if (!activeResult) return [];
    const bestRouteId = activeMapSet === 'ever'
      ? activeResult.routes.reduce((best, route) => route.ledger.total_inr < best.ledger.total_inr ? route : best, activeResult.routes[0])?.vehicle_id
      : undefined;
    return activeResult.routes.map((r, i) => ({
      id: `${activeMapSet}-${r.vehicle_id}-${i}`,
      label: vehicleMap.get(r.vehicle_id) ?? `Vehicle #${r.vehicle_id}`,
      color: ROUTE_COLORS[(r.vehicle_id - 1) % ROUTE_COLORS.length],
      best: activeMapSet === 'ever' && r.vehicle_id === bestRouteId,
      dashed: activeMapSet === 'standard',
      route: r.route,
      stops: r.stops,
    }));
  }, [activeResult, activeMapSet, vehicleMap]);

  const activeChargingStops = useMemo(
    () => activeResult?.routes.flatMap((r) => r.charging_stops) ?? [],
    [activeResult],
  );

  const advisorFromFleet = useMemo(
    () =>
      lastOptimizeResult?.results.ever?.routes.find((r) => r.energy_advisor)
        ?.energy_advisor ?? null,
    [lastOptimizeResult],
  );

  const renderSummaryColumn = (label: string, fleet: FleetResult) => (
    <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-white">{label}</h3>
        <span className="font-mono text-[11px] text-slate-400">
          {fleet.summary.vehicles_used} vehicles · {fleet.summary.deliveries_assigned} assigned
        </span>
      </div>
      <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">Distance</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-white">
            {fmtNumber(fleet.summary.distance_km, 1, 'km')}
          </p>
        </div>
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">Energy</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-cyan-300">
            {fmtNumber(fleet.summary.energy_kwh, 2, 'kWh')}
          </p>
        </div>
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">Duration</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-white">
            {fmtDuration(fleet.summary.duration_minutes)}
          </p>
        </div>
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">Relative wear</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-amber-200">
            {fmtNumber(fleet.summary.relative_wear_score, 2)}
          </p>
        </div>
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">Total ₹</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-white">
            {fmtInr(fleet.summary.total_inr, 2)}
          </p>
        </div>
        <div className="rounded-lg bg-[#0b1322] p-2.5">
          <p className="text-[10px] text-slate-400">CO₂</p>
          <p className="mt-0.5 font-mono font-semibold tabular-nums text-emerald-300">
            {fmtCo2(fleet.summary.co2_g)}
          </p>
        </div>
      </div>

      {/* Per-vehicle route cards with stop timelines */}
      <div className="mt-4 space-y-3">
        {fleet.routes.map((route, idx) => (
          <div
            key={`${label}-${route.vehicle_id}-${idx}`}
            className="rounded-lg border border-slate-800 bg-[#0b1322] p-3"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ backgroundColor: ROUTE_COLORS[idx % ROUTE_COLORS.length] }}
                />
                <span className="text-xs font-semibold text-white">
                  {vehicleMap.get(route.vehicle_id) ?? `Vehicle #${route.vehicle_id}`}
                </span>
                {lastOptimizeResult?.comparison?.changed_vehicle_ids.includes(route.vehicle_id) && <span className="rounded border border-amber-400/40 bg-amber-400/10 px-1.5 py-0.5 text-[10px] text-amber-200">Assignment changed</span>}
              </div>
              <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] tabular-nums text-slate-400">
                <span>
                  {fmtNumber(route.route.distance_km, 1, 'km')} ·{' '}
                  {fmtInr(route.ledger.total_inr, 2)}
                </span>
                {route.energy.reserve_satisfied === true ? (
                  <span className="rounded border border-emerald-500/35 bg-emerald-500/10 px-1.5 py-0.5 text-[10px] text-emerald-300">
                    End {fmtPercent(route.energy.arrival_soc_percent, 0)}
                  </span>
                ) : route.energy.reserve_satisfied === false ? (
                  <span className="rounded border border-amber-500/40 bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-200">
                    Below reserve ({fmtPercent(route.energy.arrival_soc_percent, 0)})
                  </span>
                ) : <span className="rounded border border-slate-500/35 bg-slate-500/10 px-1.5 py-0.5 text-[10px] text-slate-300">Reserve status unknown ({fmtPercent(route.energy.arrival_soc_percent, 0)})</span>}
              </div>
            </div>

            <ol className="mt-2.5 space-y-1.5 border-l border-slate-700 pl-3 text-[11px]">
              {route.stops.map((stop, sIdx) => (
                <li key={sIdx} className="flex flex-wrap items-center justify-between gap-2 text-slate-300">
                  <span>
                    <strong className="text-slate-100">{humanizeEnum(stop.type)}</strong>
                    {stop.ref_id ? ` #${stop.ref_id}` : ''}
                  </span>
                  <span className="font-mono text-[10px] tabular-nums text-slate-400">
                    +{Math.round(stop.eta_minutes)}m · SoC{' '}
                    {fmtPercent(stop.soc_arrival_percent, 0)}
                    {stop.soc_departure_percent !== null &&
                    stop.soc_departure_percent !== stop.soc_arrival_percent
                      ? ` → ${fmtPercent(stop.soc_departure_percent, 0)}`
                      : ''}
                  </span>
                </li>
              ))}
            </ol>

            {route.explanation.length > 0 && (
              <p className="mt-2 text-[10px] text-slate-400">
                {route.explanation.join(' ')}
              </p>
            )}
          </div>
        ))}
      </div>

      {/* Unassigned deliveries */}
      {fleet.unassigned.length > 0 && (
        <div className="mt-4 rounded-lg border border-red-500/35 bg-red-950/20 p-3 text-xs">
          <p className="font-semibold text-red-200">
            Unassigned deliveries ({fleet.unassigned.length})
          </p>
          <ul className="mt-1.5 space-y-1.5 text-[11px] text-red-100/90">
            {fleet.unassigned.map((u) => (
              <li key={u.delivery_id}>
                <span className="font-mono font-semibold">Delivery #{u.delivery_id}</span>{' '}
                {u.reason_codes.map((c) => (
                  <span
                    key={c}
                    className="mr-1 rounded border border-red-500/40 bg-red-500/15 px-1.5 py-0.5 font-mono text-[10px]"
                  >
                    {c}
                  </span>
                ))}
                <span className="block text-red-200/80">{u.reasons.join(' ')}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );

  return (
    <AppShell>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
            Fleet Optimizer
          </h1>
          <p className="mt-0.5 text-xs text-slate-400">
            Multi-delivery dispatch starting and ending at depot (return leg included)
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={running || selectedIds.length === 0}
            onClick={() => void handleOptimize()}
            className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400 disabled:opacity-50"
          >
            {running && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Optimize fleet
          </button>
        </div>
      </div>

      <div className="mb-4 flex flex-wrap items-center gap-3 text-xs">
        <span className="text-slate-300">
          {availableVehicleCount} vehicles available, {selectedIds.length} deliveries selected
        </span>
        {tooFewInputs && (
          <span className="rounded-lg border border-amber-500/40 bg-amber-950/25 px-3 py-1.5 text-amber-200">
            Too few inputs to show a difference
          </span>
        )}
      </div>

      {/* Controls & Deliveries */}
      <div className="mb-6 grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="space-y-4 rounded-xl border border-slate-800 bg-[#0f172a] p-4 lg:col-span-5">
          <LocationPicker
            idPrefix="depot"
            label="Depot location"
            value={depot}
            onChange={(next) => {
              setDepot(next);
              markStale();
            }}
          />

          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Mode</label>
              <select
                value={mode}
                onChange={(e) => {
                  setMode(e.target.value as OptimizeMode);
                  markStale();
                }}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"
              >
                {OPTIMIZE_MODE.map((m) => (
                  <option key={m} value={m}>
                    {m === 'compare'
                      ? 'Compare (Std vs EVer)'
                      : m === 'ever'
                        ? 'EVer'
                        : humanizeEnum(m)}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">Objective</label>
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
              <label className="mb-1 block text-[11px] text-slate-400">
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
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-white"
              />
            </div>
            <div>
              <label className="mb-1 block text-[11px] text-slate-400">
                Max solve (sec)
              </label>
              <input
                type="number"
                min={1}
                max={30}
                value={maxSolveSeconds}
                onChange={(e) => {
                  setMaxSolveSeconds(e.target.value);
                  markStale();
                }}
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-white"
              />
            </div>
          </div>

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
            Allow charging &amp; swap stops
          </label>
        </div>

        {/* Deliveries list + Add delivery */}
        <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4 lg:col-span-7">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">
              Deliveries ({selectedIds.length}/{deliveries.length} selected)
            </h2>
            <button
              type="button"
              onClick={() =>
                setSelectedIds(
                  selectedIds.length === deliveries.length
                    ? []
                    : deliveries.map((d) => d.id),
                )
              }
              className="text-xs text-cyan-300 hover:underline"
            >
              {selectedIds.length === deliveries.length ? 'Clear all' : 'Select all'}
            </button>
          </div>

          {deliveriesLoading ? (
            <LoadingState label="Loading deliveries..." />
          ) : deliveries.length === 0 ? (
            <EmptyState
              title="No deliveries queued"
              description="Add a delivery stop below to run fleet optimization."
            />
          ) : (
            <div className="max-h-52 space-y-1.5 overflow-y-auto pr-1">
              {deliveries.map((d) => {
                const checked = selectedIds.includes(d.id);
                return (
                  <div
                    key={d.id}
                    className={`flex items-center justify-between gap-3 rounded-lg border px-3 py-2 text-xs ${
                      checked
                        ? 'border-cyan-500/35 bg-cyan-950/15'
                        : 'border-slate-800 bg-[#0b1322]'
                    }`}
                  >
                    <label className="flex min-w-0 flex-1 cursor-pointer items-center gap-2.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={() => handleToggleDelivery(d.id)}
                        className="h-4 w-4 shrink-0 accent-cyan-500"
                      />
                      <div className="min-w-0">
                        <p className="truncate font-medium text-slate-100">
                          #{d.id} · {d.destination.label ?? 'Custom location'}
                        </p>
                        <p className="font-mono text-[10px] text-slate-400">
                          {d.payload_kg} kg · {humanizeEnum(d.priority)} · {d.service_minutes}m service
                        </p>
                      </div>
                    </label>
                    <button
                      type="button"
                      onClick={() => void handleDeleteDelivery(d.id)}
                      aria-label={`Delete delivery ${d.id}`}
                      className="rounded p-1 text-slate-400 hover:bg-red-950/40 hover:text-red-300"
                    >
                      <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {/* Add delivery inline form */}
          <div className="mt-4 border-t border-slate-800 pt-3">
            <p className="mb-2 text-xs font-medium text-slate-300">Add delivery</p>
            <div className="grid grid-cols-1 gap-2 sm:grid-cols-12">
              <select
                value={newDest.label ?? ''}
                onChange={(e) => {
                  const found = PLACE_PRESETS.find((p) => p.label === e.target.value);
                  if (found) setNewDest(found);
                }}
                className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white sm:col-span-5"
              >
                {PLACE_PRESETS.map((p) => (
                  <option key={p.label} value={p.label}>
                    {p.label}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                placeholder="kg"
                value={newPayload}
                onChange={(e) => setNewPayload(e.target.value)}
                className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-xs text-white sm:col-span-2"
              />
              <select
                value={newPriority}
                onChange={(e) => setNewPriority(e.target.value as Priority)}
                className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white sm:col-span-2"
              >
                {PRIORITY.map((p) => (
                  <option key={p} value={p}>
                    {humanizeEnum(p)}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                placeholder="min"
                value={newServiceMin}
                onChange={(e) => setNewServiceMin(e.target.value)}
                className="rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 font-mono text-xs text-white sm:col-span-1"
              />
              <button
                type="button"
                disabled={addingDelivery}
                onClick={() => void handleAddDelivery()}
                className="inline-flex items-center justify-center gap-1 rounded-lg border border-cyan-500/40 bg-cyan-500/15 px-3 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/25 sm:col-span-2"
              >
                <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                Add
              </button>
            </div>
          </div>
        </div>
      </div>

      {error && (
        <div className="mb-4">
          <ErrorState
            message={error.message}
            requestId={error.requestId}
            onRetry={() => void handleOptimize()}
          />
        </div>
      )}

      {needsReoptimize && (
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/40 bg-amber-950/30 px-4 py-2.5 text-xs text-amber-100">
          <span>
            Station availability override changed ({overriddenIds.length} marked unavailable). Re-optimize to run Scenario B routing.
          </span>
          <button
            type="button"
            onClick={() => void handleOptimize()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-amber-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-amber-400"
          >
            <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
            Re-optimize
          </button>
        </div>
      )}

      {isStale && lastOptimizeResult && !needsReoptimize && (
        <div className="mb-4">
          <StaleBanner onRerun={() => void handleOptimize()} />
        </div>
      )}

      {/* Map + Results */}
      <div className="space-y-5">
        <div className="space-y-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-sm font-semibold text-white">
                Multi-vehicle route map
              </h2>
              {lastOptimizeResult && (
                <>
                  <DemoDataBadge source={lastOptimizeResult.data_source} compact />
                  {lastOptimizeResult.matrix_source === 'haversine' && (
                    <EstimatedDistanceBadge label="Matrix: haversine (estimated)" />
                  )}
                  <span className="font-mono text-[11px] text-slate-400">
                    Status: {humanizeEnum(lastOptimizeResult.status)}
                  </span>
                </>
              )}
            </div>

            {lastOptimizeResult?.results.standard &&
              lastOptimizeResult?.results.ever && (
                <div className="flex items-center gap-1 rounded-lg bg-[#0f172a] p-0.5 text-xs">
                  <button
                    type="button"
                    onClick={() => setActiveMapSet('ever')}
                    className={`rounded-md px-3 py-1 font-medium ${
                      activeMapSet === 'ever'
                        ? 'bg-cyan-500/20 text-cyan-200'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    EVer routes
                  </button>
                  <button
                    type="button"
                    onClick={() => setActiveMapSet('standard')}
                    className={`rounded-md px-3 py-1 font-medium ${
                      activeMapSet === 'standard'
                        ? 'bg-slate-700 text-white'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Standard routes
                  </button>
                </div>
              )}
          </div>

          <p className="text-[11px] text-slate-400">
            Click any station marker on the map to toggle its availability override (Scenario B) and re-optimize.
          </p>

          <RouteMap
            depot={depot}
            multiRoutes={multiRouteLayers}
                matrixSource={lastOptimizeResult?.matrix_source}
            chargingStops={activeChargingStops}
            stations={stations}
            overriddenIds={overriddenIds}
            onToggleStationUnavailable={handleToggleStationUnavailable}
            heightClass="h-[400px]"
          />
        </div>

        {lastOptimizeResult && (
          <>
            {/* Warnings */}
            {lastOptimizeResult.warnings.length > 0 && (
              <div className="rounded-xl border border-amber-500/30 bg-amber-950/20 p-3.5 text-xs text-amber-200">
                <div className="flex items-center gap-2 font-semibold">
                  <AlertTriangle className="h-4 w-4" aria-hidden="true" />
                  Optimizer notes
                </div>
                <ul className="mt-1 space-y-0.5 text-[11px]">
                  {lastOptimizeResult.warnings.map((w, i) => (
                    <li key={i}>· {w}</li>
                  ))}
                </ul>
              </div>
            )}

            {/* Comparison deltas & "what changed" */}
            {lastOptimizeResult.comparison && (
              <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-sm font-semibold text-white">
                    What changed: EVer vs Standard
                  </h2>
                  <HeuristicWearNote />
                </div>
                {(() => {
                  const comparison = lastOptimizeResult.comparison!;
                  const standard = lastOptimizeResult.results.standard?.routes ?? [];
                  const ever = lastOptimizeResult.results.ever?.routes ?? [];
                  const standardOwner = new Map<number, number>();
                  const everOwner = new Map<number, number>();
                  standard.forEach((route) => route.delivery_ids.forEach((id) => standardOwner.set(id, route.vehicle_id)));
                  ever.forEach((route) => route.delivery_ids.forEach((id) => everOwner.set(id, route.vehicle_id)));
                  const moved = [...new Set([...standardOwner.keys(), ...everOwner.keys()])].flatMap((id) => {
                    const from = standardOwner.get(id); const to = everOwner.get(id);
                    return from !== undefined && to !== undefined && from !== to ? [{ id, from, to }] : [];
                  });
                  const changed = comparison.changed_vehicle_ids.length > 0 || moved.length > 0 || comparison.delta_total_inr !== 0 || comparison.delta_relative_wear !== 0 || comparison.delta_minutes !== 0;
                  const standardTotal = lastOptimizeResult.results.standard?.summary.total_inr ?? null;
                  const sameAssignment = comparison.changed_vehicle_ids.length === 0 && standardTotal !== null && Math.abs(comparison.delta_total_inr) < 0.005 * Math.abs(standardTotal);
                  const fmtCost = comparison.delta_total_inr < 0 ? `saves ${fmtInr(Math.abs(comparison.delta_total_inr), 2)}` : comparison.delta_total_inr > 0 ? `+${fmtInr(comparison.delta_total_inr, 2)}` : fmtInr(0, 2);
                  const fmtWear = comparison.delta_relative_wear < 0 ? `wear −${Math.abs(comparison.delta_relative_wear).toFixed(2)}` : comparison.delta_relative_wear > 0 ? `+${comparison.delta_relative_wear.toFixed(2)}` : '0.00';
                  const fmtTime = comparison.delta_minutes < 0 ? `faster by ${Math.abs(comparison.delta_minutes).toFixed(1)} min` : comparison.delta_minutes > 0 ? `+${comparison.delta_minutes.toFixed(1)} min` : '0 min';
                  return sameAssignment ? <p className="rounded-lg bg-white/5 p-3 text-xs text-slate-300">Same assignment: no meaningful difference for this input</p> : !changed ? <p className="rounded-lg bg-white/5 p-3 text-xs text-slate-300">No difference for this input</p> : <>
                    <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="rounded-lg bg-[#0b1322] p-3">
                    <p className="text-[11px] text-slate-400">EVision − Standard total cost</p>
                    <p className={`mt-0.5 font-mono text-base font-semibold tabular-nums ${comparison.delta_total_inr < 0 ? 'text-emerald-300' : comparison.delta_total_inr > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {fmtCost}
                    </p>
                  </div>
                  <div className="rounded-lg bg-[#0b1322] p-3">
                    <p className="text-[11px] text-slate-400">EVision − Standard relative wear</p>
                    <p className={`mt-0.5 font-mono text-base font-semibold tabular-nums ${comparison.delta_relative_wear < 0 ? 'text-emerald-300' : comparison.delta_relative_wear > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {fmtWear}
                    </p>
                  </div>
                  <div className="rounded-lg bg-[#0b1322] p-3">
                    <p className="text-[11px] text-slate-400">EVision − Standard duration</p>
                    <p className={`mt-0.5 font-mono text-base font-semibold tabular-nums ${comparison.delta_minutes < 0 ? 'text-emerald-300' : comparison.delta_minutes > 0 ? 'text-amber-200' : 'text-white'}`}>
                      {fmtTime}
                    </p>
                  </div>
                </div>
                <ul className="mt-3 space-y-1 text-xs text-slate-300">
                  {comparison.explanations.map((e, i) => (
                    <li key={i}>· {e}</li>
                  ))}
                </ul>
                {moved.length > 0 && <div className="mt-3"><h3 className="text-xs font-semibold text-slate-200">Moved deliveries</h3><ul className="mt-1 space-y-1 text-[11px] text-slate-300">{moved.map(({id,from,to}) => <li key={id}>Delivery #{id} moved from {vehicleMap.get(from) ?? `EV-${String(from).padStart(2,'0')}`} to {vehicleMap.get(to) ?? `EV-${String(to).padStart(2,'0')}`}</li>)}</ul></div>}
                  </>;
                })()}
              </div>
            )}

            {/* Side-by-side results */}
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              {lastOptimizeResult.results.standard &&
                renderSummaryColumn('Standard baseline', lastOptimizeResult.results.standard)}
              {lastOptimizeResult.results.ever &&
                renderSummaryColumn('EVer optimizer', lastOptimizeResult.results.ever)}
            </div>

            {/* Advisor option table for swap stop route */}
            {advisorFromFleet && (
              <DecisionCard
                advisor={advisorFromFleet}
                title="Swap / Charge Stop Energy Advisor"
              />
            )}
          </>
        )}
      </div>

    </AppShell>
  );
}
