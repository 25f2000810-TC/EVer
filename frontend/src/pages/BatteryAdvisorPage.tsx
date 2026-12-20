import { useEffect, useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { BatteryCharging } from 'lucide-react';
import type { BreakevenResponse } from '@/types/api';
import { useApp } from '@/app/providers';
import { advisorService } from '@/services/advisorService';
import {
  fmtCo2,
  fmtInr,
  fmtNumber,
  fmtPercent,
} from '@/utils/format';
import { AppShell } from '@/components/layout/AppShell';
import {
  HeuristicWearNote,
  LedgerAssumptionsTooltip,
} from '@/components/common/Badges';
import {
  EmptyState,
  ErrorState,
  LoadingState,
} from '@/components/common/StateViews';
import { DecisionCard } from '@/components/route/DecisionCard';

export function BatteryAdvisorPage() {
  const [searchParams] = useSearchParams();
  const requestedVehicleId = Number(searchParams.get('vehicle_id'));
  const { vehicles, lastRouteResult, lastOptimizeResult, setLastRouteResult, showToast } = useApp();
  const [runningScenario, setRunningScenario] = useState(false);
  const [selectedVehicleId, setSelectedVehicleId] = useState<number>(
    requestedVehicleId || lastRouteResult?.recommended_vehicle_id || lastOptimizeResult?.results.ever?.routes[0]?.vehicle_id || vehicles[0]?.id || 1,
  );
  const [dailyKm, setDailyKm] = useState<number>(96);
  const [data, setData] = useState<BreakevenResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (vehicles.length > 0 && !vehicles.some((v) => v.id === selectedVehicleId)) {
      setSelectedVehicleId(vehicles[0].id);
    }
  }, [vehicles, selectedVehicleId]);

  useEffect(() => {
    if (requestedVehicleId && vehicles.some((v) => v.id === requestedVehicleId)) setSelectedVehicleId(requestedVehicleId);
    else if (lastRouteResult?.recommended_vehicle_id != null) setSelectedVehicleId(lastRouteResult.recommended_vehicle_id);
    else if (lastOptimizeResult?.results.ever?.routes[0]) setSelectedVehicleId(lastOptimizeResult.results.ever.routes[0].vehicle_id);
  }, [requestedVehicleId, vehicles, lastRouteResult?.recommended_vehicle_id, lastOptimizeResult]);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const res = await advisorService.breakeven(selectedVehicleId, 40, 200);
        if (!active) return;
        setData(res);
      } catch (err) {
        if (!active) return;
        setError(
          err instanceof Error ? err.message : 'Unable to load break-even curve.',
        );
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [selectedVehicleId]);

  const chartData = useMemo(() => {
    if (!data) return [];
    return data.km.map((kmVal, idx) => ({
      km: kmVal,
      charge: data.charge_inr_per_km[idx] ?? null,
      swap: data.swap_inr_per_km[idx] ?? null,
    }));
  }, [data]);

  const nearestPoint = useMemo(() => {
    if (!chartData.length) return null;
    return chartData.reduce((best, curr) =>
      Math.abs(curr.km - dailyKm) < Math.abs(best.km - dailyKm) ? curr : best,
    );
  }, [chartData, dailyKm]);

  const activeVehicle = vehicles.find((v) => v.id === selectedVehicleId) ?? null;
  const activeRouteSource = useMemo(() => {
    const everRoutes = lastOptimizeResult?.results.ever?.routes ?? [];
    const selectedRoute = lastRouteResult?.vehicle_rankings.find((r) => r.vehicle_id === selectedVehicleId);
    const selectedFleetRoute = everRoutes.find((r) => r.vehicle_id === selectedVehicleId);
    if (lastRouteResult?.recommended_vehicle_id === selectedVehicleId) {
      const rv = vehicles.find((v) => v.id === selectedVehicleId);
      return {
        advisor: selectedRoute?.energy_advisor ?? lastRouteResult.energy_advisor,
        ledger: lastRouteResult.ledger,
        wear: lastRouteResult.battery_life,
        energy: lastRouteResult.energy,
        label: rv ? `${rv.display_name} · Single route` : 'Latest single route',
      };
    }
    if (selectedRoute) {
      const rv = vehicles.find((v) => v.id === selectedVehicleId);
      return {
        advisor: selectedRoute.energy_advisor ?? null,
        ledger: [selectedRoute.energy_inr, selectedRoute.wear_cost_inr, selectedRoute.time_inr, selectedRoute.late_penalty_inr, selectedRoute.total_inr, selectedRoute.co2_g].some((value) => value != null) ? {
          energy_inr: selectedRoute.energy_inr ?? null, wear_inr: selectedRoute.wear_cost_inr ?? null,
          time_inr: selectedRoute.time_inr ?? null, late_penalty_inr: selectedRoute.late_penalty_inr ?? null,
          total_inr: selectedRoute.total_inr, co2_g: selectedRoute.co2_g ?? null,
          assumptions_version: selectedRoute.energy_advisor?.assumptions_version ?? '',
        } : null,
        wear: null,
        energy: { arrival_soc_percent: selectedRoute.arrival_soc_percent ?? null, reserve_soc_percent: selectedRoute.reserve_soc_percent ?? null },
        label: rv ? `${rv.display_name} · Single route` : 'Latest single route',
      };
    }
    if (selectedFleetRoute) {
      const rv = vehicles.find((v) => v.id === selectedVehicleId);
      return {
        advisor: selectedFleetRoute.energy_advisor,
        ledger: selectedFleetRoute.ledger,
        wear: selectedFleetRoute.battery_life,
        energy: selectedFleetRoute.energy,
        label: rv ? `${rv.display_name} · Fleet route` : 'Latest fleet route',
      };
    }
    return {
      advisor: null, ledger: null, wear: null, energy: null, label: activeVehicle?.display_name ?? `Vehicle #${selectedVehicleId}`,
    };
  }, [lastRouteResult, lastOptimizeResult, selectedVehicleId, vehicles, activeVehicle]);

  const stationLabel = (stationId: string | null) => {
    if (!stationId) return '';
    const nearby = lastRouteResult?.nearby_stations?.find((s) => s.id === stationId);
    const stopFromRoute = lastRouteResult?.charging_stops?.find((s) => s.station_id === stationId);
    const stopFromFleet = lastOptimizeResult?.results.ever?.routes.flatMap((r) => r.charging_stops ?? []).find((s) => s.station_id === stationId)
      ?? lastOptimizeResult?.results.standard?.routes.flatMap((r) => r.charging_stops ?? []).find((s) => s.station_id === stationId);
    return ` at ${nearby?.name ?? stopFromRoute?.name ?? stopFromFleet?.name ?? stationId}`;
  };
  const optionLabel = (type: string) => type === 'swap' ? 'Swap (replace battery)' : type === 'charge' ? 'Charge' : type === 'continue' ? 'Continue' : type;
  const advisorOptions = activeRouteSource.advisor?.options ?? [];
  const feasibleOptions = advisorOptions.filter((option) => option.feasible).sort((a,b)=>a.total_inr-b.total_inr);
  const verdictChosen = feasibleOptions.find(option=>option.type===activeRouteSource.advisor?.chosen) ?? feasibleOptions[0];
  const verdictRunnerUp = feasibleOptions.find(option=>option!==verdictChosen);
  const noStopNeeded = activeRouteSource.advisor?.required === false;
  const verdictLine = noStopNeeded
    ? `Continue: no energy stop needed (arrives at ${fmtPercent(activeRouteSource.energy?.arrival_soc_percent, 1)} vs ${fmtPercent(activeRouteSource.energy?.reserve_soc_percent, 1)} reserve)`
    : verdictChosen
      ? verdictRunnerUp
        ? `${optionLabel(verdictChosen.type)}${stationLabel(verdictChosen.station_id)} is ₹${Math.abs(verdictChosen.total_inr - verdictRunnerUp.total_inr).toFixed(2)} cheaper and ${Math.abs(verdictChosen.added_time_minutes - verdictRunnerUp.added_time_minutes).toFixed(1)} min ${verdictChosen.added_time_minutes <= verdictRunnerUp.added_time_minutes ? 'faster' : 'slower'} than ${optionLabel(verdictRunnerUp.type)}`
        : `${optionLabel(verdictChosen.type)}${stationLabel(verdictChosen.station_id)} selected; no other feasible option was returned`
      : null;

  const runScenarioC = async () => {
    setRunningScenario(true);
    try {
      const scenarios = await advisorService.scenarios();
      const scenario = scenarios.items.find((item) => item.id === 'C');
      if (!scenario?.route_request) throw new Error('Scenario C route request is unavailable.');
      const result = await (await import('@/services/optimizationService')).optimizationService.recommendRoute(scenario.route_request);
      setLastRouteResult(result);
      if (result.recommended_vehicle_id != null) setSelectedVehicleId(result.recommended_vehicle_id);
    } catch (err) {
      showToast(err instanceof Error ? err.message : 'Scenario C could not run.', 'error');
    } finally { setRunningScenario(false); }
  };

  return (
    <AppShell>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <BatteryCharging className="h-5 w-5 text-cyan-400" aria-hidden="true" />
            <h1 className="text-xl font-bold tracking-tight text-white sm:text-2xl">
              Battery Advisor
            </h1>
          </div>
          <p className="mt-0.5 text-xs text-slate-400">
            Plug-in charge vs battery swap break-even analysis and route cost ledger
          </p>
        </div>
        <HeuristicWearNote />
      </div>

      {/* Controls */}
      <div className="mb-5 grid grid-cols-1 gap-4 rounded-xl border border-slate-800 bg-[#0f172a] p-4 md:grid-cols-12">
        <div className="md:col-span-5">
          <label
            htmlFor="advisor-vehicle"
            className="mb-1.5 block text-xs font-medium text-slate-300"
          >
            Select vehicle (hardware capability shown)
          </label>
          <select
            id="advisor-vehicle"
            value={selectedVehicleId}
            onChange={(e) => setSelectedVehicleId(Number(e.target.value))}
            className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-3 py-2 text-xs text-white"
          >
            {vehicles.length === 0 ? (
              <option value={1}>No vehicles in garage</option>
            ) : (
              vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.display_name} · SoH {fmtPercent(v.soh_percent, 0)} ·{' '}
                  {v.swap_compatible ? 'Plug-in & swap capable' : 'Plug-in only'}
                </option>
              ))
            )}
          </select>
        </div>

        <div className="md:col-span-7">
          <div className="mb-1.5 flex items-center justify-between text-xs">
            <label htmlFor="daily-km-slider" className="font-medium text-slate-300">
              Daily utilization marker
            </label>
            <span className="font-mono font-semibold tabular-nums text-cyan-300">
              {dailyKm} km / day
            </span>
          </div>
          <input
            id="daily-km-slider"
            type="range"
            min={40}
            max={200}
            step={8}
            value={dailyKm}
            onChange={(e) => setDailyKm(Number(e.target.value))}
            className="w-full accent-cyan-500"
          />
          <div className="mt-1 flex justify-between font-mono text-[10px] text-slate-500">
            <span>40 km</span>
            <span>120 km</span>
            <span>200 km</span>
          </div>
        </div>
      </div>

      <section className="mb-5 rounded-xl border border-cyan-300/30 bg-cyan-950/25 p-4" aria-label="Battery advisor verdict">
        <p className="text-xs font-semibold uppercase tracking-wide text-cyan-200">Verdict · {activeRouteSource.label}</p>
        {verdictLine ? (
          <p className="mt-1 text-base font-semibold text-white">{verdictLine}</p>
        ) : (
          <p className="mt-1 text-sm text-slate-200">No route advisor result is available yet.</p>
        )}
        {verdictLine && verdictChosen && !noStopNeeded && (
          <p className="mt-1 text-xs text-slate-300">Total {fmtInr(verdictChosen.total_inr,2)} · +{fmtNumber(verdictChosen.added_time_minutes,1,' min')} · {fmtCo2(verdictChosen.co2_g)} · stranding risk {verdictChosen.stranding_risk == null ? 'Unknown' : fmtPercent(verdictChosen.stranding_risk*100,1)}</p>
        )}
        {advisorOptions.filter(option=>!option.feasible).length > 0 && (
          <div className="mt-2 flex flex-wrap gap-2">
            {advisorOptions.filter(option=>!option.feasible).map((option,i)=><span key={`${option.type}-${i}`} className="rounded-full border border-rose-400/40 bg-rose-950/30 px-2.5 py-1 text-[11px] text-rose-100">{optionLabel(option.type)}{stationLabel(option.station_id)}: {option.reject_reason || option.reject_reason_code || 'No rejection detail returned.'}</span>)}
          </div>
        )}
        {!activeRouteSource.advisor && <button type="button" disabled={runningScenario} onClick={()=>void runScenarioC()} className="mt-2 rounded-lg bg-cyan-400 px-3 py-2 text-xs font-semibold text-slate-950">{runningScenario?'Running Scenario C…':'Run Scenario C'}</button>}
      </section>

      {/* Break-even Chart */}
      <div className="mb-6 rounded-xl border border-slate-800 bg-[#0f172a] p-5">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-white">
              Charge vs Swap Cost per km (₹/km)
            </h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Cost per km by daily distance for the selected vehicle.
            </p>
          </div>
          {data && <LedgerAssumptionsTooltip version={data.assumptions_version} />}
        </div>

        {loading ? (
          <LoadingState label="Loading break-even curve..." />
        ) : error ? (
          <ErrorState message={error} />
        ) : (
          <>
            <div className="h-[320px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={chartData}
                  margin={{ top: 26, right: 20, left: 4, bottom: 12 }}
                >
                  <CartesianGrid stroke="rgba(148,163,184,0.12)" strokeDasharray="3 3" />
                  <XAxis
                    dataKey="km"
                    stroke="#94a3b8"
                    fontSize={11}
                    tickFormatter={(v) => `${v} km`}
                  />
                  <YAxis
                    stroke="#94a3b8"
                    fontSize={11}
                    domain={['dataMin', 'dataMax']}
                    tickFormatter={(v) => `₹${v}`}
                  />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#0b1322',
                      border: '1px solid rgba(148,163,184,0.28)',
                      borderRadius: '8px',
                      fontSize: '12px',
                      color: '#f1f5f9',
                    }}
                    formatter={(val, name) => [
                      val !== undefined && val !== null
                        ? `₹${Number(val).toFixed(3)}/km`
                        : 'Unknown',
                      name === 'charge' ? 'Plug-in charge' : 'Battery swap',
                    ]}
                    labelFormatter={(label) => `Daily distance: ${label} km`}
                  />
                  <Legend
                    wrapperStyle={{ fontSize: '12px', color: '#cbd5e1' }}
                    formatter={(val) =>
                      val === 'charge' ? 'Plug-in charge (₹/km)' : 'Battery swap (₹/km)'
                    }
                  />
                  {data?.crossover_km !== null && data?.crossover_km !== undefined && (
                    <ReferenceLine
                      x={data.crossover_km}
                      stroke="#f59e0b"
                      strokeDasharray="5 5"
                      label={{
                        value: `Crossover ${data.crossover_km} km`,
                        position: 'top',
                        fill: '#fcd34d',
                        fontSize: 11,
                      }}
                    />
                  )}
                  <ReferenceLine
                    x={dailyKm}
                    stroke="#d6b56d"
                    strokeOpacity={0.75}
                    label={{
                      value: `Selected ${dailyKm} km`,
                      position: 'insideTopLeft',
                      offset: 8,
                      fill: '#7dd3fc',
                      fontSize: 11,
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="charge"
                    stroke="#38c987"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 5 }}
                    connectNulls
                  />
                  <Line
                    type="monotone"
                    dataKey="swap"
                    stroke="#d6b56d"
                    strokeWidth={2.5}
                    dot={false}
                    activeDot={{ r: 5 }}
                    connectNulls
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {nearestPoint && nearestPoint.charge != null && nearestPoint.swap != null && (
              <p className="mt-2 text-xs text-slate-300">
                At {nearestPoint.km} km/day, {nearestPoint.charge <= nearestPoint.swap ? 'charge' : 'swap'} is cheaper by ₹{Math.abs(nearestPoint.charge-nearestPoint.swap).toFixed(3)}/km.
              </p>
            )}
            {data?.crossover_km !== null && data?.crossover_km !== undefined && (
              <p className="mt-1 text-xs text-slate-300">
                Crossover point at {data.crossover_km} km/day for {activeVehicle?.display_name ?? `Vehicle #${data.vehicle_id}`}.
              </p>
            )}
            {data && data.crossover_km == null && data.crossover_reason && (
              <p className="mt-1 text-xs text-slate-300">{data.crossover_reason}</p>
            )}

            {nearestPoint && (
              <div className="mt-4 grid grid-cols-1 gap-3 border-t border-slate-800 pt-4 text-xs sm:grid-cols-3">
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">
                    Charge @ {nearestPoint.km} km
                  </p>
                  <p className="mt-0.5 font-mono text-base font-semibold tabular-nums text-cyan-300">
                    {nearestPoint.charge !== null
                      ? `₹${nearestPoint.charge.toFixed(3)} / km`
                      : 'Unknown'}
                  </p>
                </div>
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">
                    Swap @ {nearestPoint.km} km
                  </p>
                  <p className="mt-0.5 font-mono text-base font-semibold tabular-nums text-violet-300">
                    {nearestPoint.swap !== null
                      ? `₹${nearestPoint.swap.toFixed(3)} / km`
                      : 'Unknown'}
                  </p>
                </div>
                <div className="rounded-lg bg-[#0b1322] p-3">
                  <p className="text-[11px] text-slate-400">Crossover threshold</p>
                  <p className="mt-0.5 font-mono text-base font-semibold tabular-nums text-amber-300">
                    {data?.crossover_km !== null && data?.crossover_km !== undefined
                      ? `${data.crossover_km} km`
                      : 'None in range'}
                  </p>
                </div>
              </div>
            )}
          </>
        )}
      </div>

      {!activeRouteSource.advisor && !loading && data && nearestPoint && (
        <section className="mb-6 rounded-xl border border-cyan-300/25 bg-cyan-950/20 p-4">
          <h2 className="text-sm font-semibold text-cyan-100">Recommendation at {nearestPoint.km} km/day</h2>
          {nearestPoint.charge != null && nearestPoint.swap != null ? <>
            <p className="mt-2 text-sm text-white">{nearestPoint.charge <= nearestPoint.swap ? 'Plug-in charging is lower cost' : 'Battery swapping is lower cost'} under the current cost assumptions.</p>
            <p className="mt-1 text-xs text-slate-300">Charging: {fmtInr(nearestPoint.charge,3)}/km · Swap: {fmtInr(nearestPoint.swap,3)}/km · Difference: {fmtInr(Math.abs(nearestPoint.charge-nearestPoint.swap),3)}/km. {data.crossover_km != null ? `The modeled break-even is ${data.crossover_km} km/day; ${nearestPoint.km < data.crossover_km ? 'this utilization is below it' : 'this utilization is above it'}.` : data.crossover_reason}</p>
            <p className="mt-1 text-xs text-amber-200">This is a cost-model conclusion, not a vehicle route feasibility check. Run Scenario C to compare route energy, reserve, charging time, and swap eligibility.</p>
          </> : <p className="mt-2 text-xs text-amber-100">A reliable cost comparison is unavailable because one or both cost estimates are missing.</p>}
        </section>
      )}

      {activeRouteSource.advisor && (
        <section className="mb-6 rounded-xl border border-amber-300/20 bg-amber-950/15 p-4">
          <h2 className="text-sm font-semibold text-amber-100">Why this action is recommended</h2>
          {(() => {
            const advisor = activeRouteSource.advisor;
            const chosen = advisor.options.find((option) => option.type === advisor.chosen && option.feasible);
            const continuation = advisor.options.find((option) => option.type === 'continue');
            const charging = advisor.options.filter((option) => option.type === 'charge');
            const reasons: string[] = [];
            if (advisor.required && continuation && !continuation.feasible) {
              reasons.push(`Continuing without a stop is not feasible: ${continuation.reject_reason || 'the estimated route would breach the battery reserve.'}`);
            }
            if (advisor.chosen === 'swap' && chosen) {
              const feasibleCharge = charging.filter((option) => option.feasible);
              if (!feasibleCharge.length) {
                reasons.push(charging.length
                  ? `Plug-in charging is not a feasible alternative: ${charging.map((option) => option.reject_reason || 'a required charging condition is not met').join('; ')}.`
                  : 'No plug-in charging stations were returned for this route.');
              } else {
                const cheapestCharge = feasibleCharge.reduce((best, option) => option.total_inr < best.total_inr ? option : best);
                reasons.push(`Swap is selected because its estimated total is ${fmtInr(chosen.total_inr, 2)} versus ${fmtInr(cheapestCharge.total_inr, 2)} for the lowest-cost feasible charge option${chosen.total_inr <= cheapestCharge.total_inr ? '' : `; swap costs ${fmtInr(chosen.total_inr - cheapestCharge.total_inr, 2)} more but wins under the selected objective`}.`);
              }
            } else if (advisor.chosen === 'charge' && chosen) {
              reasons.push(`A compatible charging stop is feasible and has an estimated total of ${fmtInr(chosen.total_inr, 2)}. ${advisor.required ? 'A stop is required to preserve the reserve.' : 'It is the lowest-cost feasible action under the selected objective.'}`);
            } else if (advisor.chosen === 'continue') {
              reasons.push('The route can continue while meeting the configured battery reserve and estimated stranding-risk threshold.');
            }
            return <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-amber-50/85">{(reasons.length ? reasons : ['No feasible action was returned. Review the rejected options and their reasons below.']).map((reason, index) => <li key={index}>{reason}</li>)}</ul>;
          })()}
        </section>
      )}

      {/* Selected route decision table & ledger */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        <div className="lg:col-span-8">
          {activeRouteSource.advisor ? (
            <DecisionCard
              advisor={activeRouteSource.advisor}
              title={`Energy Advisor decision table (${activeRouteSource.label})`}
            />
          ) : (
            lastRouteResult || lastOptimizeResult ? <EmptyState
              title="No energy options returned for this vehicle"
              description={`The latest result has no advisor options for ${activeRouteSource.label}. Select a vehicle with a returned route or run Scenario C.`}
            /> : <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-5 text-center">
              <h3 className="text-sm font-semibold text-white">No route result yet</h3>
              <p className="mt-1 text-xs text-slate-400">Run the long haul scenario to populate the selected vehicle’s decision and ledger.</p>
              <button type="button" disabled={runningScenario} onClick={() => void runScenarioC()} className="mt-3 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 disabled:opacity-50">{runningScenario ? 'Running Scenario C…' : 'Run Scenario C'}</button>
            </div>
          )}
        </div>

        <div className="space-y-4 lg:col-span-4">
          <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">INR &amp; CO₂ Ledger · {activeRouteSource.label}</h3>
              {activeRouteSource.ledger?.assumptions_version && (
                <LedgerAssumptionsTooltip
                  version={activeRouteSource.ledger.assumptions_version}
                />
              )}
            </div>
            {activeRouteSource.ledger ? (
              <dl className="divide-y divide-slate-800/80 font-mono text-xs tabular-nums">
                <div className="flex justify-between py-2">
                  <dt className="font-sans text-slate-400">Energy cost</dt>
                  <dd className="text-slate-100">
                    {fmtInr(activeRouteSource.ledger.energy_inr, 2)}
                  </dd>
                </div>
                <div className="flex justify-between py-2">
                  <dt className="font-sans text-slate-400">Estimated wear cost</dt>
                  <dd className="text-amber-200">
                    {fmtInr(activeRouteSource.ledger.wear_inr, 2)}
                  </dd>
                </div>
                <div className="flex justify-between py-2">
                  <dt className="font-sans text-slate-400">Time cost</dt>
                  <dd className="text-slate-100">
                    {fmtInr(activeRouteSource.ledger.time_inr, 2)}
                  </dd>
                </div>
                <div className="flex justify-between py-2">
                  <dt className="font-sans text-slate-400">Late penalty</dt>
                  <dd className="text-slate-100">
                    {fmtInr(activeRouteSource.ledger.late_penalty_inr, 2)}
                  </dd>
                </div>
                <div className="flex justify-between py-2 text-sm font-semibold">
                  <dt className="font-sans text-white">Total cost</dt>
                  <dd className="text-cyan-300">
                    {activeRouteSource.ledger.total_inr != null
                      ? fmtInr(activeRouteSource.ledger.total_inr, 2)
                      : [activeRouteSource.ledger.energy_inr, activeRouteSource.ledger.wear_inr, activeRouteSource.ledger.time_inr, activeRouteSource.ledger.late_penalty_inr].every((v) => v != null)
                        ? <>{fmtInr((activeRouteSource.ledger.energy_inr ?? 0) + (activeRouteSource.ledger.wear_inr ?? 0) + (activeRouteSource.ledger.time_inr ?? 0) + (activeRouteSource.ledger.late_penalty_inr ?? 0), 2)} <span className="font-sans text-[10px] font-normal text-slate-400">sum of listed components</span></>
                        : 'Unknown'}
                  </dd>
                </div>
                <div className="flex justify-between py-2">
                  <dt className="font-sans text-slate-400">Estimated CO₂</dt>
                  <dd className="text-emerald-300">
                    {fmtCo2(activeRouteSource.ledger.co2_g)}
                  </dd>
                </div>
              </dl>
            ) : (
              <p className="text-xs text-slate-400">
                No ledger was returned for this vehicle and route.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-amber-500/25 bg-amber-950/15 p-4 text-xs">
            <h3 className="font-semibold text-amber-200">
              How BatteryLife wear is explained
            </h3>
            <p className="mt-1.5 leading-relaxed text-slate-300">
              {activeRouteSource.wear?.explanation ??
                'EVer incorporates a relative wear score as a heuristic proxy when ranking vehicles and comparing routes. It is not a measured battery degradation percentage or a replacement for BMS telemetry.'}
            </p>
            {activeRouteSource.wear && (
              <p className="mt-2 font-mono text-[11px] text-amber-200">
                Latest score: {fmtNumber(activeRouteSource.wear.relative_wear_score, 2)} (heuristic)
              </p>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  );
}
