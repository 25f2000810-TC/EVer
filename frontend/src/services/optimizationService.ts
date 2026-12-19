import type {
  OptimizeRequest,
  OptimizeResponse,
  RouteRecommendRequest,
  RouteRecommendResponse,
  WhatIfRequest,
  WhatIfResponse,
} from '@/types/api';
import { mockStore } from '@/data/mockStore';
import type { RoadRouteResult } from './osrmMockRouter';
import { apiRequest, mockDelay, shouldMockFeature } from './apiClient';

export const optimizationService = {
  async recommendRoute(
    body: RouteRecommendRequest,
  ): Promise<RouteRecommendResponse> {
    if (shouldMockFeature('route_recommend')) {
      return mockStore.recommendRoute(body);
    }
    return apiRequest<RouteRecommendResponse>('/api/route/recommend', {
      method: 'POST',
      body,
    });
  },

  getMockAlternatives(optimizationId: number): RoadRouteResult[] {
    return mockStore.getRouteAlternatives(optimizationId);
  },

  async optimizeFleet(body: OptimizeRequest): Promise<OptimizeResponse> {
    if (shouldMockFeature('fleet_optimize')) {
      return mockStore.optimizeFleet(body);
    }
    return apiRequest<OptimizeResponse>('/api/optimize', {
      method: 'POST',
      body,
    });
  },

  async getOptimization(id: number): Promise<OptimizeResponse> {
    if (shouldMockFeature('fleet_optimize')) {
      await mockDelay(180);
      const found = mockStore.getOptimization(id);
      if (found && 'results' in found) return found;
      throw new Error('Optimization not found');
    }
    return apiRequest<OptimizeResponse>(`/api/optimize/${id}`);
  },

  async runWhatIf(body: WhatIfRequest): Promise<WhatIfResponse> {
    if (shouldMockFeature('whatif')) {
      return mockStore.runWhatIf(body);
    }
    return apiRequest<WhatIfResponse>('/api/whatif', {
      method: 'POST',
      body,
    });
  },
};
