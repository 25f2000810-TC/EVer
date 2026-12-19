import type { ReactNode } from 'react';
import { useApp } from '@/app/providers';
import { TopNav } from './TopNav';

export function AppShell({ children }: { children: ReactNode }) {
  const { runtime } = useApp();

  return (
    <div className="app-shell flex min-h-screen flex-col bg-[#080e1a] text-slate-100">
      <TopNav variant="app" />
      {runtime.reason === 'health_failed' && (
        <div className="border-b border-amber-500/30 bg-amber-950/35 px-4 py-2 text-center text-xs text-amber-200">
          Backend health check failed — running in <strong>Demo data</strong> mock mode. All values shown are illustrative fixtures.
        </div>
      )}
      <main className="app-main mx-auto w-full max-w-[1600px] flex-1 px-4 sm:px-7 lg:px-10">
        {children}
      </main>
    </div>
  );
}
