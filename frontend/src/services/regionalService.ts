import type { Dealer, GovernmentSource, ListResponse, Manufacturer, RegionalCoverage, StationListResponse } from '@/types/api';
import { FIXTURE_REGIONAL_COVERAGE, FIXTURE_REGIONAL_DEALERS, FIXTURE_REGIONAL_MANUFACTURERS, FIXTURE_REGIONAL_POLICIES } from '@/data/fixtures';
import { mockStore } from '@/data/mockStore';
import { ApiError, apiRequest, mockDelay, shouldMockFeature } from './apiClient';

let regionalDemo = false;
const mockMode = () => shouldMockFeature('regional_data');
const useFallback = async <T,>(fallback: () => T): Promise<T> => { regionalDemo = true; await mockDelay(160); return fallback(); };
async function liveOrFixture<T>(path: string, fallback: () => T): Promise<T> {
  if (mockMode()) return useFallback(fallback);
  try { return await apiRequest<T>(path, { auth: false }); }
  catch (error) {
    if (error instanceof ApiError && (error.status === 0 || error.status === 404 || (error.status === 500 && error.code === 'INTERNAL'))) return useFallback(fallback);
    throw error;
  }
}

export const regionalService = {
  isDemo() { return regionalDemo; },
  resetDemoStatus() { regionalDemo = false; },
  catalog(params: Record<string, string | number | boolean | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== '') qs.set(key, String(value)); });
    return liveOrFixture<ListResponse<import('@/types/api').CatalogVehicle>>(`/api/catalog/vehicles?${qs}`, () => mockStore.getCatalog() as ListResponse<import('@/types/api').CatalogVehicle>);
  },
  dealers(params: Record<string, string | number | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value) qs.set(key, String(value)); });
    return liveOrFixture<{ items: Dealer[]; count: number; page: number; page_size: number; data_as_of: string | null }>(`/api/dealers?${qs}`, () => {
      const items = FIXTURE_REGIONAL_DEALERS;
      return { items, count: items.length, page: 1, page_size: 50, data_as_of: null };
    });
  },
  stations(params: Record<string, string | number | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== '') qs.set(key, String(value)); });
    return liveOrFixture<StationListResponse>(`/api/stations?${qs}`, () => {
      let items = mockStore.getStations({ connector: typeof params.connector === 'string' ? params.connector : undefined });
      if (params.state) items = items.filter(s => s.state?.toLowerCase() === String(params.state).toLowerCase());
      if (params.city) items = items.filter(s => s.city?.toLowerCase() === String(params.city).toLowerCase());
      if (params.operator) items = items.filter(s => s.operator?.toLowerCase().includes(String(params.operator).toLowerCase()));
      if (params.min_power_kw !== undefined) items = items.filter(s => s.power_kw !== null && s.power_kw >= Number(params.min_power_kw));
      if (params.compatible_with_vehicle_id !== undefined) {
        const vehicle = mockStore.getVehicles().find(v => v.id === Number(params.compatible_with_vehicle_id));
        items = items.map(s => { const known = s.connector_types.filter(c => !['unknown','other'].includes(c)); return { ...s, connector_compatible: vehicle?.connector_type && known.length ? known.includes(vehicle.connector_type) : null }; });
      }
      const limited = items.slice(0, Number(params.limit) || 500);
      return { items: limited, count: items.length, data_as_of: null };
    });
  },
  manufacturers() { return liveOrFixture<Manufacturer[]>('/api/manufacturers', () => FIXTURE_REGIONAL_MANUFACTURERS); },
  policies() { return liveOrFixture<GovernmentSource[]>('/api/gov-sources', () => FIXTURE_REGIONAL_POLICIES); },
  coverage() { return liveOrFixture<RegionalCoverage>('/api/regional/coverage', () => FIXTURE_REGIONAL_COVERAGE); },
};
