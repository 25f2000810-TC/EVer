import { useEffect, useMemo, useState } from 'react';
import { Bar, CartesianGrid, ComposedChart, Legend, Line, ReferenceArea, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import type { ChargingScheduleRequest, ChargingScheduleResponse } from '@/types/api';
import { useApp } from '@/app/providers';
import { advisorService } from '@/services/advisorService';
import { optimizationService } from '@/services/optimizationService';
import { AppShell } from '@/components/layout/AppShell';
import { DemoDataBadge, LedgerAssumptionsTooltip } from '@/components/common/Badges';
import { ErrorState, LoadingState } from '@/components/common/StateViews';
import { StaleBanner } from '@/components/common/StateViews';
import { fmtCo2, fmtInr, fmtNumber, fmtPercent } from '@/utils/format';

const toLocalInput = (d: Date) => { const p = (n:number) => String(n).padStart(2,'0'); return `${d.getFullYear()}-${p(d.getMonth()+1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`; };

export function ChargingPlannerPage() {
  const { lastOptimizeResult, setLastOptimizeResult, vehicles } = useApp();
  const [result, setResult] = useState<ChargingScheduleResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [stale, setStale] = useState(false);
  const tomorrow = new Date(); tomorrow.setDate(tomorrow.getDate()+1); tomorrow.setHours(6,0,0,0);
  const todayEvening = new Date(tomorrow); todayEvening.setDate(tomorrow.getDate()-1); todayEvening.setHours(18,0,0,0);
  const [form, setForm] = useState({ start:toLocalInput(todayEvening), end:toLocalInput(tomorrow), chargerCount:'2', chargerKw:'7.4', limitKw:'20', targetSoc:'85', slotMinutes:'15' });

  useEffect(() => {
    advisorService.scenarios().then(({items}) => {
      const night = items.find((s) => s.id === 'E')?.charging_schedule_request;
      if (!night) return;
      setForm((old) => ({ ...old, start:toLocalInput(new Date(night.window_start_at)), end:toLocalInput(new Date(night.window_end_at)), chargerCount:String(night.charger_count), chargerKw:String(night.charger_kw), limitKw:String(night.site_power_limit_kw), targetSoc:night.target_soc_percent == null ? '' : String(night.target_soc_percent), slotMinutes:String(night.slot_minutes) }));
    }).catch(() => undefined);
  }, []);

  const run = async () => {
    setLoading(true); setError(null); setStale(true);
    try {
      const start = new Date(form.start); const end = new Date(form.end);
      if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime()) || end <= start) throw new Error('Window end must be later than window start.');
      const chargers = Number(form.chargerCount); const power = Number(form.chargerKw); const limit = Number(form.limitKw); const target = form.targetSoc === '' ? null : Number(form.targetSoc); const slot = Number(form.slotMinutes);
      if (!Number.isInteger(chargers) || chargers < 1 || chargers > 100) throw new Error('Chargers must be a whole number from 1 to 100.');
      if (!Number.isFinite(power) || power <= 0 || power > 500) throw new Error('Charger power must be between 0 and 500 kW per charger.');
      if (!Number.isFinite(limit) || limit <= 0 || limit > 50000) throw new Error('Site power limit must be between 0 and 50,000 kW.');
      if (target !== null && (!Number.isFinite(target) || target < 0 || target > 100)) throw new Error('Target SoC must be between 0 and 100%.');
      if (!Number.isInteger(slot) || slot < 5 || slot > 60) throw new Error('Slot length must be a whole number from 5 to 60 minutes.');
      const body: ChargingScheduleRequest = { optimization_id:lastOptimizeResult?.optimization_id ?? null, window_start_at:start.toISOString(), window_end_at:end.toISOString(), charger_count:chargers, charger_kw:power, site_power_limit_kw:limit, target_soc_percent:target, slot_minutes:slot, mode:'compare' };
      setResult(await advisorService.schedule(body)); setStale(false); window.dispatchEvent(new Event('evision:analytics-updated'));
    } catch (e) { setError(e instanceof Error ? e.message : 'Charging schedule failed.'); }
    finally { setLoading(false); }
  };

  const runScenarioA = async () => {
    setScenarioLoading(true); setError(null);
    try { const s = (await advisorService.scenarios()).items.find((x) => x.id === 'A'); if (!s?.optimize_request) throw new Error('Scenario A is unavailable.'); setLastOptimizeResult(await optimizationService.optimizeFleet(s.optimize_request)); }
    catch (e) { setError(e instanceof Error ? e.message : 'Scenario A failed.'); }
    finally { setScenarioLoading(false); }
  };

  const runScenarioE = async () => {
    setScenarioLoading(true); setError(null); setStale(true);
    try {
      const scenario = (await advisorService.scenarios()).items.find((s) => s.id === 'E');
      const request = scenario?.charging_schedule_request;
      if (!request) throw new Error('Night charging scenario is not available.');
      setForm({ start:toLocalInput(new Date(request.window_start_at)), end:toLocalInput(new Date(request.window_end_at)), chargerCount:String(request.charger_count), chargerKw:String(request.charger_kw), limitKw:String(request.site_power_limit_kw), targetSoc:request.target_soc_percent == null ? '' : String(request.target_soc_percent), slotMinutes:String(request.slot_minutes) });
      let optimizationId = lastOptimizeResult?.optimization_id;
      if (optimizationId == null) {
        const standard = (await advisorService.scenarios()).items.find((s) => s.id === 'A');
        if (!standard?.optimize_request) throw new Error('Run a fleet optimization before Night charging.');
        const optimized = await optimizationService.optimizeFleet(standard.optimize_request);
        setLastOptimizeResult(optimized); optimizationId = optimized.optimization_id;
      }
      setLoading(true);
      const schedule = await advisorService.schedule({ ...request, optimization_id:optimizationId });
      setResult(schedule); setStale(false);
    } catch (e) { setError(e instanceof Error ? e.message : 'Night charging scenario failed.'); }
    finally { setLoading(false); setScenarioLoading(false); }
  };

  const coordinated = result?.results.coordinated;
  const uncoordinated = result?.results.uncoordinated;
  const chartData = useMemo(() => {
    const slots = new Map<string,{slot:string;uncoordinated:number|null;coordinated:number|null;limit:number|null;band:string}>();
    for (const [name, values] of [['uncoordinated',uncoordinated?.load_profile],['coordinated',coordinated?.load_profile]] as const) for (const item of values ?? []) {
      const row = slots.get(item.slot_start_at) ?? {slot:item.slot_start_at,uncoordinated:null,coordinated:null,limit:null,band:item.band};
      row[name] = item.total_kw; row.limit = item.limit_kw; if (item.band === 'peak') row.band = 'peak'; slots.set(item.slot_start_at,row);
    }
    return [...slots.values()].sort((a,b) => a.slot.localeCompare(b.slot)).map((row) => ({...row,time:new Date(row.slot).toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}));
  }, [uncoordinated, coordinated]);

  const sessionTimeline = (title:string, key:string) => {
    const sessions = result?.results[key]?.sessions ?? [];
    const start = new Date(form.start).getTime(), end = new Date(form.end).getTime(), span = Math.max(1,end-start);
    const rows = Array.from({length:Number(form.chargerCount)||1},(_,i)=>i+1);
    const colors = ['#38c987','#d6b56d','#66dda1','#c59d4e','#a2e8bb','#e8c875'];
    return <section className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h3 className="mb-3 text-sm font-semibold text-white">{title}</h3><div className="space-y-2">{rows.map((charger) => <div key={charger} className="grid grid-cols-[5rem_minmax(0,1fr)] items-center gap-2"><span className="text-[11px] text-slate-400">Charger {charger}</span><div className="relative h-9 rounded bg-slate-950/60">{sessions.filter(s=>s.charger_index===charger).map((s,i)=>{const left=Math.max(0,Math.min(100,(new Date(s.start_at).getTime()-start)/span*100));const width=Math.max(1,Math.min(100-left,(new Date(s.end_at).getTime()-new Date(s.start_at).getTime())/span*100));const vehicle=vehicles.find(v=>v.id===s.vehicle_id);return <div key={`${s.vehicle_id}-${i}`} title={`${vehicle?.display_name ?? `Vehicle #${s.vehicle_id}`} · ${fmtNumber(s.energy_kwh,2,'kWh')} · SoC ${fmtPercent(s.start_soc_percent)} → ${fmtPercent(s.end_soc_percent)} · ${fmtInr(s.cost_inr,2)} · CO₂ ${fmtCo2(s.co2_g)} · Ready ${new Date(s.ready_by_at).toLocaleString()} · Queue ${fmtNumber(s.queued_minutes,0,'min')}`} className="absolute top-1 flex h-7 items-center overflow-hidden rounded border border-white/50 px-1 text-[9px] font-semibold text-slate-950" style={{left:`${left}%`,width:`${width}%`,backgroundColor:colors[s.vehicle_id%colors.length]}}>{vehicle?.display_name ?? `#${s.vehicle_id}`}{!s.met_deadline&&<span className="ml-1 text-red-800">●</span>}</div>})}</div></div>)}</div><p className="mt-2 text-[10px] text-slate-500">Hover sessions for energy, SoC, cost, emissions, and queue time. Red marker indicates deadline missed.</p></section>;
  };

  const kpi = (summary:NonNullable<typeof coordinated>['summary'], name:string) => <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h3 className="mb-3 text-sm font-semibold text-white">{name}</h3><dl className="space-y-2 text-xs">{[['Total cost',fmtInr(summary.total_cost_inr,2)],['Energy',fmtNumber(summary.total_kwh,2,'kWh')],['Effective price',summary.effective_inr_per_kwh == null ? 'Unknown' : `${fmtInr(summary.effective_inr_per_kwh,2)}/kWh`],['CO₂',fmtCo2(summary.co2_g)],['Peak load',`${fmtNumber(summary.peak_kw,2)} / ${fmtNumber(summary.peak_limit_kw,2)} kW`],['Off-peak share',fmtPercent(summary.offpeak_share_percent,1)],['Vehicles ready',fmtPercent(summary.vehicles_ready_percent,1)],['Queue',fmtNumber(summary.total_queue_minutes,0,'min')],['Charger utilization',fmtPercent(summary.charger_utilization_percent,1)]].map(([a,b])=><div key={a} className="flex justify-between gap-3"><dt className="text-slate-400">{a}</dt><dd className="text-right text-slate-100">{b}</dd></div>)}</dl></div>;

  return <AppShell>
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3"><div><h1 className="text-2xl font-bold text-white">Charging Planner</h1><p className="mt-1 text-xs text-slate-400">Compare uncoordinated and coordinated overnight depot charging.</p></div><div className="flex flex-wrap items-center gap-2"><button type="button" onClick={()=>void runScenarioE()} disabled={scenarioLoading||loading} className="rounded-lg border border-cyan-400/40 px-3 py-2 text-xs text-cyan-100 disabled:opacity-50">{scenarioLoading?'Running…':'E · Night charging'}</button>{result && <><DemoDataBadge source={result.data_source} compact/><span className="text-xs text-slate-300">Schedule #{result.schedule_id} · {result.status}</span><span className="text-xs text-amber-200">Heuristic schedule, placeholder tariffs</span><LedgerAssumptionsTooltip version={result.assumptions_version}/></>}</div></div>
    <form className="mb-5 grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-[#0f172a] p-4 sm:grid-cols-4 xl:grid-cols-8" onSubmit={e=>{e.preventDefault();void run();}}>
      {[['Window start','start','datetime-local'],['Window end','end','datetime-local'],['Chargers','chargerCount','number'],['Charger kW','chargerKw','number'],['Site limit kW','limitKw','number'],['Target SoC %','targetSoc','number'],['Slot minutes (5–60)','slotMinutes','number']].map(([label,key,type])=><label key={key} className="text-[11px] text-slate-400">{label}<input min={key==='slotMinutes'?5:undefined} max={key==='slotMinutes'?60:undefined} step={key==='slotMinutes'?5:undefined} disabled={loading||scenarioLoading} type={type} value={form[key as keyof typeof form]} onChange={e=>{setForm({...form,[key]:e.target.value});setStale(true);}} className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950/60 px-2 py-2 text-xs text-white disabled:opacity-60"/></label>)}
      <div className="col-span-2 flex flex-wrap items-end gap-2 sm:col-span-4 xl:col-span-1"><button type="submit" disabled={loading||scenarioLoading} className="rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 disabled:opacity-50">{loading?'Planning…':"Plan tonight’s charging"}</button></div>
    </form>
    {result && stale && <div className="mb-4"><StaleBanner onRerun={() => void run()}/></div>}
    {!lastOptimizeResult && <div className="mb-5 rounded-lg border border-amber-400/20 bg-amber-950/15 p-3 text-xs text-amber-100">No fleet route is available, so this schedule will use the planner’s estimated next-day energy demand. Run fleet optimization first for route-based energy estimates. <button type="button" onClick={()=>void runScenarioA()} disabled={scenarioLoading} className="ml-2 underline">{scenarioLoading?'Running Scenario A…':'Run Scenario A'}</button></div>}
    {error && <div className="mb-4"><ErrorState message={error}/></div>}
    {loading && <LoadingState label="Building charging schedule…"/>}
    {result && coordinated && uncoordinated && <>
      <section className="mb-5 rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h2 className="mb-3 text-sm font-semibold text-white">Depot load profile</h2><div className="h-72"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={chartData}><CartesianGrid stroke="rgba(148,163,184,.13)" vertical={false}/>{chartData.map((r,i)=><ReferenceArea key={i} x1={r.time} x2={chartData[i+1]?.time??r.time} fill={r.band==='peak'?'#f43f5e':r.band==='offpeak'?'#22c55e':'#38bdf8'} fillOpacity={r.band==='peak'?.08:r.band==='offpeak'?.06:.045}/>)}<XAxis dataKey="time" stroke="#94a3b8" fontSize={10}/><YAxis stroke="#94a3b8" fontSize={10} unit=" kW"/><Tooltip/><Legend/><ReferenceLine y={coordinated.load_profile[0]?.limit_kw??uncoordinated.load_profile[0]?.limit_kw} stroke="#fbbf24" strokeDasharray="5 4" label="Site limit"/><Bar dataKey="uncoordinated" name="Uncoordinated kW" fill="#fb7185" opacity={.7}/><Line dataKey="coordinated" name="Coordinated kW" stroke="#22d3ee" strokeWidth={2.5} dot={false} connectNulls/></ComposedChart></ResponsiveContainer></div><div className="flex flex-wrap gap-3 text-[11px] text-slate-400"><span>Green shading: off-peak</span><span>Blue shading: standard</span><span>Rose shading: peak</span><span>Amber line: site limit</span></div></section>
      <div className="mb-5 grid grid-cols-1 gap-4 xl:grid-cols-2">{sessionTimeline('Uncoordinated sessions','uncoordinated')}{sessionTimeline('Coordinated sessions','coordinated')}</div>
      <section className="mb-5"><div className="grid grid-cols-1 gap-4 md:grid-cols-2">{kpi(uncoordinated.summary,'Uncoordinated')}{kpi(coordinated.summary,'Coordinated')}</div>{result.comparison&&<><div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">{[['Cost delta',result.comparison.delta_cost_inr<0?`saves ${fmtInr(Math.abs(result.comparison.delta_cost_inr),2)}`:`+${fmtInr(result.comparison.delta_cost_inr,2)}`,result.comparison.delta_cost_inr<0],['Peak delta',result.comparison.delta_peak_kw<0?`lower by ${fmtNumber(Math.abs(result.comparison.delta_peak_kw),2,'kW')}`:`+${fmtNumber(result.comparison.delta_peak_kw,2,'kW')}`,result.comparison.delta_peak_kw<0],['Off-peak share delta',`${result.comparison.delta_offpeak_share_percent>0?'+':''}${fmtNumber(result.comparison.delta_offpeak_share_percent,1,'%')}`,result.comparison.delta_offpeak_share_percent>0]].map(([name,value,good])=><div key={String(name)} className="rounded-lg border border-slate-800 bg-[#0f172a] p-3"><p className="text-[11px] text-slate-400">{name}</p><p className={`mt-1 text-sm font-semibold ${good?'text-emerald-300':'text-amber-200'}`}>{value}</p></div>)}</div><p className="mt-2 text-xs text-slate-300">Uncoordinated peak exceeds the site limit: {result.comparison.peak_limit_exceeded_uncoordinated ? 'Yes' : 'No'}</p></>}</section>
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">{(['coordinated','uncoordinated'] as const).map(mode=><section key={mode} className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"><h2 className="mb-2 text-sm font-semibold text-white">Unscheduled vehicles · {mode}</h2>{result.results[mode].unscheduled.length?<ul className="space-y-2 text-xs text-amber-100">{result.results[mode].unscheduled.map((x,i)=><li key={`${x.vehicle_id}-${i}`}>Vehicle #{x.vehicle_id}: {x.reason}</li>)}</ul>:<p className="text-xs text-slate-400">None</p>}</section>)}</div>
      {result.comparison?.explanations.map((x,i)=><p key={i} className="mt-3 text-xs text-slate-300">{x}</p>)}{result.warnings.map((x,i)=><p key={i} className="mt-2 text-xs text-amber-200">{x}</p>)}
    </>}
  </AppShell>;
}
