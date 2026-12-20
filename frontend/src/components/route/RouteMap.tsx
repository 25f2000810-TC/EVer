import { Fragment, useEffect, useMemo, useState } from 'react';
import {
  CircleMarker,
  MapContainer,
  Marker,
  Polyline,
  Popup,
  TileLayer,
  useMap,
} from 'react-leaflet';
import L from 'leaflet';
import type {
  ChargingStop,
  LatLng,
  RouteBlock,
  RouteStop,
  Station,
} from '@/types/api';
import type { MatrixSource } from '@/types/enums';
import { toLatLngs, toLeafletPoint } from '@/utils/geo';
import {
  BASEMAP_SESSION_KEY,
  LABELS_SESSION_KEY,
  MAP_LAYERS,
  type BasemapId,
} from '@/utils/mapLayers';
import {
  fmtDateTime,
  fmtNumber,
  fmtPercent,
  formatAvailability,
  humanizeEnum,
} from '@/utils/format';
import {
  EstimatedDistanceBadge,
  StationAvailabilityBadge,
} from '@/components/common/Badges';

export type MultiRouteLayer = {
  id: string;
  label: string;
  color: string;
  route: RouteBlock;
  stops?: RouteStop[];
  best?: boolean;
  dashed?: boolean;
};

export type AlternativeRouteLayer = {
  coordinates: [number, number][]; // GeoJSON [lon, lat]
  distanceKm: number;
  durationMinutes: number;
  summary: string | null;
};

type MapStation = Station & {
  connector_compatible?: boolean | null;
};

function makeNumberIcon(label: string, color: string) {
  return L.divIcon({
    className: 'ever-stop-marker',
    html: `<div style="display:flex;align-items:center;justify-content:center;width:22px;height:22px;border-radius:9999px;background:${color};border:2px solid #ffffff;color:#020617;font-size:10px;font-weight:700;font-family:ui-monospace,SFMono-Regular,monospace;box-shadow:0 2px 6px rgba(0,0,0,0.55);">${label}</div>`,
    iconSize: [22, 22],
    iconAnchor: [11, 11],
    popupAnchor: [0, -10],
  });
}

function readMapSetting<T extends string>(key: string, fallback: T, allowed: T[]): T {
  try {
    const stored = window.sessionStorage.getItem(key) as T | null;
    return stored && allowed.includes(stored) ? stored : fallback;
  } catch {
    return fallback;
  }
}

function FitBounds({ points }: { points: [number, number][] }) {
  const map = useMap();
  const key = useMemo(
    () =>
      points
        .filter((_, idx) => idx === 0 || idx === points.length - 1 || idx % 8 === 0)
        .map(([a, b]) => `${a.toFixed(4)},${b.toFixed(4)}`)
        .join('|'),
    [points],
  );

  useEffect(() => {
    if (points.length === 0) return;
    if (points.length === 1) {
      map.setView(points[0], 13, { animate: false });
      return;
    }
    const bounds = L.latLngBounds(points);
    map.fitBounds(bounds, { padding: [36, 36], maxZoom: 14, animate: false });
  }, [map, key, points]);

  return null;
}

export function RouteMap({
  origin,
  destination,
  depot,
  route,
  alternativeRoutes = [],
  multiRoutes,
  chargingStops = [],
  stations = [],
  heightClass = 'h-[360px]',
  onToggleStationUnavailable,
  overriddenIds = [],
  matrixSource,
}: {
  origin?: LatLng;
  destination?: LatLng;
  depot?: LatLng;
  route?: RouteBlock | null;
  alternativeRoutes?: AlternativeRouteLayer[];
  multiRoutes?: MultiRouteLayer[];
  chargingStops?: ChargingStop[];
  stations?: MapStation[];
  heightClass?: string;
  onToggleStationUnavailable?: (station: Station) => void;
  overriddenIds?: string[];
  matrixSource?: MatrixSource;
}) {
  const [tileError, setTileError] = useState(false);
  const [basemap, setBasemap] = useState<BasemapId>(() => readMapSetting(BASEMAP_SESSION_KEY, 'satellite', ['satellite', 'dark']));
  const [labelsVisible, setLabelsVisible] = useState(() => readMapSetting(LABELS_SESSION_KEY, 'on', ['on', 'off']) === 'on');

  useEffect(() => {
    try { window.sessionStorage.setItem(BASEMAP_SESSION_KEY, basemap); } catch { /* storage may be unavailable */ }
  }, [basemap]);
  useEffect(() => {
    try { window.sessionStorage.setItem(LABELS_SESSION_KEY, labelsVisible ? 'on' : 'off'); } catch { /* storage may be unavailable */ }
  }, [labelsVisible]);

  const primaryLine = useMemo(
    () => (route?.geometry ? toLatLngs(route.geometry.coordinates) : []),
    [route],
  );

  const altLines = useMemo(
    () =>
      alternativeRoutes.map((alt, idx) => ({
        ...alt,
        id: `alt-${idx}-${alt.distanceKm}`,
        positions: toLatLngs(alt.coordinates),
      })),
    [alternativeRoutes],
  );

  const hasUnavailableGeometry = useMemo(() => {
    if (multiRoutes && multiRoutes.length > 0) {
      return multiRoutes.some(
        (m) =>
          m.route.geometry_source === 'straight_line' ||
          m.route.geometry_source === 'none',
      );
    }
    if (!route) return false;
    return (
      route.geometry_source === 'straight_line' ||
      route.geometry_source === 'none'
    );
  }, [route, multiRoutes]);

  const realRoadSource = useMemo<'osrm' | 'cache' | null>(() => {
    if (multiRoutes && multiRoutes.length > 0) {
      if (multiRoutes.some((m) => m.route.geometry_source === 'osrm')) return 'osrm';
      if (multiRoutes.some((m) => m.route.geometry_source === 'cache')) return 'cache';
      return null;
    }
    if (route?.geometry_source === 'osrm') return 'osrm';
    if (route?.geometry_source === 'cache') return 'cache';
    return null;
  }, [route, multiRoutes]);

  const isEstimatedDistance = useMemo(() => {
    if (multiRoutes && multiRoutes.length > 0) {
      return multiRoutes.some((m) => m.route.distance_source === 'estimated') || matrixSource === 'haversine';
    }
    return route?.distance_source === 'estimated' || matrixSource === 'haversine';
  }, [route, multiRoutes, matrixSource]);

  const fitPoints = useMemo<[number, number][]>(() => {
    const pts: [number, number][] = [];
    if (origin) pts.push([origin.latitude, origin.longitude]);
    if (destination) pts.push([destination.latitude, destination.longitude]);
    if (depot) pts.push([depot.latitude, depot.longitude]);
    primaryLine.forEach((p) => pts.push(p));
    altLines.forEach((a) => a.positions.forEach((p) => pts.push(p)));
    multiRoutes?.forEach((m) => {
      toLatLngs(m.route.geometry?.coordinates).forEach((p) => pts.push(p));
    });
    chargingStops.forEach((s) => pts.push([s.latitude, s.longitude]));
    if (pts.length === 0) {
      stations.slice(0, 8).forEach((s) => pts.push([s.latitude, s.longitude]));
    }
    if (pts.length === 0) pts.push([23.1815, 79.9864]);
    return pts;
  }, [origin, destination, depot, primaryLine, altLines, multiRoutes, chargingStops, stations]);

  return (
    <div className="overflow-hidden rounded-xl border border-slate-800 bg-[#0b1426]">
      {hasUnavailableGeometry || isEstimatedDistance ? (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/25 bg-amber-950/30 px-3 py-1.5 text-[11px] text-amber-200">
          {hasUnavailableGeometry && (
            <span>
              <strong>Road route unavailable</strong> — showing labelled dashed
              straight-line estimate between stops.
            </span>
          )}
          {isEstimatedDistance && <EstimatedDistanceBadge />}
        </div>
      ) : realRoadSource ? (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-cyan-500/25 bg-cyan-950/25 px-3 py-1.5 text-[11px] text-cyan-200">
          <span>
            <strong>Real road route active</strong> (
            {realRoadSource === 'cache' ? 'cached OSRM' : 'OSRM'})
            {altLines.length > 0
              ? ` · ${altLines.length} alternative${altLines.length > 1 ? 's' : ''} shown dashed`
              : ''}
          </span>
        </div>
      ) : null}

      <div className={`relative w-full ${heightClass}`}>
        <MapContainer
          center={fitPoints[0]}
          zoom={12}
          className="h-full w-full"
          scrollWheelZoom={true}
          attributionControl={false}
        >
          <TileLayer
            key={basemap}
            url={basemap === 'satellite' ? MAP_LAYERS.satellite.url : MAP_LAYERS.dark.url}
            attribution={basemap === 'satellite' ? MAP_LAYERS.satellite.attribution : MAP_LAYERS.dark.attribution}
            maxNativeZoom={basemap === 'satellite' ? MAP_LAYERS.satellite.maxNativeZoom : undefined}
            maxZoom={basemap === 'satellite' ? MAP_LAYERS.satellite.maxZoom : 19}
            className={basemap === 'dark' ? 'ever-map-tiles' : undefined}
            eventHandlers={{ tileerror: () => setTileError(true), tileload: () => setTileError(false) }}
          />
          {basemap === 'satellite' && labelsVisible && MAP_LAYERS.labels.map((layer) => (
            <TileLayer key={layer.name} url={layer.url} pane="overlayPane" />
          ))}
          <FitBounds points={fitPoints} />

          {/* Alternative road routes (behind primary route) */}
          {altLines.map((alt) =>
            alt.positions.length >= 2 ? (
              <Polyline
                key={alt.id}
                positions={alt.positions}
                pathOptions={{
                  color: '#64748b',
                  weight: 3,
                  opacity: 0.6,
                  dashArray: '6 8',
                }}
              >
                <Popup>
                  <div className="space-y-1 text-xs">
                    <p className="font-semibold text-slate-200">Alternative road route</p>
                    <p className="font-mono text-[11px] text-slate-300">
                      {fmtNumber(alt.distanceKm, 1, 'km')} ·{' '}
                      {Math.round(alt.durationMinutes)} min
                    </p>
                    {alt.summary && (
                      <p className="text-[11px] text-slate-400">Via {alt.summary}</p>
                    )}
                  </div>
                </Popup>
              </Polyline>
            ) : null,
          )}

          {/* Road geometry is shown as returned; only declared straight-line results get a fallback. */}
          {route && (primaryLine.length >= 2 || ((route.geometry_source === 'straight_line' || route.geometry_source === 'none') && origin && destination)) && (
            <>
              <Polyline
                positions={primaryLine.length >= 2 ? primaryLine : [[origin!.latitude, origin!.longitude], [destination!.latitude, destination!.longitude]]}
                pathOptions={{
                  color: '#ffffff', weight: 11, opacity: 0.9,
                  ...(route.geometry_source === 'straight_line' || route.geometry_source === 'none' ? { dashArray: '8 8' } : {}),
                }}
              />
              <Polyline
                positions={primaryLine.length >= 2 ? primaryLine : [[origin!.latitude, origin!.longitude], [destination!.latitude, destination!.longitude]]}
                pathOptions={
                  route.geometry_source === 'straight_line' || route.geometry_source === 'none'
                    ? {
                        color: '#FF2BD6',
                        weight: 5,
                        dashArray: '8 8',
                        opacity: 0.95,
                      }
                    : {
                        color: '#FF2BD6',
                        weight: 5,
                        opacity: 0.95,
                      }
                }
              >
                <Popup>
                  <div className="space-y-1 text-xs">
                    <p className="font-semibold text-white">Selected route</p>
                    <p className="font-mono text-[11px] text-slate-300">
                      {fmtNumber(route.distance_km, 1, 'km')} ·{' '}
                      {Math.round(route.duration_minutes)} min
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Source: {humanizeEnum(route.geometry_source)}
                    </p>
                  </div>
                </Popup>
              </Polyline>
            </>
          )}

          {/* Multi-vehicle fleet routes */}
          {multiRoutes?.map((layer) => {
            const routeStops = layer.stops ?? [];
            const coords = toLatLngs(layer.route.geometry?.coordinates);
            const fallbackCoords = routeStops.map((s) => [s.latitude, s.longitude] as [number, number]);
            const deliveryNumbers = new Map(routeStops.filter((s) => s.type === 'delivery').map((stop, idx) => [stop, String(idx + 1)]));
            const line = coords.length >= 2 ? coords : (layer.route.geometry_source === 'straight_line' || layer.route.geometry_source === 'none' ? fallbackCoords : []);
            if (line.length < 2) return null;
            const isStraight = layer.route.geometry_source === 'straight_line' || layer.route.geometry_source === 'none';
            return (
              <Fragment key={layer.id}>
                <Polyline
                  positions={line}
                  pathOptions={{
                    color: '#ffffff', weight: 11, opacity: 0.9,
                    ...(isStraight || layer.dashed ? { dashArray: '8 8' } : {}),
                  }}
                />
                <Polyline
                  positions={line}
                  pathOptions={{
                    color: layer.best ? '#FF2BD6' : layer.color,
                    weight: layer.best ? 7 : 5,
                    opacity: 0.95,
                    ...(isStraight || layer.dashed ? { dashArray: '7 7' } : {}),
                  }}
                >
                  <Popup>
                    <div className="space-y-1 text-xs">
                      <p className="font-semibold text-white">{layer.label}</p>
                      <p className="font-mono text-[11px] text-slate-300">
                        {fmtNumber(layer.route.distance_km, 1, 'km')} ·{' '}
                        {Math.round(layer.route.duration_minutes)} min
                      </p>
                      <p className="text-[11px] text-slate-400">
                        Source: {humanizeEnum(layer.route.geometry_source)}
                      </p>
                    </div>
                  </Popup>
                </Polyline>

                {routeStops.map((stop, idx) => (
                  <Marker
                    key={`${layer.id}-stop-${stop.ref_id ?? idx}-${stop.type}`}
                    position={[stop.latitude, stop.longitude]}
                    icon={makeNumberIcon(stop.type === 'depot' ? 'D' : stop.type === 'charge' ? 'C' : stop.type === 'swap' ? 'S' : deliveryNumbers.get(stop) ?? String(idx + 1), layer.color)}
                  >
                    <Popup>
                      <div className="space-y-0.5 text-xs">
                        <p className="font-semibold text-white">
                          {layer.label} · {humanizeEnum(stop.type)}{stop.type === 'delivery' ? ` #${stop.ref_id ?? idx}` : ''}
                        </p>
                        <p className="text-[11px] text-slate-300">
                          ETA {Math.round(stop.eta_minutes)} min
                        </p>
                        <p className="font-mono text-[11px] text-slate-400">
                          Arrival SoC: {fmtPercent(stop.soc_arrival_percent)}
                        </p>
                      </div>
                    </Popup>
                  </Marker>
                ))}
              </Fragment>
            );
          })}

          {/* Depot marker */}
          {depot && (
            <CircleMarker
              center={toLeafletPoint(depot)}
              radius={8}
              pathOptions={{
                color: '#f8fafc',
                fillColor: '#0ea5e9',
                fillOpacity: 1,
                weight: 2.5,
              }}
            >
              <Popup>
                <div className="text-xs">
                  <p className="font-semibold text-white">Depot</p>
                  <p className="text-slate-300">{depot.label ?? 'Fleet Depot'}</p>
                  <p className="mt-1 font-mono text-[10px] text-slate-400">
                    {depot.latitude.toFixed(4)}, {depot.longitude.toFixed(4)}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          )}

          {/* Origin marker */}
          {origin && (
            <CircleMarker
              center={toLeafletPoint(origin)}
              radius={8}
              pathOptions={{
                color: '#ecfeff',
                fillColor: '#10b981',
                fillOpacity: 1,
                weight: 2.5,
              }}
            >
              <Popup>
                <div className="text-xs">
                  <p className="font-semibold text-emerald-300">Origin</p>
                  <p className="text-slate-200">{origin.label ?? 'Start point'}</p>
                </div>
              </Popup>
            </CircleMarker>
          )}

          {/* Destination marker */}
          {destination && (
            <CircleMarker
              center={toLeafletPoint(destination)}
              radius={8}
              pathOptions={{
                color: '#fff1f2',
                fillColor: '#f43f5e',
                fillOpacity: 1,
                weight: 2.5,
              }}
            >
              <Popup>
                <div className="text-xs">
                  <p className="font-semibold text-rose-300">Destination</p>
                  <p className="text-slate-200">
                    {destination.label ?? 'Drop-off point'}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          )}

          {/* Nearby / fleet stations */}
          {stations.map((st) => {
            const isOverridden =
              Boolean(st.overridden) || overriddenIds.includes(st.id);
            const isUnavailable = st.availability === 'unavailable';
            const fillColor = isUnavailable
              ? '#ef4444'
              : st.type === 'swap'
                ? '#d6b56d'
                : st.connector_compatible === true
                  ? '#38c987'
                  : st.connector_compatible === false
                    ? '#64748b'
                    : '#f59e0b';

            return (
              <CircleMarker
                key={st.id}
                center={[st.latitude, st.longitude]}
                radius={isUnavailable ? 6.5 : 5.5}
                pathOptions={{
                  color: isOverridden ? '#fecaca' : '#0f172a',
                  fillColor,
                  fillOpacity: 0.9,
                  weight: isOverridden ? 2.5 : 1.5,
                }}
              >
                <Popup>
                  <div className="w-56 space-y-1.5 text-xs">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <p className="font-semibold text-white">{st.name}</p>
                        <p className="text-[11px] text-slate-400">
                          {st.type === 'swap' ? 'Battery swap' : 'Plug-in charger'}
                          {st.operator ? ` · ${st.operator}` : ''}
                        </p>
                      </div>
                      <StationAvailabilityBadge availability={st.availability} />
                    </div>

                    {st.connector_compatible !== undefined && (
                      <p className="text-[11px] text-slate-300">
                        Connector fit:{' '}
                        <strong>
                          {st.connector_compatible === true
                            ? 'Compatible'
                            : st.connector_compatible === false
                              ? 'Incompatible'
                              : 'Unknown'}
                        </strong>
                      </p>
                    )}

                    <div className="space-y-0.5 border-t border-slate-800 pt-1.5 text-[11px] text-slate-300">
                      <p>
                        Connectors:{' '}
                        <span className="font-mono">
                          {st.connector_types.length
                            ? st.connector_types.join(', ')
                            : 'Unknown'}
                        </span>
                      </p>
                      <p>
                        Power:{' '}
                        <span className="font-mono">
                          {fmtNumber(st.power_kw, 1, 'kW')}
                        </span>
                      </p>
                      {st.type === 'swap' ? (
                        <p>
                          Swap rate:{' '}
                          <span className="font-mono">
                            {st.swap_price_inr_per_kwh !== null
                              ? `₹${st.swap_price_inr_per_kwh}/kWh`
                              : 'Unknown'}
                          </span>
                        </p>
                      ) : (
                        <p>
                          Tariff:{' '}
                          <span className="font-mono">
                            {st.tariff_inr_per_kwh !== null
                              ? `₹${st.tariff_inr_per_kwh}/kWh`
                              : 'Unknown'}
                          </span>
                        </p>
                      )}
                      <p>
                        Availability: <strong>{formatAvailability(st.availability)}</strong>
                        {isOverridden ? ' (override)' : ''}
                      </p>
                      <p>Confidence: {humanizeEnum(st.data_confidence)}</p>
                    </div>

                    <div className="space-y-0.5 border-t border-slate-800 pt-1.5 text-[10px] text-slate-400">
                      <p>Source: {st.source} ({st.sources.join(', ')})</p>
                      <p>Verified: {fmtDateTime(st.last_verified_at)}</p>
                      <p>Attribution: {st.attribution ?? 'Unknown'}</p>
                    </div>

                    {onToggleStationUnavailable && (
                      <button
                        type="button"
                        onClick={() => onToggleStationUnavailable(st)}
                        className={`mt-1 w-full rounded-md border px-2.5 py-1.5 text-[11px] font-medium transition-colors ${
                          isUnavailable
                            ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-200 hover:bg-emerald-500/25'
                            : 'border-red-500/40 bg-red-500/15 text-red-200 hover:bg-red-500/25'
                        }`}
                      >
                        {isUnavailable
                          ? 'Restore availability (unknown)'
                          : 'Mark unavailable (Scenario B)'}
                      </button>
                    )}
                  </div>
                </Popup>
              </CircleMarker>
            );
          })}

          {/* Active charging/swap stops */}
          {chargingStops.map((stop) => (
            <CircleMarker
              key={`stop-${stop.station_id}`}
              center={[stop.latitude, stop.longitude]}
              radius={9}
              pathOptions={{
                color: '#fef08a',
                fillColor: stop.type === 'swap' ? '#d6b56d' : '#38c987',
                fillOpacity: 1,
                weight: 2.5,
              }}
            >
              <Popup>
                <div className="w-52 space-y-1 text-xs">
                  <p className="font-semibold text-amber-200">
                    {stop.type === 'swap' ? 'Swap Stop' : 'Charging Stop'}: {stop.name}
                  </p>
                  <p className="text-[11px] text-slate-300">
                    Detour: {fmtNumber(stop.detour_km, 1, 'km')} · Est.{' '}
                    {stop.estimated_charge_minutes !== null
                      ? `${stop.estimated_charge_minutes} min`
                      : 'Unknown'}
                  </p>
                  <p className="font-mono text-[11px] text-slate-300">
                    SoC: {fmtPercent(stop.soc_arrival_percent)} →{' '}
                    {fmtPercent(stop.soc_departure_percent)}
                  </p>
                  <p className="text-[10px] text-slate-400">
                    Availability: {formatAvailability(stop.availability)} · Source: {stop.source}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>

        <div className="absolute right-3 top-3 z-[500] flex flex-col gap-1 rounded-lg border border-white/25 bg-slate-950/85 p-2 text-[11px] text-white shadow-xl backdrop-blur-md">
          <label className="flex items-center gap-2">
            <span>Basemap</span>
            <select aria-label="Map basemap" value={basemap} onChange={(e) => setBasemap(e.target.value as BasemapId)} className="rounded border border-white/25 bg-slate-900 px-1.5 py-1 text-white">
              <option value="satellite">Satellite</option><option value="dark">Dark map</option>
            </select>
          </label>
          {basemap === 'satellite' && <label className="flex items-center gap-2"><input type="checkbox" checked={labelsVisible} onChange={(e) => setLabelsVisible(e.target.checked)} /> Labels</label>}
        </div>

        {tileError && (
          <div className="pointer-events-none absolute right-2 top-2 z-[400] rounded-md border border-amber-500/40 bg-[#0f172a]/90 px-2.5 py-1 text-[11px] text-amber-200">
            Map tiles unavailable — coordinates and route report remain active.
          </div>
        )}
      </div>

      {/* Legend and active basemap attribution */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-800 bg-[#091120] px-3 py-2 text-[11px] text-slate-400">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          {(route || (multiRoutes && multiRoutes.length > 0)) && <span className="inline-flex items-center gap-1.5"><span className="h-1 w-4 rounded-full border border-white bg-[#FF2BD6]"/>Best route</span>}
          {multiRoutes?.map((layer) => <span key={`legend-${layer.id}`} className="inline-flex items-center gap-1.5"><span className="h-1 w-4 rounded-full border border-white" style={{ backgroundColor:layer.color }}/>{layer.label}</span>)}
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-emerald-500" />Origin
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-rose-500" />Destination
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-cyan-400" />Compatible charger
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-violet-400" />Swap station
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-amber-400" />Unknown fit
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-full border border-white bg-red-500" />Unavailable
          </span>
        </div>
        <span className="max-w-full text-right text-[10px] text-slate-300 sm:max-w-[46%]">
          {basemap === 'satellite' ? MAP_LAYERS.satellite.attribution : MAP_LAYERS.dark.attribution}
        </span>
      </div>
    </div>
  );
}
