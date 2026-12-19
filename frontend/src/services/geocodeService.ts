import type { GeocodeItem } from '@/types/api';
import { mockStore } from '@/data/mockStore';
import { apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const geocodeService = {
  async search(query: string): Promise<{ items: GeocodeItem[] }> {
    if (shouldMockFeature('geocode')) {
      await mockDelay(160);
      return { items: mockStore.geocode(query) };
    }
    return apiRequest<{ items: GeocodeItem[] }>(
      `/api/geocode?q=${encodeURIComponent(query)}`,
      { auth: false },
    );
  },
};
