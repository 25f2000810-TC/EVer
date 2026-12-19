import type { Profile, ProfileUpdateRequest } from '@/types/api';
import { apiRequest } from './apiClient';

export const profileService = {
  async get(): Promise<Profile> {
    return apiRequest<Profile>('/api/profile');
  },

  async update(patch: ProfileUpdateRequest): Promise<Profile> {
    return apiRequest<Profile>('/api/profile', {
      method: 'PUT',
      body: patch,
    });
  },
};
