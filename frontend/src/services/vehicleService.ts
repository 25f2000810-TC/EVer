import type {
  ListResponse,
  Vehicle,
  VehicleCreateRequest,
  VehicleUpdateRequest,
} from '@/types/api';
import { apiRequest } from './apiClient';

export const vehicleService = {
  async list(): Promise<ListResponse<Vehicle>> {
    return apiRequest<ListResponse<Vehicle>>('/api/vehicles');
  },

  async get(id: number): Promise<Vehicle> {
    return apiRequest<Vehicle>(`/api/vehicles/${id}`);
  },

  async create(body: VehicleCreateRequest): Promise<Vehicle> {
    return apiRequest<Vehicle>('/api/vehicles', {
      method: 'POST',
      body,
    });
  },

  async update(id: number, patch: VehicleUpdateRequest): Promise<Vehicle> {
    return apiRequest<Vehicle>(`/api/vehicles/${id}`, {
      method: 'PATCH',
      body: patch,
    });
  },

  async remove(id: number): Promise<void> {
    await apiRequest<void>(`/api/vehicles/${id}`, { method: 'DELETE' });
  },
};
