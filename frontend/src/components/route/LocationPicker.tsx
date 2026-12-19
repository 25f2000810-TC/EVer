import { useEffect, useState } from 'react';
import { MapPin, Search } from 'lucide-react';
import type { GeocodeItem, LatLng } from '@/types/api';
import { geocodeService } from '@/services/geocodeService';
import { DEMO_PLACES } from '@/data/fixtures';

export function LocationPicker({
  label,
  value,
  onChange,
  idPrefix,
}: {
  label: string;
  value: LatLng;
  onChange: (next: LatLng) => void;
  idPrefix: string;
}) {
  const [query, setQuery] = useState(value.label ?? '');
  const [results, setResults] = useState<GeocodeItem[]>([]);
  const [open, setOpen] = useState(false);
  const [manual, setManual] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setQuery(value.label ?? '');
  }, [value.label]);

  const handleSearch = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await geocodeService.search(query);
      setResults(res.items);
      setOpen(true);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : 'Geocoding unavailable. Pick a demo place or enter coordinates manually.',
      );
      setResults(DEMO_PLACES);
      setOpen(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between gap-2">
        <label
          htmlFor={`${idPrefix}-search`}
          className="text-xs font-medium text-slate-300"
        >
          {label}
        </label>
        <button
          type="button"
          onClick={() => setManual((v) => !v)}
          className="text-[11px] text-cyan-300 hover:underline"
        >
          {manual ? 'Search place' : 'Manual lat/lon'}
        </button>
      </div>

      {!manual ? (
        <div className="relative">
          <div className="flex gap-1.5">
            <div className="relative flex-1">
              <MapPin
                className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-slate-500"
                aria-hidden="true"
              />
              <input
                id={`${idPrefix}-search`}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setOpen(false);
                }}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    void handleSearch();
                  }
                }}
                placeholder="Search place or select preset..."
                className="w-full rounded-lg border border-slate-700 bg-[#0b1322] py-2 pl-8 pr-3 text-xs text-white placeholder:text-slate-500"
              />
            </div>
            <button
              type="button"
              onClick={() => void handleSearch()}
              disabled={loading}
              aria-label={`Search ${label}`}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-[#131e33] px-2.5 text-xs text-slate-200 transition-colors hover:border-cyan-500/50 hover:text-cyan-200 disabled:opacity-50"
            >
              <Search className="h-3.5 w-3.5" aria-hidden="true" />
              {loading ? '...' : 'Find'}
            </button>
          </div>

          <select
            aria-label={`${label} demo place preset`}
            value=""
            onChange={(e) => {
              const p = DEMO_PLACES.find((x) => x.label === e.target.value);
              if (p) {
                onChange({
                  label: p.label,
                  latitude: p.latitude,
                  longitude: p.longitude,
                });
                setOpen(false);
              }
            }}
            className="mt-1.5 w-full rounded-lg border border-slate-800 bg-[#0b1322] px-2.5 py-1.5 text-[11px] text-slate-300"
          >
            <option value="">Quick select demo place...</option>
            {DEMO_PLACES.map((p) => (
              <option key={p.label} value={p.label}>
                {p.label} ({p.latitude.toFixed(4)}, {p.longitude.toFixed(4)})
              </option>
            ))}
          </select>

          {error && (
            <p className="mt-1 text-[11px] text-amber-300">{error}</p>
          )}

          {open && results.length > 0 && (
            <div className="absolute left-0 right-0 z-30 mt-1 max-h-48 overflow-y-auto rounded-lg border border-slate-700 bg-[#0f172a] p-1 shadow-xl">
              {results.map((item) => (
                <button
                  key={`${item.label}-${item.latitude}`}
                  type="button"
                  onClick={() => {
                    onChange({
                      label: item.label,
                      latitude: item.latitude,
                      longitude: item.longitude,
                    });
                    setOpen(false);
                  }}
                  className="flex w-full items-center justify-between gap-2 rounded-md px-2.5 py-1.5 text-left text-xs text-slate-200 hover:bg-slate-800"
                >
                  <span className="truncate">{item.label}</span>
                  <span className="shrink-0 font-mono text-[10px] text-slate-400">
                    {item.source}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-2">
          <div>
            <input
              type="number"
              step="0.0001"
              aria-label={`${label} latitude`}
              value={value.latitude}
              onChange={(e) =>
                onChange({
                  ...value,
                  label: value.label || 'Custom point',
                  latitude: Number(e.target.value),
                })
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-1.5 font-mono text-xs text-white"
              placeholder="Latitude"
            />
          </div>
          <div>
            <input
              type="number"
              step="0.0001"
              aria-label={`${label} longitude`}
              value={value.longitude}
              onChange={(e) =>
                onChange({
                  ...value,
                  label: value.label || 'Custom point',
                  longitude: Number(e.target.value),
                })
              }
              className="w-full rounded-lg border border-slate-700 bg-[#0b1322] px-2.5 py-1.5 font-mono text-xs text-white"
              placeholder="Longitude"
            />
          </div>
        </div>
      )}

      <p className="font-mono text-[10px] text-slate-500 tabular-nums">
        {value.latitude.toFixed(4)}, {value.longitude.toFixed(4)}
      </p>
    </div>
  );
}
