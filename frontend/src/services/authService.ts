import type { AuthResponse, User } from '@/types/api';
import { apiRequest, setAuthToken } from './apiClient';

export const authService = {
  async register(
    full_name: string,
    email: string,
    password: string,
  ): Promise<AuthResponse> {
    const res = await apiRequest<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: { full_name, email, password },
      auth: false,
    });
    setAuthToken(res.access_token);
    return res;
  },

  async login(email: string, password: string): Promise<AuthResponse> {
    const res = await apiRequest<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: { email, password },
      auth: false,
    });
    setAuthToken(res.access_token);
    return res;
  },

  async me(): Promise<{ user: User }> {
    return apiRequest<{ user: User }>('/api/auth/me');
  },

  async logout(): Promise<void> {
    try {
      await apiRequest<void>('/api/auth/logout', { method: 'POST' });
    } catch {
      // Proceed with client logout even if server logout fails
    }
    setAuthToken(null);
  },
};
