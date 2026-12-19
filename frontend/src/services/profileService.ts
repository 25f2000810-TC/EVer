import type { Profile, ProfileUpdateRequest } from '@/types/api';
import { mockStore } from '@/data/mockStore';
import { apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const profileService = {
  async get(): Promise<Profile> {
    if (shouldMockFeature('auth')) {
      await mockDelay(160);
      return mockStore.getProfile();
    }
    return apiRequest<Profile>('/api/profile');
  },

  async update(patch: ProfileUpdateRequest): Promise<Profile> {
    if (shouldMockFeature('auth')) {
      await mockDelay(240);
      return mockStore.updateProfile(patch);
    }
    return apiRequest<Profile>('/api/profile', {
      method: 'PUT',
      body: patch,
    });
  },
};
