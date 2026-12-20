import { CheckCircle2, XCircle } from 'lucide-react';
import type { EnergyAdvisor } from '@/types/api';
import {
  fmtCo2,
  fmtInr,
  fmtNumber,
  fmtSigned,
  fmtSignedInr,
  humanizeEnum,
} from '@/utils/format';
import { LedgerAssumptionsTooltip } from '@/components/common/Badges';

export function DecisionCard({
  advisor,
  title = 'Energy Advisor Decision',
}: {
  advisor: EnergyAdvisor | null | undefined;
  title?: string;
}) {
  if (!advisor || advisor.options.length === 0) return null;
  const chosen = advisor.options.filter((option) => option.feasible && option.type === advisor.chosen)
    .sort((a, b) => a.total_inr - b.total_inr)[0];

  return (
    <div className="rounded-xl border border-slate-800 bg-[#0f172a] p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-white">{title}</h3>
          <p className="mt-0.5 text-xs text-slate-400">
            {advisor.chosen
              ? `Recommended action: ${humanizeEnum(advisor.chosen)}${advisor.required ? ' (required to satisfy reserve)' : ' (optimal under selected objective)'}`
              : 'No feasible advisor option'}
          </p>
        </div>
        <LedgerAssumptionsTooltip version={advisor.assumptions_version} />
      </div>

      <div className="overflow-x-auto">
        <table className="w-full min-w-[600px] border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-[11px] font-medium text-slate-400">
              <th className="py-2 pr-3">Option</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2 pr-3 text-right">Total ₹</th>
              <th className="py-2 pr-3 text-right">vs chosen</th>
              <th className="py-2 pr-3 text-right">Added time</th>
              <th className="py-2 pr-3 text-right">CO₂</th>
              <th className="py-2 pr-3 text-right">Stranding risk</th>
              <th className="py-2">Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {advisor.options.map((opt, idx) => {
              const isChosen =
                advisor.chosen === opt.type && opt.feasible;
              return (
                <tr
                  key={`${opt.type}-${opt.station_id ?? idx}`}
                  className={
                    isChosen
                      ? 'bg-cyan-500/15 font-semibold text-white ring-1 ring-inset ring-cyan-400/50'
                      : opt.feasible
                        ? 'text-slate-200'
                        : 'text-slate-400'
                  }
                >
                  <td className="whitespace-nowrap py-2.5 pr-3 font-medium">
                    <div className="flex items-center gap-2">
                      <span>{humanizeEnum(opt.type)}</span>
                      {isChosen && (
                        <span className="rounded border border-cyan-400/40 bg-cyan-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-cyan-200">
                          Chosen
                        </span>
                      )}
                    </div>
                    {opt.station_id && (
                      <div className="font-mono text-[10px] text-slate-400">
                        {opt.station_id} · +{fmtNumber(opt.detour_km, 1, 'km')}
                      </div>
                    )}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3">
                    {opt.feasible ? (
                      <span className="inline-flex items-center gap-1 text-emerald-300">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Feasible
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 text-red-300">
                        <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                        Rejected
                      </span>
                    )}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-right font-mono tabular-nums font-medium">
                    {fmtInr(opt.total_inr, 2)}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-right font-mono tabular-nums">
                    {chosen && opt.feasible ? `${fmtSignedInr(opt.total_inr - chosen.total_inr, 2)} / ${fmtSigned(opt.added_time_minutes - chosen.added_time_minutes, 1, 'min')}` : '—'}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-right font-mono tabular-nums">
                    {opt.added_time_minutes > 0
                      ? `+${Math.round(opt.added_time_minutes)} min`
                      : '0 min'}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-right font-mono tabular-nums">
                    {fmtCo2(opt.co2_g)}
                  </td>
                  <td className="whitespace-nowrap py-2.5 pr-3 text-right font-mono tabular-nums">
                    {opt.stranding_risk !== null
                      ? `${(opt.stranding_risk * 100).toFixed(0)}%`
                      : 'Unknown'}
                  </td>
                  <td className="py-2.5 text-[11px] text-slate-400">
                    {opt.reject_reason_code && <span className="mr-1 font-mono text-amber-200">{opt.reject_reason_code}</span>}
                    {opt.reject_reason ?? `Energy ${fmtInr(opt.energy_inr)} · Wear ${fmtInr(opt.wear_inr)} · Time ${fmtInr(opt.time_inr)} · Trust risk ${fmtInr(opt.trust_penalty_inr ?? 0)}`}
                    {opt.warning && <span className="mt-1 block text-amber-200">{opt.warning}</span>}
                    {opt.trust_score != null && <span className="mt-1 block text-slate-500">Trust score {opt.trust_score.toFixed(0)}/100 · {opt.trust_status?.replaceAll('_', ' ').toLowerCase()}</span>}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
