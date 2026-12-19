import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import type {
  OptimizeResponse,
  Profile,
  RouteRecommendResponse,
  User,
  Vehicle,
} from '@/types/api';
import {
  checkHealthOnStartup,
  getAuthToken,
  getRuntimeMode,
  registerUnauthorizedHandler,
  subscribeRuntimeMode,
  type RuntimeModeState,
} from '@/services/apiClient';
import { authService } from '@/services/authService';
import { profileService } from '@/services/profileService';
import { vehicleService } from '@/services/vehicleService';
import { advisorService } from '@/services/advisorService';

type AppContextValue = {
  runtime: RuntimeModeState;
  user: User | null;
  profile: Profile | null;
  authLoading: boolean;
  vehicles: Vehicle[];
  vehiclesLoading: boolean;
  vehiclesError: string | null;
  lastRouteResult: RouteRecommendResponse | null;
  lastOptimizeResult: OptimizeResponse | null;
  setLastRouteResult: (res: RouteRecommendResponse | null) => void;
  setLastOptimizeResult: (res: OptimizeResponse | null) => void;
  refreshVehicles: () => Promise<void>;
  refreshProfile: () => Promise<void>;
  login: (email: string, password: string) => Promise<User>;
  register: (fullName: string, email: string, password: string) => Promise<User>;
  logout: () => Promise<void>;
  setUserLocal: (user: User) => void;
  setProfileLocal: (profile: Profile) => void;
  resetDemoData: () => Promise<void>;
  toast: { message: string; tone: 'info' | 'success' | 'error' } | null;
  showToast: (message: string, tone?: 'info' | 'success' | 'error') => void;
  dismissToast: () => void;
};

const AppContext = createContext<AppContextValue | null>(null);

export function AppProviders({ children }: { children: ReactNode }) {
  const [runtime, setRuntime] = useState<RuntimeModeState>(() => getRuntimeMode());
  const [user, setUser] = useState<User | null>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [vehicles, setVehicles] = useState<Vehicle[]>([]);
  const [vehiclesLoading, setVehiclesLoading] = useState(false);
  const [vehiclesError, setVehiclesError] = useState<string | null>(null);
  const [lastRouteResult, setLastRouteResult] =
    useState<RouteRecommendResponse | null>(null);
  const [lastOptimizeResult, setLastOptimizeResult] =
    useState<OptimizeResponse | null>(null);
  const [toast, setToast] = useState<{
    message: string;
    tone: 'info' | 'success' | 'error';
  } | null>(null);

  const showToast = useCallback(
    (message: string, tone: 'info' | 'success' | 'error' = 'info') => {
      setToast({ message, tone });
    },
    [],
  );

  const dismissToast = useCallback(() => setToast(null), []);

  useEffect(() => {
    if (!toast) return;
    const t = window.setTimeout(() => setToast(null), 4200);
    return () => window.clearTimeout(t);
  }, [toast]);

  useEffect(() => {
    const unsub = subscribeRuntimeMode(setRuntime);
    return unsub;
  }, []);

  const refreshVehicles = useCallback(async () => {
    setVehiclesLoading(true);
    setVehiclesError(null);
    try {
      const res = await vehicleService.list();
      setVehicles(res.items);
    } catch (err) {
      setVehiclesError(
        err instanceof Error ? err.message : 'Unable to load vehicles.',
      );
    } finally {
      setVehiclesLoading(false);
    }
  }, []);

  const refreshProfile = useCallback(async () => {
    try {
      const p = await profileService.get();
      setProfile(p);
    } catch {
      // ignore if profile not yet configured
    }
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setUser(null);
      setProfile(null);
      setVehicles([]);
      showToast('Session expired. Please sign in again.', 'error');
    });
  }, [showToast]);

  useEffect(() => {
    let active = true;
    async function boot() {
      await checkHealthOnStartup();
      const token = getAuthToken();
      if (token) {
        try {
          const meRes = await authService.me();
          if (!active) return;
          setUser(meRes.user);
          await Promise.all([refreshProfile(), refreshVehicles()]);
        } catch {
          if (!active) return;
          setUser(null);
        }
      }
      if (active) setAuthLoading(false);
    }
    void boot();
    return () => {
      active = false;
    };
  }, [refreshProfile, refreshVehicles]);

  const login = useCallback(
    async (email: string, password: string) => {
      const res = await authService.login(email, password);
      setUser(res.user);
      await Promise.all([refreshProfile(), refreshVehicles()]);
      return res.user;
    },
    [refreshProfile, refreshVehicles],
  );

  const register = useCallback(
    async (fullName: string, email: string, password: string) => {
      const res = await authService.register(fullName, email, password);
      setUser(res.user);
      setProfile(null);
      setVehicles([]);
      setLastRouteResult(null);
      setLastOptimizeResult(null);
      return res.user;
    },
    [],
  );

  const logout = useCallback(async () => {
    await authService.logout();
    setUser(null);
    setProfile(null);
    setVehicles([]);
    setLastRouteResult(null);
    setLastOptimizeResult(null);
  }, []);

  const resetDemoData = useCallback(async () => {
    await advisorService.resetDemo();
    setLastRouteResult(null);
    setLastOptimizeResult(null);
    await Promise.all([refreshProfile(), refreshVehicles()]);
    showToast('Demo data restored to default fixtures.', 'success');
  }, [refreshProfile, refreshVehicles, showToast]);

  const value = useMemo<AppContextValue>(
    () => ({
      runtime,
      user,
      profile,
      authLoading,
      vehicles,
      vehiclesLoading,
      vehiclesError,
      lastRouteResult,
      lastOptimizeResult,
      setLastRouteResult,
      setLastOptimizeResult,
      refreshVehicles,
      refreshProfile,
      login,
      register,
      logout,
      setUserLocal: setUser,
      setProfileLocal: setProfile,
      resetDemoData,
      toast,
      showToast,
      dismissToast,
    }),
    [
      runtime,
      user,
      profile,
      authLoading,
      vehicles,
      vehiclesLoading,
      vehiclesError,
      lastRouteResult,
      lastOptimizeResult,
      refreshVehicles,
      refreshProfile,
      login,
      register,
      logout,
      resetDemoData,
      toast,
      showToast,
      dismissToast,
    ],
  );

  return (
    <AppContext.Provider value={value}>
      {children}
      {toast && (
        <div
          role="status"
          aria-live="polite"
          className={`fixed bottom-5 right-5 z-[1200] flex max-w-sm items-center gap-3 rounded-lg border px-4 py-3 text-sm shadow-xl transition-opacity ${
            toast.tone === 'error'
              ? 'border-red-500/40 bg-[#1f1318] text-red-100'
              : toast.tone === 'success'
                ? 'border-emerald-500/40 bg-[#0d1f1d] text-emerald-100'
                : 'border-cyan-500/40 bg-[#0f1c2e] text-cyan-100'
          }`}
        >
          <span className="flex-1">{toast.message}</span>
          <button
            type="button"
            onClick={dismissToast}
            className="text-xs opacity-75 hover:opacity-100"
          >
            Dismiss
          </button>
        </div>
      )}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error('useApp must be used inside AppProviders');
  return ctx;
}
