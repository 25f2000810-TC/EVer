// Single source of truth for reading Vite environment variables.
// No component should hardcode localhost; import from here instead.

export const API_BASE_URL: string = (
  import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'
).replace(/\/+$/, '');

export const ENV_USE_MOCKS: boolean =
  String(import.meta.env.VITE_USE_MOCKS ?? 'true').toLowerCase() !== 'false';
