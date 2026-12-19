import type { Dealer, GovernmentSource, ListResponse, Manufacturer, RegionalCoverage, StationListResponse, StationTrustReport } from '@/types/api';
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
  reports(stationId: string) { return apiRequest<StationTrustReport[]>(`/api/stations/${encodeURIComponent(stationId)}/reports`); },
  reportStation(stationId: string, body: Omit<StationTrustReport, 'id' | 'station_id' | 'review_status' | 'created_at'>) {
    return apiRequest<StationTrustReport>(`/api/stations/${encodeURIComponent(stationId)}/reports`, { method: 'POST', body });
  },
  verifyStation(stationId: string, body: { verification_source: string; verification_result: 'operational' | 'out_of_service' | 'non_existent' | 'temporarily_closed' | 'permanently_closed'; confidence: number }) {
    return apiRequest(`/api/stations/${encodeURIComponent(stationId)}/verify`, { method: 'POST', body });
  },
  manufacturers() { return apiRequest<Manufacturer[]>('/api/manufacturers', { auth: false }); },
  policies() { return apiRequest<GovernmentSource[]>('/api/gov-sources', { auth: false }); },
  coverage() { return apiRequest<RegionalCoverage>('/api/regional/coverage', { auth: false }); },
};
