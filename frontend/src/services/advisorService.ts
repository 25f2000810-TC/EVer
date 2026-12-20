import type {
  AppConfig,
  BreakevenResponse,
  AnalyticsFleetResponse,
  ChargingScheduleRequest,
  ChargingScheduleResponse,
  CatalogVehicle,
  ListResponse,
  ScenariosResponse,
} from '@/types/api';
import { apiRequest } from './apiClient';

export const advisorService = {
  async breakeven(
    vehicleId: number,
    kmMin = 40,
    kmMax = 200,
  ): Promise<BreakevenResponse> {
    return apiRequest<BreakevenResponse>(
      `/api/advisor/breakeven?vehicle_id=${encodeURIComponent(String(vehicleId))}&km_min=${kmMin}&km_max=${kmMax}`,
    );
  },

  async catalog(params?: {
    manufacturer?: string;
    category?: string;
    q?: string;
  }): Promise<ListResponse<CatalogVehicle>> {
    const qs = new URLSearchParams();
    if (params?.manufacturer) qs.set('manufacturer', params.manufacturer);
    if (params?.category) qs.set('category', params.category);
    if (params?.q) qs.set('q', params.q);
    const query = qs.toString() ? `?${qs.toString()}` : '';
    return apiRequest<ListResponse<CatalogVehicle>>(
      `/api/catalog/vehicles${query}`,
      { auth: false },
    );
  },

  async analytics(): Promise<AnalyticsFleetResponse> {
    return apiRequest<AnalyticsFleetResponse>('/api/analytics/fleet');
  },

  async config(): Promise<AppConfig> {
    return apiRequest<AppConfig>('/api/config');
  },

  async scenarios(): Promise<ScenariosResponse> {
    return apiRequest<ScenariosResponse>('/api/scenarios');
  },

  async schedule(body: ChargingScheduleRequest): Promise<ChargingScheduleResponse> {
    return apiRequest<ChargingScheduleResponse>('/api/charging/schedule', {
      method: 'POST',
      body,
    });
  },
};
