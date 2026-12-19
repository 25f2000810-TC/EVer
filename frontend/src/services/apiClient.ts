// Central HTTP client for all backend calls.
// - Reads VITE_API_BASE_URL and VITE_USE_MOCKS from src/utils/env.ts
// - Attaches Authorization: Bearer <token>
// - Parses ErrorEnvelope {"error":{"code","message","fields","request_id"}}
// - Checks GET /api/health on startup when mocks are off

import type { ErrorEnvelope, HealthResponse } from '@/types/api';
import type { ErrorCode } from '@/types/enums';
import { API_BASE_URL, ENV_USE_MOCKS } from '@/utils/env';
import { FIXTURE_HEALTH } from '@/data/fixtures';

const TOKEN_SESSION_KEY = 'ever_access_token';
let inMemoryToken: string | null = null;

export function getAuthToken(): string | null {
  if (inMemoryToken) return inMemoryToken;
  try {
    const stored = sessionStorage.getItem(TOKEN_SESSION_KEY);
    if (stored) {
      inMemoryToken = stored;
      return stored;
    }
  } catch {
    // sessionStorage unavailable
  }
  return null;
}

export function setAuthToken(token: string | null): void {
  inMemoryToken = token;
  try {
    if (token) {
      sessionStorage.setItem(TOKEN_SESSION_KEY, token);
    } else {
      sessionStorage.removeItem(TOKEN_SESSION_KEY);
    }
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number;
  code: ErrorCode | 'NETWORK_ERROR';
  fields?: Record<string, string>;
  requestId?: string;

  constructor(
    status: number,
    code: ErrorCode | 'NETWORK_ERROR',
    message: string,
    fields?: Record<string, string>,
    requestId?: string,
  ) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.fields = fields;
    this.requestId = requestId;
  }
}

type UnauthHandler = () => void;
let onUnauthorized: UnauthHandler | null = null;
export function registerUnauthorizedHandler(handler: UnauthHandler): void {
  onUnauthorized = handler;
}

export type CapabilityKey = keyof HealthResponse['capabilities'];

export type RuntimeModeState = {
  useMocks: boolean;
  reason: 'env' | 'health_failed' | 'live';
  health: HealthResponse;
  checked: boolean;
};

let runtimeState: RuntimeModeState = {
  useMocks: ENV_USE_MOCKS,
  reason: ENV_USE_MOCKS ? 'env' : 'live',
  health: FIXTURE_HEALTH,
  checked: ENV_USE_MOCKS,
};

const listeners = new Set<(state: RuntimeModeState) => void>();
export function subscribeRuntimeMode(
  cb: (state: RuntimeModeState) => void,
): () => void {
  listeners.add(cb);
  cb(runtimeState);
  return () => {
    listeners.delete(cb);
  };
}

function updateRuntimeState(next: RuntimeModeState): void {
  runtimeState = next;
  listeners.forEach((cb) => cb(runtimeState));
}

export function getRuntimeMode(): RuntimeModeState {
  return runtimeState;
}

export function shouldMockFeature(feature?: CapabilityKey): boolean {
  if (runtimeState.useMocks) return true;
  if (!feature) return false;
  return !runtimeState.health.capabilities[feature];
}

export async function checkHealthOnStartup(): Promise<RuntimeModeState> {
  if (ENV_USE_MOCKS) {
    updateRuntimeState({
      useMocks: true,
      reason: 'env',
      health: FIXTURE_HEALTH,
      checked: true,
    });
    return runtimeState;
  }

  try {
    const controller = new AbortController();
    const timeout = window.setTimeout(() => controller.abort(), 3500);
    const res = await fetch(`${API_BASE_URL}/api/health`, {
      method: 'GET',
      headers: { Accept: 'application/json' },
      signal: controller.signal,
    });
    window.clearTimeout(timeout);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = (await res.json()) as HealthResponse;
    updateRuntimeState({
      useMocks: false,
      reason: 'live',
      health: data,
      checked: true,
    });
  } catch {
    updateRuntimeState({
      useMocks: true,
      reason: 'health_failed',
      health: FIXTURE_HEALTH,
      checked: true,
    });
  }
  return runtimeState;
}

export async function apiRequest<T>(
  path: string,
  options: {
    method?: string;
    body?: unknown;
    auth?: boolean;
  } = {},
): Promise<T> {
  const { method = 'GET', body, auth = true } = options;
  const headers: Record<string, string> = {
    Accept: 'application/json',
  };
  if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (auth) {
    const token = getAuthToken();
    if (token) {
      headers['Authorization'] = `Bearer ${token}`;
    }
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method,
      headers,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new ApiError(
      0,
      'NETWORK_ERROR',
      `Unable to reach the backend at ${API_BASE_URL}.`,
    );
  }

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get('content-type') ?? '';
  const payload = contentType.includes('application/json')
    ? await response.json().catch(() => null)
    : null;

  if (!response.ok) {
    const env = payload as ErrorEnvelope | null;
    const code: ErrorCode = env?.error?.code ?? mapStatusToCode(response.status);
    const message =
      env?.error?.message ?? defaultMessageForStatus(response.status);
    if (response.status === 401 && onUnauthorized) {
      setAuthToken(null);
      onUnauthorized();
    }
    throw new ApiError(
      response.status,
      code,
      message,
      env?.error?.fields,
      env?.error?.request_id,
    );
  }

  return payload as T;
}

function mapStatusToCode(status: number): ErrorCode {
  if (status === 401) return 'UNAUTHENTICATED';
  if (status === 403) return 'FORBIDDEN';
  if (status === 404) return 'NOT_FOUND';
  if (status === 409) return 'CONFLICT';
  if (status === 422) return 'VALIDATION_ERROR';
  if (status === 429) return 'RATE_LIMITED';
  if (status === 503) return 'UPSTREAM_UNAVAILABLE';
  return 'INTERNAL';
}

function defaultMessageForStatus(status: number): string {
  switch (status) {
    case 401:
      return 'Your session expired. Please sign in again.';
    case 403:
      return 'You are not allowed to perform this action.';
    case 404:
      return 'The requested item was not found.';
    case 409:
      return 'This action conflicts with the current state.';
    case 422:
      return 'Check the highlighted fields and try again.';
    case 429:
      return 'Too many requests. Please wait a moment and try again.';
    case 503:
      return 'A required service is temporarily unavailable.';
    default:
      return 'Something went wrong while contacting the server.';
  }
}

export const mockDelay = (ms = 260) =>
  new Promise<void>((resolve) => window.setTimeout(resolve, ms));
