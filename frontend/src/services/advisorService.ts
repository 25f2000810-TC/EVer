import type {
  BreakevenResponse,
  AnalyticsFleetResponse,
  ChargingScheduleRequest,
  ChargingScheduleResponse,
  CatalogVehicle,
  ListResponse,
  ScenariosResponse,
} from '@/types/api';
import { mockStore } from '@/data/mockStore';
import { apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const advisorService = {
  async breakeven(
    vehicleId: number,
    kmMin = 40,
    kmMax = 200,
  ): Promise<BreakevenResponse> {
    if (shouldMockFeature('breakeven')) {
      await mockDelay(240);
      return mockStore.getBreakeven(vehicleId, kmMin, kmMax);
    }
    return apiRequest<BreakevenResponse>(
      `/api/advisor/breakeven?vehicle_id=${encodeURIComponent(String(vehicleId))}&km_min=${kmMin}&km_max=${kmMax}`,
    );
  },

  async catalog(params?: {
    manufacturer?: string;
    category?: string;
    q?: string;
  }): Promise<ListResponse<CatalogVehicle>> {
    if (shouldMockFeature('catalog')) {
      await mockDelay(160);
      return mockStore.getCatalog(params?.q, params?.category, params?.manufacturer);
    }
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

  async scenarios(): Promise<ScenariosResponse> {
    return apiRequest<ScenariosResponse>('/api/scenarios');
  },

  async schedule(body: ChargingScheduleRequest): Promise<ChargingScheduleResponse> {
    return apiRequest<ChargingScheduleResponse>('/api/charging/schedule', {
      method: 'POST',
      body,
    });
  },

  async resetDemo(): Promise<void> {
    if (shouldMockFeature('auth')) {
      await mockDelay(250);
      mockStore.resetDemo();
      return;
    }
    await apiRequest<void>('/api/admin/reset', { method: 'POST' });
  },
};
