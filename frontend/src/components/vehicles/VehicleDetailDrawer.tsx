import { ExternalLink, Pencil, Trash2, X } from 'lucide-react';
import type { Vehicle } from '@/types/api';
import { fmtNumber, fmtPercent, humanizeEnum } from '@/utils/format';
import { DataQualityBadge, VehicleAvailabilityBadge } from '@/components/common/Badges';
import { VehicleIllustration } from './VehicleIllustration';

export function VehicleDetailDrawer({
  vehicle,
  onClose,
  onEdit,
  onRemove,
}: {
  vehicle: Vehicle | null;
  onClose: () => void;
  onEdit: (v: Vehicle) => void;
  onRemove: (v: Vehicle) => void;
}) {
  if (!vehicle) return null;

  const rows: { label: string; value: string; mono?: boolean }[] = [
    { label: 'Registration no.', value: vehicle.registration_no ?? 'Unknown', mono: true },
    { label: 'Manufacturer / Model', value: `${vehicle.manufacturer ?? 'Unknown'} · ${vehicle.model ?? 'Unknown'}` },
    { label: 'Category', value: vehicle.category === 'two_wheeler' ? 'Two-wheeler' : 'Four-wheeler' },
    { label: 'Subtype', value: humanizeEnum(vehicle.subtype) },
    { label: 'Battery capacity', value: fmtNumber(vehicle.battery_capacity_kwh, 1, 'kWh'), mono: true },
    { label: 'Current SoC', value: fmtPercent(vehicle.current_soc_percent, 1), mono: true },
    { label: 'State of health (SoH)', value: fmtPercent(vehicle.soh_percent, 1), mono: true },
    { label: 'Estimated range', value: fmtNumber(vehicle.range_km, 0, 'km'), mono: true },
    { label: 'Consumption', value: vehicle.consumption_kwh_per_km !== null ? `${vehicle.consumption_kwh_per_km.toFixed(3)} kWh/km` : 'Unknown', mono: true },
    { label: 'Payload capacity', value: fmtNumber(vehicle.payload_capacity_kg, 0, 'kg'), mono: true },
    { label: 'Charging method', value: humanizeEnum(vehicle.charging_method) },
    { label: 'Connector type', value: humanizeEnum(vehicle.connector_type), mono: true },
    { label: 'Max charging power', value: fmtNumber(vehicle.charging_power_kw, 1, 'kW'), mono: true },
    { label: 'Swap compatible', value: vehicle.swap_compatible ? `Yes${vehicle.swap_network ? ` (${vehicle.swap_network})` : ''}` : 'No' },
    { label: 'Catalog ID', value: vehicle.catalog_id ?? 'Unknown', mono: true },
  ];

  return (
    <div
      className="fixed inset-0 z-[1050] flex justify-end bg-slate-950/65 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label={`${vehicle.display_name} details`}
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-slate-800 bg-[#0b1322] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div className="min-w-0">
            <h2 className="truncate text-base font-semibold text-white">
              {vehicle.display_name}
            </h2>
            <div className="mt-1 flex items-center gap-2">
              <VehicleAvailabilityBadge availability={vehicle.availability} />
              <DataQualityBadge quality={vehicle.data_quality} />
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-5 py-5">
          <div className="mb-5 flex items-center justify-center rounded-xl border border-slate-800 bg-[#0f172a] py-6">
            <VehicleIllustration
              subtype={vehicle.subtype}
              category={vehicle.category}
              className="h-24 w-48"
            />
          </div>

          <dl className="divide-y divide-slate-800/80 rounded-xl border border-slate-800 bg-[#0f172a]">
            {rows.map((row) => (
              <div
                key={row.label}
                className="flex items-center justify-between gap-4 px-4 py-2.5 text-xs"
              >
                <dt className="text-slate-400">{row.label}</dt>
                <dd
                  className={`text-right text-slate-100 ${
                    row.mono ? 'font-mono tabular-nums' : ''
                  }`}
                >
                  {row.value}
                </dd>
              </div>
            ))}
          </dl>

          {vehicle.data_quality !== 'verified' && (
            <p className="mt-3 text-[11px] leading-relaxed text-amber-300/90">
              Battery health and range figures are marked as{' '}
              <strong>{humanizeEnum(vehicle.data_quality)}</strong> (no live BMS
              telemetry connected in this prototype).
            </p>
          )}

          {vehicle.source_url && (
            <a
              href={vehicle.source_url}
              target="_blank"
              rel="noreferrer"
              className="mt-3 inline-flex items-center gap-1.5 text-xs text-cyan-300 hover:underline"
            >
              View spec reference
              <ExternalLink className="h-3 w-3" aria-hidden="true" />
            </a>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-slate-800 px-5 py-4">
          <button
            type="button"
            onClick={() => onRemove(vehicle)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-red-500/35 px-3.5 py-2 text-xs font-medium text-red-300 transition-colors hover:bg-red-950/40"
          >
            <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
            Remove
          </button>
          <button
            type="button"
            onClick={() => onEdit(vehicle)}
            className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400"
          >
            <Pencil className="h-3.5 w-3.5" aria-hidden="true" />
            Edit vehicle
          </button>
        </div>
      </div>
    </div>
  );
}
