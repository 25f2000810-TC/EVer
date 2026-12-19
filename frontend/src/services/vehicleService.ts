import type {
  ListResponse,
  Vehicle,
  VehicleCreateRequest,
  VehicleUpdateRequest,
} from '@/types/api';
import { mockStore } from '@/data/mockStore';
import { ApiError, apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const vehicleService = {
  async list(): Promise<ListResponse<Vehicle>> {
    if (shouldMockFeature('auth')) {
      await mockDelay(180);
      const items = mockStore.getVehicles();
      return { items, count: items.length };
    }
    return apiRequest<ListResponse<Vehicle>>('/api/vehicles');
  },

  async get(id: number): Promise<Vehicle> {
    if (shouldMockFeature('auth')) {
      await mockDelay(120);
      const v = mockStore.getVehicles().find((x) => x.id === id);
      if (!v) throw new ApiError(404, 'NOT_FOUND', 'Vehicle not found.');
      return v;
    }
    return apiRequest<Vehicle>(`/api/vehicles/${id}`);
  },

  async create(body: VehicleCreateRequest): Promise<Vehicle> {
    if (shouldMockFeature('auth')) {
      await mockDelay(260);
      return mockStore.addVehicle(body);
    }
    return apiRequest<Vehicle>('/api/vehicles', {
      method: 'POST',
      body,
    });
  },

  async update(id: number, patch: VehicleUpdateRequest): Promise<Vehicle> {
    if (shouldMockFeature('auth')) {
      await mockDelay(220);
      const updated = mockStore.updateVehicle(id, patch);
      if (!updated) throw new ApiError(404, 'NOT_FOUND', 'Vehicle not found.');
      return updated;
    }
    return apiRequest<Vehicle>(`/api/vehicles/${id}`, {
      method: 'PATCH',
      body: patch,
    });
  },

  async remove(id: number): Promise<void> {
    if (shouldMockFeature('auth')) {
      await mockDelay(220);
      const res = mockStore.deleteVehicle(id);
      if (res.conflict) {
        throw new ApiError(
          409,
          'CONFLICT',
          'Cannot delete this vehicle because it is currently assigned to an active route job.',
        );
      }
      if (!res.ok) {
        throw new ApiError(404, 'NOT_FOUND', 'Vehicle not found.');
      }
      return;
    }
    await apiRequest<void>(`/api/vehicles/${id}`, { method: 'DELETE' });
  },
};
