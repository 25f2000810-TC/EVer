import type {
  Delivery,
  DeliveryCreateRequest,
  ListResponse,
} from '@/types/api';
import { apiRequest } from './apiClient';

export const deliveryService = {
  async list(): Promise<ListResponse<Delivery>> {
    return apiRequest<ListResponse<Delivery>>('/api/deliveries');
  },

  async create(body: DeliveryCreateRequest): Promise<Delivery> {
    return apiRequest<Delivery>('/api/deliveries', {
      method: 'POST',
      body,
    });
  },

  async remove(id: number): Promise<void> {
    await apiRequest<void>(`/api/deliveries/${id}`, { method: 'DELETE' });
  },
};
