import type {
  OptimizeRequest,
  OptimizeResponse,
  RouteRecommendRequest,
  RouteRecommendResponse,
} from '@/types/api';
import { apiRequest } from './apiClient';

export const optimizationService = {
  async recommendRoute(
    body: RouteRecommendRequest,
  ): Promise<RouteRecommendResponse> {
    return apiRequest<RouteRecommendResponse>('/api/route/recommend', {
      method: 'POST',
      body,
    });
  },

  async optimizeFleet(body: OptimizeRequest): Promise<OptimizeResponse> {
    return apiRequest<OptimizeResponse>('/api/optimize', {
      method: 'POST',
      body,
    });
  },

  async getOptimization(id: number): Promise<OptimizeResponse> {
    return apiRequest<OptimizeResponse>(`/api/optimize/${id}`);
  },
};
