import { useEffect, useMemo, useState } from 'react';
import {
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceArea,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { ChargingScheduleRequest, ChargingScheduleResponse } from '@/types/api';
import { useApp } from '@/app/providers';
import { advisorService } from '@/services/advisorService';
import { optimizationService } from '@/services/optimizationService';
import { AppShell } from '@/components/layout/AppShell';
import { DemoDataBadge, LedgerAssumptionsTooltip } from '@/components/common/Badges';
import { ErrorState, LoadingState, StaleBanner } from '@/components/common/StateViews';
import { fmtCo2, fmtInr, fmtNumber, fmtPercent } from '@/utils/format';

const IST_OFFSET_MS = 330 * 60000;
const HOUR_MS = 3600000;
const pad2 = (n: number) => String(n).padStart(2, '0');

const formatIstWall = (d: Date) =>
  `${d.getUTCFullYear()}-${pad2(d.getUTCMonth() + 1)}-${pad2(d.getUTCDate())}T${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}`;

const isoToIstInput = (iso: string) => {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return formatIstWall(new Date(d.getTime() + IST_OFFSET_MS));
};

const istInputToIso = (value: string) => {
  const [datePart, timePart = ''] = value.split('T');
  if (!datePart || !timePart) return value;
  const [hh = '00', mm = '00'] = timePart.split(':');
  return `${datePart}T${hh}:${mm}:00+05:30`;
};

const nextNightWindow = () => {
  const istNow = Date.now() + IST_OFFSET_MS;
  const now = new Date(istNow);
  let start = Date.UTC(now.getUTCFullYear(), now.getUTCMonth(), now.getUTCDate(), 18, 0, 0);
  if (start <= istNow) start += 24 * HOUR_MS;
  return { start, end: start + 12 * HOUR_MS };
};

const formatIstClock = (ms: number) => {
  const d = new Date(ms + IST_OFFSET_MS);
  return `${pad2(d.getUTCHours())}:${pad2(d.getUTCMinutes())}`;
};

export function ChargingPlannerPage() {
  const { lastOptimizeResult, setLastOptimizeResult, vehicles } = useApp();
  const [result, setResult] = useState<ChargingScheduleResponse | null>(null);
  const [resultWindow, setResultWindow] = useState<{ startMs: number; endMs: number } | null>(null);
  const [loading, setLoading] = useState(false);
  const [scenarioLoading, setScenarioLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [stale, setStale] = useState(false);
  const [form, setForm] = useState(() => {
    const win = nextNightWindow();
    return {
      start: formatIstWall(new Date(win.start)),
      end: formatIstWall(new Date(win.end)),
      chargerCount: '',
      chargerKw: '',
      limitKw: '',
      targetSoc: '',
      slotMinutes: '15',
    };
  });

  useEffect(() => {
    let active = true;
    advisorService
      .config()
      .then((cfg) => {
        if (!active) return;
        setForm((old) => ({
          ...old,
          chargerCount: cfg.depot_charger_count != null ? String(cfg.depot_charger_count) : old.chargerCount,
          chargerKw: cfg.depot_charger_kw != null ? String(cfg.depot_charger_kw) : old.chargerKw,
          limitKw: cfg.site_power_limit_kw != null ? String(cfg.site_power_limit_kw) : old.limitKw,
          targetSoc: cfg.charge_target_soc != null ? String(Math.round(cfg.charge_target_soc * 100)) : old.targetSoc,
        }));
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  const windowStartMs = useMemo(() => new Date(istInputToIso(form.start)).getTime(), [form.start]);
  const windowEndMs = useMemo(() => new Date(istInputToIso(form.end)).getTime(), [form.end]);
  const windowHours =
    Number.isFinite(windowStartMs) && Number.isFinite(windowEndMs) && windowEndMs > windowStartMs
      ? (windowEndMs - windowStartMs) / HOUR_MS
      : null;

  const chargersNum = Number(form.chargerCount);
  const chargerKwNum = Number(form.chargerKw);
  const limitKwNum = Number(form.limitKw);
  const exceedsCapacity =
    form.chargerCount !== '' &&
    form.chargerKw !== '' &&
    form.limitKw !== '' &&
    Number.isFinite(chargersNum) &&
    Number.isFinite(chargerKwNum) &&
    Number.isFinite(limitKwNum) &&
    chargersNum > 0 &&
    chargerKwNum > 0 &&
    limitKwNum > chargersNum * chargerKwNum;

  const run = async () => {
    setLoading(true);
    setError(null);
    setStale(true);
    try {
      const startIso = istInputToIso(form.start);
      const endIso = istInputToIso(form.end);
      const start = new Date(startIso);
      const end = new Date(endIso);
      if (!Number.isFinite(start.getTime()) || !Number.isFinite(end.getTime()) || end <= start) {
        throw new Error('Window end must be later than window start.');
      }
      const chargers = Number(form.chargerCount);
      const power = Number(form.chargerKw);
      const limit = Number(form.limitKw);
      const target = form.targetSoc === '' ? null : Number(form.targetSoc);
      const slot = Number(form.slotMinutes);
      if (!Number.isInteger(chargers) || chargers < 1 || chargers > 100) throw new Error('Chargers must be a whole number from 1 to 100.');
      if (!Number.isFinite(power) || power <= 0 || power > 500) throw new Error('Charger power must be between 0 and 500 kW per charger.');
      if (!Number.isFinite(limit) || limit <= 0 || limit > 50000) throw new Error('Site power limit must be between 0 and 50,000 kW.');
      if (target !== null && (!Number.isFinite(target) || target < 0 || target > 100)) throw new Error('Target SoC must be between 0 and 100%.');
      if (!Number.isInteger(slot) || slot < 5 || slot > 60) throw new Error('Slot length must be a whole number from 5 to 60 minutes.');
      const body: ChargingScheduleRequest = {
        optimization_id: lastOptimizeResult?.optimization_id ?? null,
        window_start_at: startIso,
        window_end_at: endIso,
        charger_count: chargers,
        charger_kw: power,
        site_power_limit_kw: limit,
        target_soc_percent: target,
        slot_minutes: slot,
        mode: 'compare',
      };
      setResult(await advisorService.schedule(body));
      setResultWindow({ startMs: start.getTime(), endMs: end.getTime() });
      setStale(false);
      window.dispatchEvent(new Event('evision:analytics-updated'));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Charging schedule failed.');
    } finally {
      setLoading(false);
    }
  };

  const runScenarioA = async () => {
    setScenarioLoading(true);
    setError(null);
    try {
      const s = (await advisorService.scenarios()).items.find((x) => x.id === 'A');
      if (!s?.optimize_request) throw new Error('Scenario A is unavailable.');
      setLastOptimizeResult(await optimizationService.optimizeFleet(s.optimize_request));
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Scenario A failed.');
    } finally {
      setScenarioLoading(false);
    }
  };

  const runScenarioE = async () => {
    setScenarioLoading(true);
    setError(null);
    setStale(true);
    try {
      const scenario = (await advisorService.scenarios()).items.find((s) => s.id === 'E');
      const request = scenario?.charging_schedule_request;
      if (!request) throw new Error('Night charging scenario is not available.');
      setForm((old) => ({
        ...old,
        start: isoToIstInput(request.window_start_at),
        end: isoToIstInput(request.window_end_at),
        chargerCount: String(request.charger_count),
        chargerKw: String(request.charger_kw),
        limitKw: String(request.site_power_limit_kw),
        targetSoc: request.target_soc_percent == null ? '' : String(request.target_soc_percent),
        slotMinutes: String(request.slot_minutes),
      }));
      let optimizationId = lastOptimizeResult?.optimization_id;
      if (optimizationId == null) {
        const standard = (await advisorService.scenarios()).items.find((s) => s.id === 'A');
        if (!standard?.optimize_request) throw new Error('Run a fleet optimization before Night charging.');
        const optimized = await optimizationService.optimizeFleet(standard.optimize_request);
        setLastOptimizeResult(optimized);
        optimizationId = optimized.optimization_id;
      }
      setLoading(true);
      const schedule = await advisorService.schedule({ ...request, optimization_id: optimizationId });
      setResult(schedule);
      setResultWindow({ startMs: new Date(request.window_start_at).getTime(), endMs: new Date(request.window_end_at).getTime() });
      setStale(false);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Night charging scenario failed.');
    } finally {
      setLoading(false);
      setScenarioLoading(false);
    }
  };

  const coordinated = result?.results.coordinated;
  const uncoordinated = result?.results.uncoordinated;

  const chartWindow = useMemo(
    () =>
      resultWindow ??
      (Number.isFinite(windowStartMs) && Number.isFinite(windowEndMs) && windowEndMs > windowStartMs
        ? { startMs: windowStartMs, endMs: windowEndMs }
        : null),
    [resultWindow, windowStartMs, windowEndMs],
  );

  const chartData = useMemo(() => {
    if (!coordinated || !uncoordinated || !chartWindow) return [];
    const slots = new Map<
      number,
      { slotMs: number; uncoordinated: number | null; coordinated: number | null; limit: number | null; band: string }
    >();
    for (const [name, values] of [
      ['uncoordinated', uncoordinated.load_profile],
      ['coordinated', coordinated.load_profile],
    ] as const) {
      for (const item of values ?? []) {
        const ms = new Date(item.slot_start_at).getTime();
        const row = slots.get(ms) ?? {
          slotMs: ms,
          uncoordinated: null,
          coordinated: null,
          limit: null,
          band: item.band,
        };
        row[name] = item.total_kw;
        row.limit = item.limit_kw;
        if (item.band === 'peak') row.band = 'peak';
        else if (item.band === 'standard' && row.band !== 'peak') row.band = 'standard';
        slots.set(ms, row);
      }
    }
    const sorted = [...slots.values()].sort((a, b) => a.slotMs - b.slotMs);
    if (sorted.length === 0) return [];
    if (sorted[0].slotMs > chartWindow.startMs) {
      sorted.unshift({
        slotMs: chartWindow.startMs,
        uncoordinated: 0,
        coordinated: 0,
        limit: sorted[0].limit,
        band: sorted[0].band,
      });
    }
    const last = sorted[sorted.length - 1];
    if (last.slotMs < chartWindow.endMs) sorted.push({ ...last, slotMs: chartWindow.endMs });
    return sorted;
  }, [coordinated, uncoordinated, chartWindow]);

  const hourlyTicks = useMemo(() => {
    if (!chartWindow) return [];
    const ticks: number[] = [];
    const shiftedStart = chartWindow.startMs + IST_OFFSET_MS;
    const first = Math.ceil(shiftedStart / HOUR_MS) * HOUR_MS - IST_OFFSET_MS;
    for (let t = first; t <= chartWindow.endMs; t += HOUR_MS) ticks.push(t);
    if (ticks.length === 0 || ticks[0] !== chartWindow.startMs) ticks.unshift(chartWindow.startMs);
    if (ticks[ticks.length - 1] !== chartWindow.endMs) ticks.push(chartWindow.endMs);
    return ticks;
  }, [chartWindow]);

  const siteLimitKw = coordinated?.load_profile[0]?.limit_kw ?? uncoordinated?.load_profile[0]?.limit_kw ?? null;

  const comparison = result?.comparison ?? null;
  const noDifference =
    comparison !== null &&
    Math.abs(comparison.delta_cost_inr) < 1e-9 &&
    Math.abs(comparison.delta_peak_kw) < 1e-9 &&
    Math.abs(comparison.delta_offpeak_share_percent) < 1e-9;

  const sessionTimeline = (title: string, key: 'coordinated' | 'uncoordinated') => {
    const sessions = result?.results[key]?.sessions ?? [];
    const start = chartWindow?.startMs ?? 0;
    const end = chartWindow?.endMs ?? 0;
    const span = Math.max(1, end - start);
    const maxChargerIndex = sessions.reduce((max, s) => Math.max(max, s.charger_index), 0);
    const rowsCount = Math.max(1, Number(form.chargerCount) || 0, maxChargerIndex);
    const rows = Array.from({ length: rowsCount }, (_, i) => i + 1);
    const colors = ['#38c987', '#d6b56d', '#66dda1', '#c59d4e', '#a2e8bb', '#e8c875'];
    return (
      <section className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
        <h3 className="mb-3 text-sm font-semibold text-white">{title}</h3>
        {chartWindow && (
          <div className="mb-1 grid grid-cols-[5rem_minmax(0,1fr)] items-center gap-2">
            <span />
            <div className="relative h-4 text-[9px] text-slate-500">
              {hourlyTicks.map((t) => (
                <span
                  key={t}
                  className="absolute -translate-x-1/2"
                  style={{ left: `${((t - start) / span) * 100}%` }}
                >
                  {formatIstClock(t)}
                </span>
              ))}
            </div>
          </div>
        )}
        <div className="space-y-2">
          {rows.map((charger) => (
            <div key={charger} className="grid grid-cols-[5rem_minmax(0,1fr)] items-center gap-2">
              <span className="text-[11px] text-slate-400">Charger {charger}</span>
              <div className="relative h-9 rounded bg-slate-950/60">
                {sessions
                  .filter((s) => s.charger_index === charger)
                  .map((s, i) => {
                    const left = Math.max(0, Math.min(100, ((new Date(s.start_at).getTime() - start) / span) * 100));
                    const width = Math.max(
                      1,
                      Math.min(100 - left, ((new Date(s.end_at).getTime() - new Date(s.start_at).getTime()) / span) * 100),
                    );
                    const vehicle = vehicles.find((v) => v.id === s.vehicle_id);
                    return (
                      <div
                        key={`${s.vehicle_id}-${i}`}
                        title={`${vehicle?.display_name ?? `Vehicle #${s.vehicle_id}`} · ${fmtNumber(s.energy_kwh, 2, 'kWh')} · SoC ${fmtPercent(s.start_soc_percent)} → ${fmtPercent(s.end_soc_percent)} · ${fmtInr(s.cost_inr, 2)} · CO₂ ${fmtCo2(s.co2_g)} · Ready ${new Date(s.ready_by_at).toLocaleString()} · Queue ${fmtNumber(s.queued_minutes, 0, 'min')}`}
                        className="absolute top-1 flex h-7 items-center overflow-hidden rounded border border-white/50 px-1 text-[9px] font-semibold text-slate-950"
                        style={{ left: `${left}%`, width: `${width}%`, backgroundColor: colors[s.vehicle_id % colors.length] }}
                      >
                        {vehicle?.display_name ?? `#${s.vehicle_id}`}
                        {!s.met_deadline && <span className="ml-1 text-red-800">●</span>}
                      </div>
                    );
                  })}
              </div>
            </div>
          ))}
        </div>
        <p className="mt-2 text-[10px] text-slate-500">
          Hover sessions for energy, SoC, cost, emissions, and queue time. Red marker indicates deadline missed. Times in IST (+05:30).
        </p>
      </section>
    );
  };

  const kpi = (summary: NonNullable<typeof coordinated>['summary'], name: string) => (
    <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
      <h3 className="mb-3 text-sm font-semibold text-white">{name}</h3>
      <dl className="space-y-2 text-xs">
        {[
          ['Total cost', fmtInr(summary.total_cost_inr, 2)],
          ['Energy', fmtNumber(summary.total_kwh, 2, 'kWh')],
          ['Effective price', summary.effective_inr_per_kwh == null ? 'Unknown' : `${fmtInr(summary.effective_inr_per_kwh, 2)}/kWh`],
          ['CO₂', fmtCo2(summary.co2_g)],
          ['Peak load', `${fmtNumber(summary.peak_kw, 2)} / ${fmtNumber(summary.peak_limit_kw, 2)} kW`],
          ['Off-peak share', fmtPercent(summary.offpeak_share_percent, 1)],
          ['Vehicles ready', fmtPercent(summary.vehicles_ready_percent, 1)],
          ['Queue', fmtNumber(summary.total_queue_minutes, 0, 'min')],
          ['Charger utilization', fmtPercent(summary.charger_utilization_percent, 1)],
        ].map(([a, b]) => (
          <div key={a} className="flex justify-between gap-3">
            <dt className="text-slate-400">{a}</dt>
            <dd className="text-right text-slate-100">{b}</dd>
          </div>
        ))}
      </dl>
    </div>
  );

  return (
    <AppShell>
      <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-white">Charging Planner</h1>
          <p className="mt-1 text-xs text-slate-400">Compare uncoordinated and coordinated overnight depot charging.</p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => void runScenarioE()}
            disabled={scenarioLoading || loading}
            className="rounded-lg border border-cyan-400/40 px-3 py-2 text-xs text-cyan-100 disabled:opacity-50"
          >
            {scenarioLoading ? 'Running…' : 'E · Night charging'}
          </button>
          {result && (
            <>
              <DemoDataBadge source={result.data_source} compact />
              <span className="text-xs text-slate-300">Schedule #{result.schedule_id} · {result.status}</span>
              <span className="text-xs text-amber-200">Heuristic schedule, placeholder tariffs</span>
              <LedgerAssumptionsTooltip version={result.assumptions_version} />
            </>
          )}
        </div>
      </div>

      <form
        className="mb-5 grid grid-cols-2 gap-3 rounded-xl border border-slate-800 bg-[#0f172a] p-4 sm:grid-cols-4 xl:grid-cols-8"
        onSubmit={(e) => {
          e.preventDefault();
          void run();
        }}
      >
        {[
          ['Window start (IST)', 'start', 'datetime-local'],
          ['Window end (IST)', 'end', 'datetime-local'],
          ['Chargers', 'chargerCount', 'number'],
          ['Charger kW', 'chargerKw', 'number'],
          ['Site limit kW', 'limitKw', 'number'],
          ['Target SoC %', 'targetSoc', 'number'],
          ['Slot minutes (5–60)', 'slotMinutes', 'number'],
        ].map(([label, key, type]) => (
          <label key={key} className="text-[11px] text-slate-400">
            {label}
            <input
              min={key === 'slotMinutes' ? 5 : undefined}
              max={key === 'slotMinutes' ? 60 : undefined}
              step={key === 'slotMinutes' ? 5 : undefined}
              disabled={loading || scenarioLoading}
              type={type}
              value={form[key as keyof typeof form]}
              onChange={(e) => {
                setForm({ ...form, [key]: e.target.value });
                setStale(true);
              }}
              className="mt-1 w-full rounded-lg border border-slate-700 bg-slate-950/60 px-2 py-2 text-xs text-white disabled:opacity-60"
            />
          </label>
        ))}
        <div className="col-span-2 flex flex-wrap items-end gap-2 sm:col-span-4 xl:col-span-1">
          <button
            type="submit"
            disabled={loading || scenarioLoading}
            className="rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 disabled:opacity-50"
          >
            {loading ? 'Planning…' : "Plan tonight's charging"}
          </button>
        </div>
      </form>

      <div className="-mt-3 mb-4 flex flex-wrap items-center gap-4 text-xs">
        <span className="text-slate-400">Window length: {windowHours != null ? fmtNumber(windowHours, 1, 'h') : 'Unknown'}</span>
        <span className="text-slate-500">Times in IST (+05:30)</span>
        {exceedsCapacity && <span className="text-amber-200">Site limit exceeds installed charger capacity</span>}
      </div>

      {result && stale && <div className="mb-4"><StaleBanner onRerun={() => void run()} /></div>}
      {!lastOptimizeResult && (
        <div className="mb-5 rounded-lg border border-amber-400/20 bg-amber-950/15 p-3 text-xs text-amber-100">
          No fleet route is available, so this schedule will use the planner&apos;s estimated next-day energy demand. Run fleet optimization first for route-based energy estimates.{' '}
          <button type="button" onClick={() => void runScenarioA()} disabled={scenarioLoading} className="ml-2 underline">
            {scenarioLoading ? 'Running Scenario A…' : 'Run Scenario A'}
          </button>
        </div>
      )}
      {error && <div className="mb-4"><ErrorState message={error} /></div>}
      {loading && <LoadingState label="Building charging schedule…" />}

      {result && coordinated && uncoordinated && chartWindow && (
        <>
          <section className="mb-5 rounded-xl border border-slate-800 bg-[#0f172a] p-4">
            <h2 className="mb-3 text-sm font-semibold text-white">Depot load profile</h2>
            <div className="min-h-[340px] h-80">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 16, right: 20, left: 8, bottom: 8 }}>
                  <CartesianGrid stroke="rgba(148,163,184,.13)" vertical={false} />
                  {chartData.slice(0, -1).map((r, i) => {
                    const next = chartData[i + 1];
                    const fill = r.band === 'peak' ? '#f43f5e' : r.band === 'offpeak' ? '#22c55e' : '#38bdf8';
                    const opacity = r.band === 'peak' ? 0.08 : r.band === 'offpeak' ? 0.06 : 0.045;
                    return (
                      <ReferenceArea
                        key={r.slotMs}
                        x1={r.slotMs}
                        x2={next?.slotMs ?? chartWindow.endMs}
                        fill={fill}
                        fillOpacity={opacity}
                      />
                    );
                  })}
                  <XAxis
                    type="number"
                    dataKey="slotMs"
                    domain={[chartWindow.startMs, chartWindow.endMs]}
                    ticks={hourlyTicks}
                    tickFormatter={(v) => formatIstClock(Number(v))}
                    stroke="#94a3b8"
                    fontSize={10}
                  />
                  <YAxis
                    stroke="#94a3b8"
                    fontSize={10}
                    domain={[0, (dataMax: number) => Math.max(dataMax, siteLimitKw ?? 0) * 1.1]}
                    tickFormatter={(v) => `${Number(v).toFixed(0)}`}
                    label={{
                      value: 'Load (kW)',
                      angle: -90,
                      position: 'insideLeft',
                      style: { textAnchor: 'middle', fill: '#d4cbaa', fontSize: 11 },
                    }}
                  />
                  <Tooltip
                    contentStyle={{ background: '#0b1322', border: '1px solid #947b45', color: '#f2ecd9' }}
                    labelFormatter={(label) => `${formatIstClock(Number(label))} IST`}
                    formatter={(value, name) => [fmtNumber(Number(value), 2, 'kW'), name]}
                  />
                  <Legend />
                  {siteLimitKw != null && (
                    <ReferenceLine
                      y={siteLimitKw}
                      ifOverflow="extendDomain"
                      stroke="#fbbf24"
                      strokeDasharray="5 4"
                      label={{
                        value: `Site limit ${fmtNumber(siteLimitKw, 1, 'kW')}`,
                        position: 'insideTopRight',
                        fill: '#fbbf24',
                        fontSize: 11,
                      }}
                    />
                  )}
                  <Line
                    type="stepAfter"
                    dataKey="uncoordinated"
                    name="Uncoordinated kW"
                    stroke="#fb7185"
                    strokeWidth={2.5}
                    dot={false}
                    connectNulls
                  />
                  <Line
                    type="stepAfter"
                    dataKey="coordinated"
                    name="Coordinated kW"
                    stroke="#22d3ee"
                    strokeWidth={2.5}
                    dot={false}
                    connectNulls
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </div>
            <div className="mt-2 flex flex-wrap gap-3 text-[11px] text-slate-400">
              <span>Green shading: off-peak</span>
              <span>Blue shading: standard</span>
              <span>Rose shading: peak</span>
              <span>Amber line: site limit</span>
              <span>Rose step: uncoordinated</span>
              <span>Cyan step: coordinated</span>
            </div>
          </section>

          <div className="mb-5 grid grid-cols-1 gap-4 xl:grid-cols-2">
            {sessionTimeline('Uncoordinated sessions', 'uncoordinated')}
            {sessionTimeline('Coordinated sessions', 'coordinated')}
          </div>

          <section className="mb-5">
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {kpi(uncoordinated.summary, 'Uncoordinated')}
              {kpi(coordinated.summary, 'Coordinated')}
            </div>
            {comparison &&
              (noDifference ? (
                <p className="mt-3 rounded-lg border border-slate-800 bg-[#0f172a] p-3 text-xs text-slate-300">
                  No difference for this input
                </p>
              ) : (
                <>
                  <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-3">
                    {[
                      [
                        'Cost delta',
                        comparison.delta_cost_inr < 0
                          ? `saves ${fmtInr(Math.abs(comparison.delta_cost_inr), 2)}`
                          : `+${fmtInr(comparison.delta_cost_inr, 2)}`,
                        comparison.delta_cost_inr < 0,
                      ],
                      [
                        'Peak delta',
                        comparison.delta_peak_kw < 0
                          ? `lower by ${fmtNumber(Math.abs(comparison.delta_peak_kw), 2, 'kW')}`
                          : `+${fmtNumber(comparison.delta_peak_kw, 2, 'kW')}`,
                        comparison.delta_peak_kw < 0,
                      ],
                      [
                        'Off-peak share delta',
                        `${comparison.delta_offpeak_share_percent > 0 ? '+' : ''}${fmtNumber(comparison.delta_offpeak_share_percent, 1, '%')}`,
                        comparison.delta_offpeak_share_percent > 0,
                      ],
                    ].map(([name, value, good]) => (
                      <div key={String(name)} className="rounded-lg border border-slate-800 bg-[#0f172a] p-3">
                        <p className="text-[11px] text-slate-400">{name}</p>
                        <p className={`mt-1 text-sm font-semibold ${good ? 'text-emerald-300' : 'text-amber-200'}`}>{value}</p>
                      </div>
                    ))}
                  </div>
                  <p className="mt-2 text-xs text-slate-300">
                    Uncoordinated peak exceeds the site limit: {comparison.peak_limit_exceeded_uncoordinated ? 'Yes' : 'No'}
                  </p>
                </>
              ))}
          </section>

          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            {(['coordinated', 'uncoordinated'] as const).map((mode) => (
              <section key={mode} className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
                <h2 className="mb-2 text-sm font-semibold text-white">Unscheduled vehicles · {mode}</h2>
                {result.results[mode].unscheduled.length ? (
                  <ul className="space-y-2 text-xs text-amber-100">
                    {result.results[mode].unscheduled.map((x, i) => (
                      <li key={`${x.vehicle_id}-${i}`}>Vehicle #{x.vehicle_id}: {x.reason}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-xs text-slate-400">None</p>
                )}
              </section>
            ))}
          </div>
          {result.comparison?.explanations.map((x, i) => (
            <p key={i} className="mt-3 text-xs text-slate-300">{x}</p>
          ))}
          {result.warnings.map((x, i) => (
            <p key={i} className="mt-2 text-xs text-amber-200">{x}</p>
          ))}
        </>
      )}
    </AppShell>
  );
}
