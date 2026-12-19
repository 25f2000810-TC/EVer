import { Eye, Pencil, Trash2 } from 'lucide-react';
import type { Vehicle } from '@/types/api';
import { fmtNumber, fmtPercent, humanizeEnum } from '@/utils/format';
import { DataQualityBadge, VehicleAvailabilityBadge } from '@/components/common/Badges';
import { VehicleIllustration } from './VehicleIllustration';

export function VehicleCard({
  vehicle,
  selected,
  onSelect,
  onView,
  onEdit,
  onRemove,
  highlightLabel,
  score,
  reasons,
  enlarged = false,
}: {
  vehicle: Vehicle;
  selected?: boolean;
  onSelect: () => void;
  onView: () => void;
  onEdit: () => void;
  onRemove: () => void;
  highlightLabel?: string;
  score?: number | null;
  reasons?: string[];
  enlarged?: boolean;
}) {
  const socColor =
    vehicle.current_soc_percent >= 60
      ? 'bg-emerald-400'
      : vehicle.current_soc_percent >= 30
        ? 'bg-amber-400'
        : 'bg-red-400';
  const sohVal = vehicle.soh_percent;
  const sohColor =
    sohVal === null
      ? 'bg-slate-600'
      : sohVal >= 88
        ? 'bg-cyan-400'
        : sohVal >= 75
          ? 'bg-amber-400'
          : 'bg-red-400';

  return (
    <div
      onClick={onSelect}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => {
        if (e.key === 'Enter' || e.key === ' ') {
          e.preventDefault();
          onSelect();
        }
      }}
      className={`group rounded-xl border transition-colors ${
        enlarged
          ? 'border-cyan-400/55 bg-[#102036] p-4'
          : selected
            ? 'border-cyan-400/60 bg-[#122038] p-3.5'
            : 'border-slate-800 bg-[#0f172a] p-3.5 hover:border-slate-700'
      }`}
    >
      {highlightLabel && (
        <div className="mb-2.5 flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold tracking-wide text-cyan-300">
            {highlightLabel}
          </span>
          {score !== undefined && score !== null && (
            <span className="font-mono text-xs font-semibold tabular-nums text-cyan-200">
              Score {score.toFixed(1)} / 100
            </span>
          )}
        </div>
      )}

      <div className="flex items-start gap-3">
        <div className="shrink-0 rounded-lg bg-[#0b1323] p-2">
          <VehicleIllustration
            subtype={vehicle.subtype}
            category={vehicle.category}
            className={enlarged ? 'h-16 w-28' : 'h-12 w-20'}
            accent={enlarged ? '#d6b56d' : '#38c987'}
          />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <div className="min-w-0">
              <h3
                className={`truncate font-semibold text-white ${
                  enlarged ? 'text-base' : 'text-sm'
                }`}
              >
                {vehicle.display_name}
              </h3>
              <p className="truncate text-[11px] text-slate-400">
                {vehicle.category === 'two_wheeler' ? '2W' : '4W'}
                {vehicle.subtype ? ` · ${humanizeEnum(vehicle.subtype)}` : ''}
                {vehicle.manufacturer ? ` · ${vehicle.manufacturer}` : ''}
              </p>
            </div>
            <VehicleAvailabilityBadge availability={vehicle.availability} />
          </div>

          <div className="mt-2.5 grid grid-cols-2 gap-x-3 gap-y-2 text-[11px]">
            <div>
              <div className="mb-1 flex items-center justify-between text-slate-400">
                <span>SoC</span>
                <span className="font-mono tabular-nums text-slate-200">
                  {fmtPercent(vehicle.current_soc_percent, 0)}
                </span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full ${socColor}`}
                  style={{ width: `${Math.max(0, Math.min(100, vehicle.current_soc_percent))}%` }}
                />
              </div>
            </div>

            <div>
              <div className="mb-1 flex items-center justify-between text-slate-400">
                <span>SoH</span>
                <span className="font-mono tabular-nums text-slate-200">
                  {fmtPercent(sohVal, 0)}
                </span>
              </div>
              <div className="h-1.5 overflow-hidden rounded-full bg-slate-800">
                <div
                  className={`h-full rounded-full ${sohColor}`}
                  style={{ width: `${sohVal !== null ? Math.max(0, Math.min(100, sohVal)) : 0}%` }}
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-2.5 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-x-2 gap-y-1 font-mono tabular-nums">
          <span>{fmtNumber(vehicle.payload_capacity_kg, 0, 'kg')}</span>
          <span className="text-slate-700" aria-hidden="true">·</span>
          <span>{fmtNumber(vehicle.range_km, 0, 'km')}</span>
          <span className="text-slate-700" aria-hidden="true">·</span>
          <span>{vehicle.swap_compatible ? 'Swap' : 'Plug-in'}</span>
          <DataQualityBadge quality={vehicle.data_quality} />
        </div>

        <div
          className="flex items-center gap-1"
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            onClick={onView}
            title="View details"
            className="rounded p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-cyan-300"
          >
            <Eye className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={onEdit}
            title="Edit vehicle"
            className="rounded p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-slate-100"
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
          <button
            type="button"
            onClick={onRemove}
            title="Remove vehicle"
            className="rounded p-1.5 text-slate-400 transition-colors hover:bg-red-950/50 hover:text-red-300"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
          </button>
        </div>
      </div>

      {reasons && reasons.length > 0 && (
        <ul className="mt-2.5 space-y-1 border-t border-slate-800/80 pt-2 text-[11px] text-slate-300">
          {reasons.map((r, i) => (
            <li key={i} className="leading-snug">
              · {r}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
