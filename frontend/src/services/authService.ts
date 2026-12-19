import type { AuthResponse, User } from '@/types/api';
import { mockStore } from '@/data/mockStore';
import {
  ApiError,
  apiRequest,
  mockDelay,
  setAuthToken,
  shouldMockFeature,
} from './apiClient';

export const authService = {
  async register(
    full_name: string,
    email: string,
    password: string,
  ): Promise<AuthResponse> {
    if (shouldMockFeature('auth')) {
      await mockDelay(320);
      const { user, token } = mockStore.register(full_name, email);
      setAuthToken(token);
      return { user, access_token: token, token_type: 'bearer' };
    }
    const res = await apiRequest<AuthResponse>('/api/auth/register', {
      method: 'POST',
      body: { full_name, email, password },
      auth: false,
    });
    setAuthToken(res.access_token);
    return res;
  },

  async login(email: string, password: string): Promise<AuthResponse> {
    if (shouldMockFeature('auth')) {
      await mockDelay(280);
      const result = mockStore.login(email, password);
      if (!result) {
        throw new ApiError(
          401,
          'UNAUTHENTICATED',
          'Invalid email or password. Use demo@ever.app / demo1234 in demo mode.',
        );
      }
      setAuthToken(result.token);
      return {
        user: result.user,
        access_token: result.token,
        token_type: 'bearer',
      };
    }
    const res = await apiRequest<AuthResponse>('/api/auth/login', {
      method: 'POST',
      body: { email, password },
      auth: false,
    });
    setAuthToken(res.access_token);
    return res;
  },

  async me(): Promise<{ user: User }> {
    if (shouldMockFeature('auth')) {
      await mockDelay(120);
      return { user: mockStore.getUser() };
    }
    return apiRequest<{ user: User }>('/api/auth/me');
  },

  async logout(): Promise<void> {
    if (!shouldMockFeature('auth')) {
      try {
        await apiRequest<void>('/api/auth/logout', { method: 'POST' });
      } catch {
        // Proceed with client logout even if server logout fails
      }
    }
    setAuthToken(null);
  },
};
