import type {
  Delivery,
  DeliveryCreateRequest,
  ListResponse,
} from '@/types/api';
import { mockStore } from '@/data/mockStore';
import { ApiError, apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const deliveryService = {
  async list(): Promise<ListResponse<Delivery>> {
    if (shouldMockFeature('fleet_optimize')) {
      await mockDelay(160);
      const items = mockStore.getDeliveries();
      return { items, count: items.length };
    }
    return apiRequest<ListResponse<Delivery>>('/api/deliveries');
  },

  async create(body: DeliveryCreateRequest): Promise<Delivery> {
    if (shouldMockFeature('fleet_optimize')) {
      await mockDelay(200);
      return mockStore.addDelivery(body);
    }
    return apiRequest<Delivery>('/api/deliveries', {
      method: 'POST',
      body,
    });
  },

  async remove(id: number): Promise<void> {
    if (shouldMockFeature('fleet_optimize')) {
      await mockDelay(180);
      const ok = mockStore.deleteDelivery(id);
      if (!ok) throw new ApiError(404, 'NOT_FOUND', 'Delivery not found.');
      return;
    }
    await apiRequest<void>(`/api/deliveries/${id}`, { method: 'DELETE' });
  },
};
