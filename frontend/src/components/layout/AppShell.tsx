import type { ReactNode } from 'react';
import { NavLink } from 'react-router-dom';
import {
  Activity,
  BatteryCharging,
  Compass,
  Cpu,
  Gauge,
  MapPinned,
  RadioTower,
  Zap,
} from 'lucide-react';
import { useApp } from '@/app/providers';
import { TopNav } from './TopNav';

const primaryItems = [
  { to: '/overview', label: 'Command center', icon: Gauge, end: true },
  { to: '/route-planner', label: 'Route intelligence', icon: Compass },
  { to: '/fleet-optimizer', label: 'Fleet optimizer', icon: Activity },
  { to: '/charging', label: 'Energy hub', icon: Zap },
  { to: '/battery-advisor', label: 'Battery intelligence', icon: BatteryCharging },
  { to: '/ecosystem', label: 'Infrastructure radar', icon: RadioTower },
];

export function AppShell({ children }: { children: ReactNode }) {
  const { runtime } = useApp();

  return (
    <div className="app-shell min-h-screen bg-[#080e1a] text-slate-100">
      <TopNav variant="app" />
      {runtime.checked && !runtime.online && (
        <div className="border-b border-amber-500/30 bg-amber-950/35 px-4 py-2 text-center text-xs text-amber-200">
          Backend is offline. Start the API server to load live data.
        </div>
      )}
      <div className="app-frame mx-auto flex w-full max-w-[1760px]">
        <aside className="app-sidebar hidden w-[232px] shrink-0 border-r border-slate-800/80 px-3 py-5 lg:block" aria-label="Workspace navigation">
          <div className="mb-5 px-3">
            <p className="font-mono text-[10px] uppercase tracking-[0.22em] text-emerald-300/70">Workspace</p>
            <p className="mt-1 text-xs text-slate-500">Electric mobility operations</p>
          </div>
          <nav className="space-y-1">
            {primaryItems.map(({ to, label, icon: Icon, end }) => (
              <NavLink
                key={to}
                to={to}
                end={end}
                className={({ isActive }) =>
                  `app-nav-item group flex items-center gap-3 rounded-xl px-3 py-3 text-[13px] font-medium transition-all ${
                    isActive
                      ? 'is-active bg-emerald-400/10 text-emerald-200'
                      : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-100'
                  }`
                }
              >
                <Icon className="h-[17px] w-[17px] shrink-0 opacity-80" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>
          <div className="app-sidebar-note mt-8 rounded-xl border border-emerald-400/15 bg-emerald-400/[0.045] p-3">
            <div className="flex items-center gap-2 text-[11px] font-semibold text-emerald-200">
              <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
              Intelligence layer
            </div>
            <p className="mt-2 text-[11px] leading-relaxed text-slate-500">
              Predictive models are being introduced in validated, shadow-mode stages.
            </p>
            <span className="mt-3 inline-flex items-center gap-1.5 font-mono text-[9px] uppercase tracking-wider text-slate-500">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-400" />
              Model rollout: planned
            </span>
          </div>
          <div className="mt-5 flex items-center gap-2 px-3 text-[10px] text-slate-600">
            <MapPinned className="h-3 w-3" aria-hidden="true" />
            <span>EVer Mobility Intelligence</span>
          </div>
        </aside>
        <main className="app-main min-w-0 flex-1 px-4 sm:px-7 xl:px-9">
          {children}
        </main>
      </div>
    </div>
  );
}
