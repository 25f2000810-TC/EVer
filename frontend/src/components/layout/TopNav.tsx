import { useState } from 'react';
import { Link, NavLink, useNavigate } from 'react-router-dom';
import {
  ChevronDown,
  LogOut,
  Menu,
  RotateCcw,
  User as UserIcon,
  X,
} from 'lucide-react';
import { useApp } from '@/app/providers';
import { DemoDataBadge } from '@/components/common/Badges';

export function TopNav({ variant = 'app' }: { variant?: 'app' | 'public' }) {
  const { user, profile, runtime, logout, resetDemoData, showToast } = useApp();
  const navigate = useNavigate();
  const [menuOpen, setMenuOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [resetting, setResetting] = useState(false);

  const handleSignOut = async () => {
    setMenuOpen(false);
    await logout();
    navigate('/login');
  };

  const handleReset = async () => {
    setResetting(true);
    setMenuOpen(false);
    try {
      await resetDemoData();
    } catch {
      showToast('Failed to reset demo data.', 'error');
    } finally {
      setResetting(false);
    }
  };

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#080e1a]/95 backdrop-blur-md">
      <div className="mx-auto flex h-[4.5rem] max-w-[1600px] items-center justify-between gap-4 px-4 sm:px-7 lg:px-10">
        <div className="flex min-w-0 items-center gap-3">
          <Link
            to={variant === 'app' ? '/overview' : '/'}
            className="flex shrink-0 items-center gap-2 whitespace-nowrap text-base font-bold tracking-tight text-white"
          >
            <span className="flex h-7 w-7 items-center justify-center rounded-md bg-cyan-500/15 text-cyan-300">
              <svg
                viewBox="0 0 24 24"
                className="h-4 w-4"
                fill="none"
                stroke="currentColor"
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                aria-hidden="true"
              >
                <path d="M13 2 3 14h8l-1 8 10-12h-8l1-8Z" />
              </svg>
            </span>
            <span>EVer</span>
          </Link>
          <span className="hidden text-slate-700 sm:inline" aria-hidden="true">
            |
          </span>
          <span className="hidden whitespace-nowrap font-mono text-[11px] text-slate-400 sm:inline">
            PS ID: R2
          </span>
        </div>

        {variant === 'public' ? (
          <>
            <nav className="hidden items-center gap-6 text-sm font-medium text-slate-300 md:flex">
              <a
                href="#problem"
                className="whitespace-nowrap transition-colors hover:text-white"
              >
                Overview
              </a>
              <a
                href="#features"
                className="whitespace-nowrap transition-colors hover:text-white"
              >
                Features
              </a>
              <a
                href="#how-it-works"
                className="whitespace-nowrap transition-colors hover:text-white"
              >
                How it works
              </a>
              <a
                href="#impact"
                className="whitespace-nowrap transition-colors hover:text-white"
              >
                Industry
              </a>
            </nav>
            <div className="flex shrink-0 items-center gap-2.5">
              <Link
                to="/login"
                className="whitespace-nowrap rounded-lg px-3.5 py-2 text-xs font-medium text-slate-200 transition-colors hover:bg-slate-800 hover:text-white"
              >
                Sign in
              </Link>
              <Link
                to={user ? '/overview' : '/signup'}
                className="whitespace-nowrap rounded-lg bg-cyan-500 px-4 py-2 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400"
              >
                {user ? 'Open dashboard' : 'Get started'}
              </Link>
            </div>
          </>
        ) : (
          <>
            <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary">
              <NavLink
                to="/overview"
                className={({ isActive }) => `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${isActive ? 'bg-cyan-500/12 text-cyan-300' : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'}`}
              >Overview</NavLink>
              <NavLink
                to="/route-planner"
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-cyan-500/12 text-cyan-300'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
                  }`
                }
              >
                Route Planner
              </NavLink>
              <NavLink
                to="/fleet-optimizer"
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-cyan-500/12 text-cyan-300'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
                  }`
                }
              >
                Fleet Optimizer
              </NavLink>
              <NavLink
                to="/charging"
                className={({ isActive }) => `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${isActive ? 'bg-cyan-500/12 text-cyan-300' : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'}`}
              >Charging Planner</NavLink>
              {runtime.health.capabilities.regional_data !== false && <NavLink to="/ecosystem" className={({ isActive }) => `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${isActive ? 'bg-emerald-300/12 text-emerald-200' : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'}`}>Ecosystem</NavLink>}
              <NavLink
                to="/battery-advisor"
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-cyan-500/12 text-cyan-300'
                      : 'text-slate-300 hover:bg-slate-800/70 hover:text-white'
                  }`
                }
              >
                Battery Advisor
              </NavLink>
            </nav>

            <div className="flex shrink-0 items-center gap-3">
              <DemoDataBadge source={runtime.useMocks ? 'demo' : 'live'} compact />

              <div className="relative hidden lg:block">
                <button
                  type="button"
                  onClick={() => setMenuOpen((v) => !v)}
                  className="flex items-center gap-2 whitespace-nowrap rounded-lg border border-slate-700/80 bg-[#0f172a] px-3 py-1.5 text-xs font-medium text-slate-200 transition-colors hover:border-slate-600"
                >
                  <UserIcon className="h-3.5 w-3.5 text-cyan-400" aria-hidden="true" />
                  <span className="max-w-[130px] truncate">
                    {user?.full_name ?? 'Account'}
                  </span>
                  <ChevronDown className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                </button>
                {menuOpen && (
                  <>
                    <button
                      type="button"
                      aria-label="Close menu"
                      className="fixed inset-0 z-30 cursor-default"
                      onClick={() => setMenuOpen(false)}
                    />
                    <div className="absolute right-0 z-40 mt-2 w-60 rounded-xl border border-slate-700/90 bg-[#0f172a] p-1.5 shadow-2xl">
                      <div className="border-b border-slate-800 px-3 py-2">
                        <p className="truncate text-xs font-semibold text-white">
                          {user?.full_name}
                        </p>
                        <p className="truncate text-[11px] text-slate-400">
                          {profile?.organization_name ?? user?.email}
                        </p>
                        <p className="mt-1 font-mono text-[10px] text-slate-500">
                          PS ID: R2 · Demo-grade auth
                        </p>
                      </div>
                      <button
                        type="button"
                        disabled={resetting}
                        onClick={handleReset}
                        className="mt-1 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs text-slate-200 transition-colors hover:bg-slate-800 disabled:opacity-50"
                      >
                        <RotateCcw className="h-3.5 w-3.5 text-amber-300" aria-hidden="true" />
                        Reset demo
                      </button>
                      <button
                        type="button"
                        onClick={handleSignOut}
                        className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-xs text-red-300 transition-colors hover:bg-red-950/40"
                      >
                        <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                        Sign out
                      </button>
                    </div>
                  </>
                )}
              </div>

              <button
                type="button"
                aria-label="Toggle navigation menu"
                onClick={() => setMobileOpen((v) => !v)}
                className="inline-flex h-10 w-10 items-center justify-center rounded-lg border border-slate-700 text-slate-200 lg:hidden"
              >
                {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
              </button>
            </div>
          </>
        )}
      </div>

      {variant === 'app' && mobileOpen && (
        <div className="border-t border-slate-800 bg-[#0b1220] px-4 py-3 lg:hidden">
          <p className="mb-2 font-mono text-[11px] text-slate-400">
            PS ID: R2 · {user?.email}
          </p>
          <div className="flex flex-col gap-1">
            <NavLink
              to="/overview"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
            >
              Overview
            </NavLink>
            <NavLink to="/route-planner" onClick={() => setMobileOpen(false)} className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800">Route Planner</NavLink>
            <NavLink
              to="/fleet-optimizer"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
            >
              Fleet Optimizer
            </NavLink>
            <NavLink to="/charging" onClick={() => setMobileOpen(false)} className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800">Charging Planner</NavLink>
            {runtime.health.capabilities.regional_data !== false && <NavLink to="/ecosystem" onClick={() => setMobileOpen(false)} className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800">Ecosystem</NavLink>}
            <NavLink
              to="/battery-advisor"
              onClick={() => setMobileOpen(false)}
              className="rounded-lg px-3 py-2.5 text-sm font-medium text-slate-200 hover:bg-slate-800"
            >
              Battery Advisor
            </NavLink>
            <div className="my-1 border-t border-slate-800" />
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                void handleReset();
              }}
              className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-amber-300 hover:bg-slate-800"
            >
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              Reset demo
            </button>
            <button
              type="button"
              onClick={() => {
                setMobileOpen(false);
                void handleSignOut();
              }}
              className="flex items-center gap-2 rounded-lg px-3 py-2.5 text-left text-sm text-red-300 hover:bg-slate-800"
            >
              <LogOut className="h-4 w-4" aria-hidden="true" />
              Sign out
            </button>
          </div>
        </div>
      )}
    </header>
  );
}
