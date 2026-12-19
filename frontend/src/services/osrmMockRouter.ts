// Demo/mock-mode-only road router backed by the public OSRM driving endpoint.
// In live mode (VITE_USE_MOCKS=false with backend capability), the backend performs routing.

import type { DistanceSource, GeometrySource, Objective } from '@/types/enums';
import { haversineKm } from '@/utils/geo';

export type GeoPoint = {
  latitude: number;
  longitude: number;
};

export type RoadRouteResult = {
  distanceKm: number;
  durationMinutes: number;
  coordinates: [number, number][]; // GeoJSON [lon, lat]
  geometrySource: GeometrySource;
  distanceSource: DistanceSource;
  summary: string | null;
};

export type RealRoadFetchResult = {
  primary: RoadRouteResult;
  alternatives: RoadRouteResult[];
};

type OsrmRoute = {
  distance: number; // meters
  duration: number; // seconds
  geometry: {
    type: 'LineString';
    coordinates: [number, number][];
  };
  legs?: { summary?: string }[];
};

type OsrmResponse = {
  code: string;
  routes?: OsrmRoute[];
};

const OSRM_BASE = 'https://router.project-osrm.org/route/v1/driving';
const REQUEST_TIMEOUT_MS = 7000;
const routeCache = new Map<string, RealRoadFetchResult>();

function makeCacheKey(points: GeoPoint[], requestAlternatives: boolean): string {
  const coordKey = points
    .map((p) => `${p.longitude.toFixed(5)},${p.latitude.toFixed(5)}`)
    .join(';');
  return `${requestAlternatives ? 'alt' : 'one'}:${coordKey}`;
}

function summarizeRoute(r: OsrmRoute): string | null {
  const parts = (r.legs ?? [])
    .map((l) => l.summary?.trim())
    .filter((s): s is string => Boolean(s));
  if (parts.length === 0) return null;
  return Array.from(new Set(parts)).join(' → ');
}

function buildFallbackRoute(points: GeoPoint[]): RoadRouteResult {
  let km = 0;
  for (let i = 1; i < points.length; i++) {
    km += haversineKm(points[i - 1], points[i]);
  }
  const estKm = Number(Math.max(0.5, km * 1.28).toFixed(2));
  const estMin = Math.max(2, Math.round((estKm / 26) * 60));
  return {
    distanceKm: estKm,
    durationMinutes: estMin,
    coordinates: points.map((p) => [p.longitude, p.latitude]),
    geometrySource: 'straight_line',
    distanceSource: 'estimated',
    summary: 'Straight-line fallback (road routing unreachable)',
  };
}

function pickBestRoute(
  candidates: RoadRouteResult[],
  objective: Objective,
): { primary: RoadRouteResult; alternatives: RoadRouteResult[] } {
  if (candidates.length <= 1) {
    return { primary: candidates[0], alternatives: [] };
  }

  const ranked = [...candidates].sort((a, b) => {
    switch (objective) {
      case 'distance':
      case 'energy':
      case 'battery_wear':
        if (a.distanceKm !== b.distanceKm) return a.distanceKm - b.distanceKm;
        return a.durationMinutes - b.durationMinutes;
      case 'time':
        if (a.durationMinutes !== b.durationMinutes) {
          return a.durationMinutes - b.durationMinutes;
        }
        return a.distanceKm - b.distanceKm;
      case 'balanced':
      default: {
        const minDist = Math.min(...candidates.map((c) => c.distanceKm)) || 1;
        const minDur = Math.min(...candidates.map((c) => c.durationMinutes)) || 1;
        const scoreA = 0.55 * (a.distanceKm / minDist) + 0.45 * (a.durationMinutes / minDur);
        const scoreB = 0.55 * (b.distanceKm / minDist) + 0.45 * (b.durationMinutes / minDur);
        return scoreA - scoreB;
      }
    }
  });

  return {
    primary: ranked[0],
    alternatives: ranked.slice(1),
  };
}

export async function fetchRealRoadRoute(
  points: GeoPoint[],
  objective: Objective = 'balanced',
  requestAlternatives = false,
): Promise<RealRoadFetchResult> {
  if (points.length < 2) {
    const fb = buildFallbackRoute(points);
    return { primary: fb, alternatives: [] };
  }

  const useAlt = requestAlternatives && points.length === 2;
  const cacheKey = makeCacheKey(points, useAlt);
  const cached = routeCache.get(cacheKey);
  if (cached) {
    const allCached = [cached.primary, ...cached.alternatives].map((r) => ({
      ...r,
      geometrySource: 'cache' as GeometrySource,
      distanceSource: 'cache' as DistanceSource,
    }));
    return pickBestRoute(allCached, objective);
  }

  const coordStr = points
    .map((p) => `${p.longitude.toFixed(6)},${p.latitude.toFixed(6)}`)
    .join(';');
  const url = `${OSRM_BASE}/${coordStr}?overview=full&geometries=geojson&alternatives=${
    useAlt ? 'true' : 'false'
  }`;

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

  try {
    const res = await fetch(url, { signal: controller.signal });
    if (!res.ok) {
      throw new Error(`OSRM HTTP ${res.status}`);
    }
    const data = (await res.json()) as OsrmResponse;
    if (data.code !== 'Ok' || !data.routes || data.routes.length === 0) {
      throw new Error(`OSRM code ${data.code}`);
    }

    const mapped: RoadRouteResult[] = data.routes
      .filter((r) => Array.isArray(r.geometry?.coordinates) && r.geometry.coordinates.length >= 2)
      .map((r) => ({
        distanceKm: Number((r.distance / 1000).toFixed(2)),
        durationMinutes: Number(Math.max(1, r.duration / 60).toFixed(1)),
        coordinates: r.geometry.coordinates,
        geometrySource: 'osrm',
        distanceSource: 'osrm',
        summary: summarizeRoute(r),
      }));

    if (mapped.length === 0) {
      throw new Error('OSRM returned empty geometry');
    }

    const picked = pickBestRoute(mapped, objective);
    routeCache.set(cacheKey, picked);
    return picked;
  } catch {
    return {
      primary: buildFallbackRoute(points),
      alternatives: [],
    };
  } finally {
    globalThis.clearTimeout(timeoutId);
  }
}

export function orderStopsNearestRoad<T extends { latitude: number; longitude: number }>(
  start: GeoPoint,
  items: T[],
): T[] {
  if (items.length <= 2) return [...items];
  const remaining = [...items];
  const ordered: T[] = [];
  let cursor: GeoPoint = start;

  while (remaining.length > 0) {
    let bestIdx = 0;
    let bestDist = Infinity;
    for (let i = 0; i < remaining.length; i++) {
      const d = haversineKm(cursor, remaining[i]);
      if (d < bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }
    const [next] = remaining.splice(bestIdx, 1);
    ordered.push(next);
    cursor = next;
  }
  return ordered;
}
