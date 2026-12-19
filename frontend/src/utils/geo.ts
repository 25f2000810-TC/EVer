// Single conversion helper for GeoJSON [longitude, latitude] -> Leaflet [latitude, longitude].
// Do NOT convert GeoJSON coordinate order anywhere else in the codebase.

import type { LatLngExpression } from 'leaflet';

export function toLatLngs(
  coordinates: [number, number][] | null | undefined,
): [number, number][] {
  if (!coordinates || !Array.isArray(coordinates)) return [];
  return coordinates.map(([lon, lat]) => [lat, lon]);
}

export function toLeafletPoint(
  point: { latitude: number; longitude: number },
): LatLngExpression {
  return [point.latitude, point.longitude];
}

export function haversineKm(
  a: { latitude: number; longitude: number },
  b: { latitude: number; longitude: number },
): number {
  const R = 6371;
  const dLat = ((b.latitude - a.latitude) * Math.PI) / 180;
  const dLon = ((b.longitude - a.longitude) * Math.PI) / 180;
  const lat1 = (a.latitude * Math.PI) / 180;
  const lat2 = (b.latitude * Math.PI) / 180;
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLon / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}
