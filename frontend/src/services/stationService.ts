import type { Station, StationListResponse } from '@/types/api';
import type { StationAvailability } from '@/types/enums';
import { mockStore } from '@/data/mockStore';
import { ApiError, apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const stationService = {
  async list(params?: {
    lat?: number;
    lon?: number;
    radius_km?: number;
    type?: string;
    connector?: string;
    min_confidence?: string;
    limit?: number;
    state?: string;
    city?: string;
    operator?: string;
    charging_type?: string;
    min_power_kw?: number;
    compatible_with_vehicle_id?: number;
  }): Promise<StationListResponse> {
    if (shouldMockFeature('route_recommend')) {
      await mockDelay(180);
      const items = mockStore.getStations(params);
      return {
        items: params?.limit ? items.slice(0, params.limit) : items,
        count: items.length,
        data_as_of: '2026-12-19T00:00:00Z',
      };
    }
    const qs = new URLSearchParams();
    if (params?.lat !== undefined) qs.set('lat', String(params.lat));
    if (params?.lon !== undefined) qs.set('lon', String(params.lon));
    if (params?.radius_km !== undefined) qs.set('radius_km', String(params.radius_km));
    if (params?.type) qs.set('type', params.type);
    if (params?.connector) qs.set('connector', params.connector);
    if (params?.min_confidence) qs.set('min_confidence', params.min_confidence);
    if (params?.limit !== undefined) qs.set('limit', String(params.limit));
    if (params?.state) qs.set('state', params.state);
    if (params?.city) qs.set('city', params.city);
    if (params?.operator) qs.set('operator', params.operator);
    if (params?.charging_type) qs.set('charging_type', params.charging_type);
    if (params?.min_power_kw !== undefined) qs.set('min_power_kw', String(params.min_power_kw));
    if (params?.compatible_with_vehicle_id !== undefined) qs.set('compatible_with_vehicle_id', String(params.compatible_with_vehicle_id));
    const query = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<StationListResponse>(`/api/stations${query}`, { auth: false });
  },

  async overrideAvailability(
    id: string,
    availability: StationAvailability,
  ): Promise<Station> {
    if (shouldMockFeature('fleet_optimize')) {
      await mockDelay(200);
      const updated = mockStore.overrideStation(id, availability);
      if (!updated) throw new ApiError(404, 'NOT_FOUND', 'Station not found.');
      return updated;
    }
    return apiRequest<Station>(`/api/stations/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: { availability },
    });
  },
};
