import type { Dealer, GovernmentSource, ListResponse, Manufacturer, RegionalCoverage, StationListResponse } from '@/types/api';
import { apiRequest } from './apiClient';

export const regionalService = {
  catalog(params: Record<string, string | number | boolean | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== '') qs.set(key, String(value)); });
    return apiRequest<ListResponse<import('@/types/api').CatalogVehicle>>(`/api/catalog/vehicles?${qs}`, { auth: false });
  },
  dealers(params: Record<string, string | number | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value) qs.set(key, String(value)); });
    return apiRequest<{ items: Dealer[]; count: number; page: number; page_size: number; data_as_of: string | null }>(`/api/dealers?${qs}`, { auth: false });
  },
  stations(params: Record<string, string | number | undefined>) {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([key, value]) => { if (value !== undefined && value !== '') qs.set(key, String(value)); });
    return apiRequest<StationListResponse>(`/api/stations?${qs}`, { auth: false });
  },
  manufacturers() { return apiRequest<Manufacturer[]>('/api/manufacturers', { auth: false }); },
  policies() { return apiRequest<GovernmentSource[]>('/api/gov-sources', { auth: false }); },
  coverage() { return apiRequest<RegionalCoverage>('/api/regional/coverage', { auth: false }); },
};
