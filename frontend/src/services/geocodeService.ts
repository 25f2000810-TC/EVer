import type { GeocodeItem } from '@/types/api';
import { apiRequest } from './apiClient';

export const geocodeService = {
  async search(query: string): Promise<{ items: GeocodeItem[] }> {
    return apiRequest<{ items: GeocodeItem[] }>(
      `/api/geocode?q=${encodeURIComponent(query)}`,
      { auth: false },
    );
  },
};
