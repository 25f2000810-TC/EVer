import { useEffect, useState } from 'react';
import { FlaskConical, Loader2, X } from 'lucide-react';
import type {
  Station,
  Vehicle,
  WhatIfMutation,
  WhatIfResponse,
} from '@/types/api';
import { DEMO_PLACES } from '@/data/fixtures';
import { optimizationService } from '@/services/optimizationService';
import { shouldMockFeature } from '@/services/apiClient';
import { fmtSigned, fmtSignedInr } from '@/utils/format';
import { DemoDataBadge } from '@/components/common/Badges';

export function WhatIfDrawer({
  open,
  onClose,
  baseOptimizationId,
  vehicles,
  stations,
}: {
  open: boolean;
  onClose: () => void;
  baseOptimizationId: number;
  vehicles: Vehicle[];
  stations: Station[];
}) {
  const [selectedVehicleId, setSelectedVehicleId] = useState<number>(
    vehicles[0]?.id ?? 1,
  );
  const [overrideBattery, setOverrideBattery] = useState(false);
  const [socOverride, setSocOverride] = useState<string>(
    String(Math.round(vehicles[0]?.current_soc_percent ?? 50)),
  );
  const [sohOverride, setSohOverride] = useState<string>(
    String(Math.round(vehicles[0]?.soh_percent ?? 90)),
  );
  const [unavailableStationId, setUnavailableStationId] = useState<string>('');
  const [payloadScale, setPayloadScale] = useState<string>('1');
  const [addUrgent, setAddUrgent] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<WhatIfResponse | null>(null);

  useEffect(() => {
    const v = vehicles.find((item) => item.id === selectedVehicleId) ?? vehicles[0];
    if (v) {
      if (v.id !== selectedVehicleId) setSelectedVehicleId(v.id);
      setSocOverride(String(Math.round(v.current_soc_percent)));
      setSohOverride(String(Math.round(v.soh_percent ?? 100)));
    }
  }, [vehicles, selectedVehicleId]);

  useEffect(() => {
    if (open) {
      setResult(null);
      setError(null);
    }
  }, [open, baseOptimizationId]);

  if (!open) return null;

  const isMocked = shouldMockFeature('whatif');

  const handleVehicleChange = (nextId: number) => {
    setSelectedVehicleId(nextId);
    const v = vehicles.find((item) => item.id === nextId);
    if (v) {
      setSocOverride(String(Math.round(v.current_soc_percent)));
      setSohOverride(String(Math.round(v.soh_percent ?? 100)));
    }
  };

  const handleRun = async () => {
    setLoading(true);
    setError(null);
    const mutations: WhatIfMutation[] = [];

    if (overrideBattery && selectedVehicleId) {
      const soc = Math.min(100, Math.max(0, Number(socOverride)));
      const soh = Math.min(100, Math.max(0, Number(sohOverride)));
      mutations.push({
        type: 'set_vehicle',
        vehicle_id: selectedVehicleId,
        current_soc_percent: Number.isNaN(soc) ? undefined : soc,
        soh_percent: Number.isNaN(soh) ? undefined : soh,
      });
    }
    if (unavailableStationId) {
      mutations.push({
        type: 'station_unavailable',
        station_id: unavailableStationId,
      });
    }
    const factor = Number(payloadScale);
    if (!Number.isNaN(factor) && factor > 0 && Math.abs(factor - 1) > 1e-6) {
      mutations.push({ type: 'scale_payload', factor });
    }
    if (addUrgent) {
      mutations.push({
        type: 'add_delivery',
        destination: DEMO_PLACES[4],
        payload_kg: 40,
        priority: 'urgent',
        deadline_at: null,
      });
    }

    try {
      const res = await optimizationService.runWhatIf({
        base_optimization_id: baseOptimizationId,
        mutations,
      });
      setResult(res);
    } catch (err) {
      setError(
        err instanceof Error ? err.message : 'Unable to execute what-if run.',
      );
    } finally {
      setLoading(false);
    }
  };

  const changedNames = (result?.diff.changed_vehicle_ids ?? []).map((id) => {
    const found = vehicles.find((v) => v.id === id);
    return found ? `${found.display_name} (#${id})` : `#${id}`;
  });

  return (
    <div
      className="fixed inset-0 z-[1080] flex justify-end bg-slate-950/65 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="What-if scenario simulation"
    >
      <div className="flex h-full w-full max-w-md flex-col border-l border-slate-800 bg-[#0b1322] shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-4">
          <div>
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-cyan-400" aria-hidden="true" />
              <h2 className="text-base font-semibold text-white">What-if scenario</h2>
              {isMocked && <DemoDataBadge source="demo" compact />}
            </div>
            <p className="mt-0.5 text-[11px] text-slate-400">
              Runs on a temporary copy of run #{baseOptimizationId}. Live fleet data is not changed.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close what-if drawer"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-xs">
          <div className="space-y-2.5 rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
            <label className="flex cursor-pointer items-center justify-between gap-2 font-semibold text-slate-200">
              <span>Adjust vehicle battery</span>
              <input
                type="checkbox"
                checked={overrideBattery}
                onChange={(e) => setOverrideBattery(e.target.checked)}
                className="h-4 w-4 accent-cyan-500"
              />
            </label>
            <select
              value={selectedVehicleId}
              disabled={!overrideBattery}
              onChange={(e) => handleVehicleChange(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white disabled:opacity-50"
            >
              {vehicles.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.display_name} (SoC {Math.round(v.current_soc_percent)}% · SoH{' '}
                  {v.soh_percent !== null ? `${Math.round(v.soh_percent)}%` : 'Unknown'})
                </option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-2.5">
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">
                  Test SoC (%)
                </label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  disabled={!overrideBattery}
                  value={socOverride}
                  onChange={(e) => setSocOverride(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-1.5 font-mono text-white disabled:opacity-50"
                />
              </div>
              <div>
                <label className="mb-1 block text-[11px] text-slate-400">
                  Test SoH (%)
                </label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  disabled={!overrideBattery}
                  value={sohOverride}
                  onChange={(e) => setSohOverride(e.target.value)}
                  className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-1.5 font-mono text-white disabled:opacity-50"
                />
              </div>
            </div>
          </div>

          <div className="space-y-2 rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
            <p className="font-semibold text-slate-200">Mark station unavailable</p>
            <select
              value={unavailableStationId}
              onChange={(e) => setUnavailableStationId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-2 text-xs text-white"
            >
              <option value="">None (keep current stations)</option>
              {stations.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.type} · {s.availability})
                </option>
              ))}
            </select>
          </div>

          <div className="space-y-2 rounded-xl border border-slate-800 bg-[#0f172a] p-3.5">
            <label className="block font-semibold text-slate-200">
              Scale payload factor (1 = unchanged)
            </label>
            <input
              type="number"
              step="0.1"
              min="0.2"
              max="3"
              value={payloadScale}
              onChange={(e) => setPayloadScale(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-1.5 font-mono text-white"
            />
            <label className="flex cursor-pointer items-center gap-2 pt-1 text-slate-300">
              <input
                type="checkbox"
                checked={addUrgent}
                onChange={(e) => setAddUrgent(e.target.checked)}
                className="h-4 w-4 accent-cyan-500"
              />
              Add urgent delivery (40 kg · Sadar Bazaar)
            </label>
          </div>

          {error && (
            <div className="rounded-lg border border-red-500/40 bg-red-950/30 p-3 text-red-200">
              {error}
            </div>
          )}

          <button
            type="button"
            disabled={loading}
            onClick={() => void handleRun()}
            className="flex w-full items-center justify-center gap-2 rounded-lg bg-cyan-500 px-4 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400 disabled:opacity-50"
          >
            {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
            Run what-if simulation
          </button>

          {result && (
            <div className="space-y-3 rounded-xl border border-cyan-500/35 bg-cyan-950/20 p-4">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-cyan-200">
                  Simulation diff
                </span>
                <DemoDataBadge source={result.data_source} compact />
              </div>

              <div className="grid grid-cols-2 gap-2.5 font-mono tabular-nums">
                <div className="rounded-lg bg-[#0b1322] p-2.5">
                  <p className="font-sans text-[10px] text-slate-400">
                    Delta total cost
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-white">
                    {fmtSignedInr(result.diff.delta_total_inr)}
                  </p>
                </div>
                <div className="rounded-lg bg-[#0b1322] p-2.5">
                  <p className="font-sans text-[10px] text-slate-400">
                    Delta duration
                  </p>
                  <p className="mt-0.5 text-sm font-semibold text-white">
                    {fmtSigned(result.diff.delta_minutes, 1, 'min')}
                  </p>
                </div>
              </div>

              <p className="text-[11px] text-slate-300">
                Changed vehicles:{' '}
                <span className="font-mono">
                  {changedNames.length ? changedNames.join(', ') : 'None'}
                </span>
              </p>

              <ul className="space-y-1 text-[11px] text-slate-300">
                {result.diff.notes.map((n, i) => (
                  <li key={i}>· {n}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
