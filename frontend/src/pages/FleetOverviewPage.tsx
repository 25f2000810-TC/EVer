import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Bar, BarChart, CartesianGrid, Cell, LabelList, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { AnalyticsFleetResponse, Scenario, Vehicle } from '@/types/api';
import { useApp } from '@/app/providers';
import { advisorService } from '@/services/advisorService';
import { optimizationService } from '@/services/optimizationService';
import { vehicleService } from '@/services/vehicleService';
import { AppShell } from '@/components/layout/AppShell';
import { DemoDataBadge, HeuristicWearNote, LedgerAssumptionsTooltip } from '@/components/common/Badges';
import { ErrorState, LoadingState } from '@/components/common/StateViews';
import { fmtCo2, fmtInr, fmtNumber, fmtPercent } from '@/utils/format';

const ROUTE_COLORS = ['#FFE600', '#FF6D00', '#76FF03', '#00E5FF', '#FF1744'];

function makeVehicleTick(rows: { display_name: string; used: boolean }[]) {
  return function VehicleTick(props: any) {
    const { x = 0, y = 0, payload } = props as { x?: number | string; y?: number | string; payload?: { value?: string } };
    const row = rows.find((r) => r.display_name === payload?.value);
    return (
      <g transform={`translate(${x},${y})`}>
        <text x={0} y={0} dy={12} textAnchor="middle" fill="#d4cbaa" fontSize={10}>{payload?.value}</text>
        {row && !row.used && <text x={0} y={0} dy={24} textAnchor="middle" fill="#64748b" fontSize={9}>unused</text>}
      </g>
    );
  };
}

const coverage = [
  ['Vehicle-to-delivery assignment', '/fleet-optimizer'],
  ['Efficient routes', '/route-planner'],
  ['Charging schedules', '/charging'],
  ['Fleet energy consumption', '#energy'],
  ['Battery utilization', '#battery'],
  ['Charging efficiency', '#charging'],
] as const;

function Metric({ label, value }: { label: string; value: string }) {
  return <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-3"><p className="text-[11px] text-slate-400">{label}</p><p className="mt-1 text-lg font-semibold tabular-nums text-white">{value}</p></div>;
}

export function FleetOverviewPage() {
  const { lastOptimizeResult, setLastOptimizeResult } = useApp();
  const [data, setData] = useState<AnalyticsFleetResponse | null>(null);
  const [fleetVehicles, setFleetVehicles] = useState<Vehicle[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [running, setRunning] = useState(false);
  const load = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [analytics, vehicleRes] = await Promise.all([advisorService.analytics(), vehicleService.list()]);
      setData(analytics);
      setFleetVehicles(vehicleRes.items);
    } catch (e) { setError(e instanceof Error ? e.message : 'Fleet overview unavailable.'); }
    finally { setLoading(false); }
  }, []);
  useEffect(() => { void load(); }, [load]);
  useEffect(() => { const refresh = () => void load(); window.addEventListener('evision:analytics-updated', refresh); return () => window.removeEventListener('evision:analytics-updated', refresh); }, [load]);

  const runScenarioA = async (scenario?: Scenario) => {
    setRunning(true);
    try {
      const chosen = scenario ?? (await advisorService.scenarios()).items.find((s) => s.id === 'A');
      if (!chosen?.optimize_request) throw new Error('Scenario A is unavailable.');
      setLastOptimizeResult(await optimizationService.optimizeFleet(chosen.optimize_request));
      await load();
    } catch (e) { setError(e instanceof Error ? e.message : 'Fleet optimization failed.'); }
    finally { setRunning(false); }
  };

  const energyRows = useMemo(() => {
    if (!data) return [];
    const byId = new Map(data.energy.by_vehicle.map((v) => [v.vehicle_id, v]));
    const rows = fleetVehicles.map((v) => {
      const a = byId.get(v.id);
      return { vehicle_id: v.id, display_name: v.display_name, kwh: a?.kwh ?? 0, used: Boolean(a && (a.kwh > 0 || a.deliveries > 0)) };
    });
    for (const a of data.energy.by_vehicle) {
      if (!rows.some((r) => r.vehicle_id === a.vehicle_id)) {
        rows.push({ vehicle_id: a.vehicle_id, display_name: a.display_name, kwh: a.kwh, used: a.kwh > 0 || a.deliveries > 0 });
      }
    }
    return rows;
  }, [data, fleetVehicles]);

  const batteryRows = useMemo(() => {
    if (!data) return [];
    const byId = new Map(data.battery_utilization.by_vehicle.map((v) => [v.vehicle_id, v]));
    const rows = fleetVehicles.map((v) => {
      const a = byId.get(v.id);
      return { vehicle_id: v.id, display_name: v.display_name, usable_capacity_used_percent: a?.usable_capacity_used_percent ?? 0, used: Boolean(a && (a.kwh_used > 0 || a.usable_capacity_used_percent > 0)) };
    });
    for (const a of data.battery_utilization.by_vehicle) {
      if (!rows.some((r) => r.vehicle_id === a.vehicle_id)) {
        rows.push({ vehicle_id: a.vehicle_id, display_name: a.display_name, usable_capacity_used_percent: a.usable_capacity_used_percent, used: a.kwh_used > 0 || a.usable_capacity_used_percent > 0 });
      }
    }
    return rows;
  }, [data, fleetVehicles]);

  const usedVehiclesCount = energyRows.filter((r) => r.used).length;
  const energyDomainMax = Math.max(...energyRows.map((r) => r.kwh), 0);
  const batteryDomainMax = Math.max(...batteryRows.map((r) => r.usable_capacity_used_percent), 0);

  const chart = (title: string, rows: { label: string; count: number }[]) => <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h3 className="mb-2 text-sm font-semibold text-white">{title}</h3><div className="h-48"><ResponsiveContainer width="100%" height="100%"><BarChart data={rows}><CartesianGrid stroke="rgba(214,181,109,.13)" vertical={false}/><XAxis dataKey="label" stroke="#d4cbaa" fontSize={10}/><YAxis stroke="#d4cbaa" fontSize={10} allowDecimals={false}/><Tooltip contentStyle={{background:'#0b1e14',border:'1px solid #947b45',color:'#f2ecd9'}}/><Bar dataKey="count" fill="#38c987" radius={[5,5,1,1]}/></BarChart></ResponsiveContainer></div></div>;

  return <AppShell>
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-2xl font-bold text-white">Fleet Overview</h1><p className="mt-1 text-xs text-slate-400">Latest returned fleet, energy, battery, and charging metrics{data ? ` · Updated ${new Date(data.as_of).toLocaleString()}` : ''}</p></div>{data && <div className="flex items-center gap-2"><DemoDataBadge source={data.data_source} compact/><span className="text-[11px] text-slate-400">Optimization #{data.basis?.optimization_id ?? 'Unknown'} · Schedule #{data.basis?.schedule_id ?? 'Unknown'}</span></div>}</div>
    <section className="mb-5 rounded-xl border border-cyan-400/20 bg-cyan-950/15 p-4"><h2 className="mb-3 text-sm font-semibold text-cyan-100">Platform coverage</h2><div className="grid grid-cols-2 gap-2 sm:grid-cols-3 xl:grid-cols-6">{coverage.map(([name, href]) => href.startsWith('#') ? <a key={name} href={href} className="rounded-lg border border-white/10 bg-white/5 px-3 py-3 text-xs text-slate-200 hover:border-cyan-300/40 hover:text-white">{name}</a> : <Link key={name} to={href} className="rounded-lg border border-white/10 bg-white/5 px-3 py-3 text-xs text-slate-200 hover:border-cyan-300/40 hover:text-white">{name}</Link>)}</div></section>
    {loading ? <LoadingState label="Loading fleet analytics…"/> : error ? <ErrorState message={error} onRetry={() => void load()}/> : data && <>
      {data.basis === null && <div className="mb-5 rounded-xl border border-amber-400/25 bg-amber-950/20 p-4"><h2 className="text-sm font-semibold text-amber-100">No analytics basis yet</h2><p className="mt-1 text-xs text-amber-100/75">Run a fleet optimization and charging schedule to populate these sections.</p><div className="mt-3 flex flex-wrap gap-2"><Link to="/fleet-optimizer" className="rounded-lg bg-cyan-500 px-3 py-2 text-xs font-semibold text-slate-950">Run fleet optimization</Link><Link to="/charging" className="rounded-lg border border-cyan-300/30 px-3 py-2 text-xs text-cyan-100">Plan tonight’s charging</Link><button type="button" disabled={running} onClick={() => void runScenarioA()} className="rounded-lg border border-amber-300/30 px-3 py-2 text-xs text-amber-100 disabled:opacity-50">{running ? 'Running…' : 'Run scenario A'}</button></div></div>}
      {data.basis !== null && <>
      <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-6"><Metric label="Vehicles" value={String(data.fleet.vehicles_total)}/><Metric label="Available" value={String(data.fleet.vehicles_available)}/><Metric label="Average SoC" value={fmtPercent(data.fleet.avg_soc_percent,1)}/><Metric label="Average SoH" value={fmtPercent(data.fleet.avg_soh_percent,1)}/><Metric label="Below reserve" value={String(data.fleet.vehicles_below_reserve)}/><Metric label="Deliveries" value={String(data.deliveries_count)}/></div>
      <div className="mb-5 grid grid-cols-1 gap-4 md:grid-cols-2">{chart('State of charge buckets',data.fleet.soc_buckets)}{chart('State of health buckets',data.fleet.soh_buckets)}</div>
      {usedVehiclesCount === 1 && <div className="mb-5 rounded-lg border border-amber-400/25 bg-amber-950/20 px-4 py-2.5 text-xs text-amber-100">Only 1 of {energyRows.length} vehicles was used in the latest run</div>}
      <section id="energy" className="mb-5 scroll-mt-20 rounded-xl border border-slate-800 bg-[#0f172a] p-4"><div className="mb-3 flex flex-wrap items-center justify-between"><h2 className="text-base font-semibold text-white">Energy consumption</h2><div className="flex flex-wrap gap-4 text-xs text-slate-300"><span>{fmtNumber(data.energy.total_kwh,2,'kWh')} total</span><span>{fmtNumber(data.energy.kwh_per_km,3,'kWh/km')}</span><span>{fmtNumber(data.energy.kwh_per_delivery,2,'kWh/delivery')}</span><span>{fmtCo2(data.energy.co2_g)} CO₂</span><span>{fmtInr(data.inr_per_delivery,2)}/delivery</span></div></div><div className="mb-4 min-h-[320px] h-72"><ResponsiveContainer width="100%" height="100%"><BarChart data={energyRows} margin={{ top: 24, right: 16, left: 16, bottom: 12 }}><CartesianGrid stroke="rgba(214,181,109,.13)" vertical={false}/><XAxis dataKey="display_name" stroke="#d4cbaa" fontSize={10} height={44} tick={makeVehicleTick(energyRows)}/><YAxis stroke="#d4cbaa" fontSize={10} tickFormatter={(v) => `${Number(v).toFixed(1)}`} domain={[0, energyDomainMax > 0 ? energyDomainMax * 1.15 : 1]} label={{ value: 'Energy (kWh)', angle: -90, position: 'insideLeft', style: { textAnchor: 'middle', fill: '#d4cbaa', fontSize: 11 } }}/><Tooltip contentStyle={{background:'#0b1e14',border:'1px solid #947b45',color:'#f2ecd9'}} formatter={(value) => [fmtNumber(Number(value),2,'kWh'), 'Energy']} /><Bar dataKey="kwh" name="Energy (kWh)" barSize={40} radius={[5,5,1,1]}>{energyRows.map((r) => <Cell key={r.vehicle_id} fill={ROUTE_COLORS[(r.vehicle_id - 1) % ROUTE_COLORS.length]} />)}<LabelList dataKey="kwh" position="top" fontSize={11} fill="#f2ecd9" formatter={(value) => { const n = Number(value); return n === 0 ? '0' : n.toFixed(2); }} /></Bar></BarChart></ResponsiveContainer></div><div className="overflow-x-auto"><table className="w-full min-w-[620px] text-left text-xs"><thead className="text-slate-400"><tr>{['Vehicle','km','kWh','kWh/km','Deliveries','Share'].map(x=><th key={x} className="px-2 py-2">{x}</th>)}</tr></thead><tbody>{data.energy.by_vehicle.map(v=><tr key={v.vehicle_id} className="border-t border-slate-800 text-slate-200"><td className="px-2 py-2">{v.display_name}</td><td className="px-2 py-2">{fmtNumber(v.km,1)}</td><td className="px-2 py-2">{fmtNumber(v.kwh,2)}</td><td className="px-2 py-2">{fmtNumber(v.kwh_per_km,3)}</td><td className="px-2 py-2">{v.deliveries}</td><td className="px-2 py-2">{fmtPercent(v.share_percent,1)}</td></tr>)}</tbody></table></div></section>
      <section id="battery" className="mb-5 scroll-mt-20 rounded-xl border border-slate-800 bg-[#0f172a] p-4"><div className="mb-3 flex flex-wrap items-center gap-3"><h2 className="text-base font-semibold text-white">Battery utilization</h2><HeuristicWearNote/></div><div className="mb-4 min-h-[320px] h-72"><ResponsiveContainer width="100%" height="100%"><BarChart data={batteryRows} margin={{ top: 24, right: 16, left: 16, bottom: 12 }}><CartesianGrid stroke="rgba(214,181,109,.13)" vertical={false}/><XAxis dataKey="display_name" stroke="#d4cbaa" fontSize={10} height={44} tick={makeVehicleTick(batteryRows)}/><YAxis stroke="#d4cbaa" fontSize={10} tickFormatter={(v) => `${Number(v).toFixed(0)}`} domain={[0, batteryDomainMax > 0 ? batteryDomainMax * 1.15 : 1]} label={{ value: '% of usable capacity used', angle: -90, position: 'insideLeft', style: { textAnchor: 'middle', fill: '#d4cbaa', fontSize: 11 } }}/><Tooltip contentStyle={{background:'#0b1e14',border:'1px solid #947b45',color:'#f2ecd9'}} formatter={(value) => [`${Number(value).toFixed(1)}%`, 'Usable capacity used']} /><ReferenceLine y={15} stroke="#f59e0b" strokeDasharray="4 4" label={{ value: '15% reserve', position: 'insideTopRight', fill: '#fcd34d', fontSize: 11 }} /><Bar dataKey="usable_capacity_used_percent" name="Usable capacity used (%)" barSize={40} radius={[5,5,1,1]}>{batteryRows.map((r) => <Cell key={r.vehicle_id} fill={ROUTE_COLORS[(r.vehicle_id - 1) % ROUTE_COLORS.length]} />)}<LabelList dataKey="usable_capacity_used_percent" position="top" fontSize={11} fill="#f2ecd9" formatter={(value) => `${Number(value).toFixed(1)}%`} /></Bar></BarChart></ResponsiveContainer></div><div className="overflow-x-auto"><table className="w-full min-w-[1040px] text-left text-xs"><thead className="text-slate-400"><tr>{['Vehicle','Usable capacity','Energy used','SoC start → end','SoH','Route DoD','Equivalent cycles','Relative wear score (heuristic)','Wear cost'].map(x=><th key={x} className="px-2 py-2">{x}</th>)}</tr></thead><tbody>{data.battery_utilization.by_vehicle.map(v=><tr key={v.vehicle_id} className="border-t border-slate-800 text-slate-200"><td className="px-2 py-2">{v.display_name}</td><td className="px-2 py-2">{fmtNumber(v.usable_kwh,2,'kWh')}</td><td className="px-2 py-2">{fmtNumber(v.kwh_used,2,'kWh')}</td><td className="px-2 py-2">{fmtPercent(v.soc_start_percent)} → {fmtPercent(v.soc_end_percent)}</td><td className="px-2 py-2">{fmtPercent(v.soh_percent)}</td><td className="px-2 py-2">{fmtPercent(v.route_dod_percent)}</td><td className="px-2 py-2">{fmtNumber(v.equivalent_cycles,3)}</td><td className="px-2 py-2">{fmtNumber(v.relative_wear_score,2)}</td><td className="px-2 py-2">{fmtInr(v.wear_cost_inr,2)}</td></tr>)}</tbody></table></div></section>
      <section id="charging" className="mb-5 scroll-mt-20 rounded-xl border border-slate-800 bg-[#0f172a] p-4"><div className="mb-3 flex items-center gap-2"><h2 className="text-base font-semibold text-white">Charging efficiency</h2><LedgerAssumptionsTooltip version={data.assumptions_version}/></div><div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-5">{[['Depot energy',fmtNumber(data.charging_efficiency.energy_by_method.depot_kwh,2,'kWh')],['En-route charge',fmtNumber(data.charging_efficiency.energy_by_method.en_route_charge_kwh,2,'kWh')],['Swap energy',fmtNumber(data.charging_efficiency.energy_by_method.swap_kwh,2,'kWh')],['Effective cost',data.charging_efficiency.effective_inr_per_kwh == null ? 'Unknown' : `${fmtInr(data.charging_efficiency.effective_inr_per_kwh,2)}/kWh`],['Off-peak share',fmtPercent(data.charging_efficiency.offpeak_share_percent,1)],['Charger utilization',fmtPercent(data.charging_efficiency.charger_utilization_percent,1)],['Peak load',fmtNumber(data.charging_efficiency.peak_kw,2,'kW')],['Uncoordinated peak',fmtNumber(data.charging_efficiency.uncoordinated_peak_kw,2,'kW')],['Queue minutes',fmtNumber(data.charging_efficiency.queue_minutes,0)],['Cost saved',fmtInr(data.charging_efficiency.cost_saved_inr,2)],['Charging idle',fmtNumber(data.charging_efficiency.charging_idle_minutes,0,'min')]].map(([label,value])=><Metric key={label} label={label} value={value}/>)}</div><p className="mt-3 text-xs leading-relaxed text-slate-400">{data.charging_efficiency.definition}</p></section>
      <section className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h2 className="text-base font-semibold text-white">Infrastructure pressure</h2><p className="mt-2 text-sm text-slate-200">Depot peak {fmtNumber(data.infrastructure.depot.peak_kw,2,'kW')} / {fmtNumber(data.infrastructure.depot.limit_kw,2,'kW')} · Utilization {fmtPercent(data.infrastructure.depot.utilization_percent,1)}</p><div role="meter" aria-label="Depot utilization" aria-valuenow={data.infrastructure.depot.utilization_percent} aria-valuemin={0} aria-valuemax={100} className="mt-3 h-3 overflow-hidden rounded-full bg-slate-800"><div className="h-full rounded-full bg-cyan-400" style={{width:`${Math.max(0,Math.min(100,data.infrastructure.depot.utilization_percent))}%`}}/></div><div className="mt-3 overflow-x-auto"><table className="w-full min-w-[420px] text-left text-xs"><thead className="text-slate-400"><tr><th className="px-2 py-2">Station</th><th className="px-2 py-2">Type</th><th className="px-2 py-2">Vehicles routed</th><th className="px-2 py-2">Energy</th></tr></thead><tbody>{data.infrastructure.stations.map(s=><tr key={s.station_id} className="border-t border-slate-800 text-slate-200"><td className="px-2 py-2">{s.name}</td><td className="px-2 py-2">{s.type}</td><td className="px-2 py-2">{s.vehicles_routed}</td><td className="px-2 py-2">{fmtNumber(s.kwh,2,'kWh')}</td></tr>)}</tbody></table></div></section>
      </>}
      {data.warnings.length > 0 && <div className="mt-4 text-xs text-amber-200">{data.warnings.map((w,i)=><p key={i}>{w}</p>)}</div>}
    </>}
  </AppShell>;
}
