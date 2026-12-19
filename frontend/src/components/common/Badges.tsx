import { Info } from 'lucide-react';
import type {
  DataQuality,
  DataSource,
  StationAvailability,
  VehicleAvailability,
} from '@/types/enums';
import { formatAvailability, humanizeEnum } from '@/utils/format';

export function DemoDataBadge({
  source,
  compact = false,
}: {
  source?: DataSource;
  compact?: boolean;
}) {
  if (source === 'live') {
    return (
      <span className="inline-flex items-center whitespace-nowrap rounded border border-emerald-500/35 bg-emerald-500/10 px-2 py-0.5 text-[11px] font-medium text-emerald-300">
        {compact ? 'Live' : 'Live data'}
      </span>
    );
  }
  if (source === 'cached') {
    return (
      <span className="inline-flex items-center whitespace-nowrap rounded border border-sky-500/35 bg-sky-500/10 px-2 py-0.5 text-[11px] font-medium text-sky-300">
        Cached
      </span>
    );
  }
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded border border-amber-500/35 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300">
      Demo data
    </span>
  );
}

export function DataQualityBadge({ quality }: { quality: DataQuality }) {
  const style =
    quality === 'verified'
      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
      : quality === 'estimated'
        ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
        : 'border-slate-500/35 bg-slate-500/10 text-slate-300';
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded border px-1.5 py-0.5 text-[10px] font-medium ${style}`}
    >
      {humanizeEnum(quality)}
    </span>
  );
}

export function VehicleAvailabilityBadge({
  availability,
}: {
  availability: VehicleAvailability;
}) {
  const style =
    availability === 'available'
      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
      : availability === 'charging'
        ? 'border-cyan-500/30 bg-cyan-500/10 text-cyan-300'
        : availability === 'in_use'
          ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
          : 'border-red-500/30 bg-red-500/10 text-red-300';
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded border px-2 py-0.5 text-[11px] font-medium ${style}`}
    >
      {humanizeEnum(availability)}
    </span>
  );
}

export function StationAvailabilityBadge({
  availability,
}: {
  availability: StationAvailability;
}) {
  const style =
    availability === 'available'
      ? 'border-emerald-500/30 bg-emerald-500/10 text-emerald-300'
      : availability === 'unavailable'
        ? 'border-red-500/30 bg-red-500/10 text-red-300'
        : 'border-slate-500/35 bg-slate-700/30 text-slate-300';
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded border px-1.5 py-0.5 text-[10px] font-medium ${style}`}
    >
      {formatAvailability(availability)}
    </span>
  );
}

export function EstimatedDistanceBadge({ label = 'Estimated distance' }: { label?: string }) {
  return (
    <span className="inline-flex items-center whitespace-nowrap rounded border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[11px] font-medium text-amber-300">
      {label}
    </span>
  );
}

export function HeuristicWearNote({ className = '' }: { className?: string }) {
  return (
    <span className={`text-[11px] text-amber-300/90 ${className}`}>
      Relative wear score (heuristic, not measured degradation)
    </span>
  );
}

export function LedgerAssumptionsTooltip({ version }: { version: string }) {
  return (
    <span
      className="group relative inline-flex cursor-help items-center gap-1 text-[11px] text-slate-400"
      title={`Based on prototype assumptions (${version})`}
    >
      <Info className="h-3.5 w-3.5" aria-hidden="true" />
      <span className="underline decoration-dotted underline-offset-2">
        {version}
      </span>
      <span className="pointer-events-none absolute bottom-full right-0 z-30 mb-1.5 hidden w-56 rounded-md border border-slate-700 bg-[#0b1220] px-2.5 py-1.5 text-[11px] text-slate-200 shadow-lg group-hover:block">
        Based on prototype assumptions ({version})
      </span>
    </span>
  );
}
