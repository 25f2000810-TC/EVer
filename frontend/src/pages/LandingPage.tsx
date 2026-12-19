import { useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, BatteryCharging, MapPin, ShieldAlert, TrendingUp } from 'lucide-react';
import { useApp } from '@/app/providers';
import { TopNav } from '@/components/layout/TopNav';
import { IntroScreen } from '@/components/intro/IntroScreen';
import { VehicleIllustration } from '@/components/vehicles/VehicleIllustration';

const INTRO_SEEN_KEY = 'ever_intro_seen_session';

export function LandingPage() {
  const { user } = useApp();
  const [showIntro, setShowIntro] = useState(() => {
    try {
      return sessionStorage.getItem(INTRO_SEEN_KEY) !== '1';
    } catch {
      return false;
    }
  });

  const handleIntroDone = () => {
    try {
      sessionStorage.setItem(INTRO_SEEN_KEY, '1');
    } catch {
      // ignore storage errors
    }
    setShowIntro(false);
  };

  if (showIntro) {
    return <IntroScreen onComplete={handleIntroDone} />;
  }

  return (
    <div className="flex min-h-screen flex-col bg-[#080e1a] text-slate-100">
      <TopNav variant="public" />

      <main className="flex-1">
        {/* Hero */}
        <section className="border-b border-slate-800/80">
          <div className="mx-auto grid max-w-[1440px] grid-cols-1 items-center gap-12 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:py-24">
            <div className="lg:col-span-6">
              <p className="font-mono text-xs text-cyan-300">
                TECHNEX-26 · PS ID: R2 · Prototype platform
              </p>
              <h1 className="mt-4 max-w-xl text-[clamp(2.25rem,4vw,3.75rem)] font-bold leading-[1.08] tracking-tight text-white [text-wrap:balance]">
                Make every EV fleet decision count.
              </h1>
              <p className="mt-5 max-w-lg text-base leading-relaxed text-slate-300">
                Plan deliveries, assign the right electric vehicle, and account for
                energy, charging access, and an estimated relative battery-wear
                score in one operational workflow.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Link
                  to={user ? '/overview' : '/login'}
                  className="inline-flex items-center gap-2 rounded-lg bg-cyan-500 px-5 py-3 text-sm font-semibold text-slate-950 transition-colors hover:bg-cyan-400"
                >
                  {user ? 'Open Dashboard' : 'Get started'}
                  <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Link>
                <a
                  href="#how-it-works"
                  className="rounded-lg border border-slate-700 px-5 py-3 text-sm font-medium text-slate-200 transition-colors hover:border-slate-500 hover:bg-slate-800/60"
                >
                  Explore how it works
                </a>
              </div>
              <p className="mt-5 text-xs text-slate-400">
                Mixed 2W &amp; 4W fleet support · Demo data included · No API keys required to preview
              </p>
            </div>

            {/* Clean dashboard preview composition */}
            <div className="lg:col-span-6">
              <div className="rounded-2xl border border-slate-800 bg-[#0f172a] p-5">
                <div className="mb-4 flex items-center justify-between border-b border-slate-800 pb-3">
                  <div>
                    <p className="text-xs font-semibold text-white">
                      Sample Route Assignment Preview
                    </p>
                    <p className="text-[11px] text-slate-400">
                      Illustrative prototype snapshot · Jabalpur depot
                    </p>
                  </div>
                  <span className="font-mono text-[11px] text-amber-300">
                    Demo data
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div className="rounded-xl border border-cyan-500/35 bg-[#102036] p-3.5">
                    <p className="text-[11px] font-medium text-cyan-300">
                      Recommended EV
                    </p>
                    <p className="mt-1 text-sm font-semibold text-white">
                      EV-03 Cargo EV
                    </p>
                    <div className="my-2 flex justify-center rounded-lg bg-[#0b1322] py-2">
                      <VehicleIllustration
                        subtype="cargo_two_wheeler"
                        category="two_wheeler"
                        className="h-12 w-24"
                      />
                    </div>
                    <p className="font-mono text-[11px] text-slate-300">
                      SoC 91% · SoH 91% · 180 kg cap
                    </p>
                  </div>

                  <div className="space-y-2.5">
                    <div className="rounded-xl border border-slate-800 bg-[#0b1322] p-3">
                      <p className="text-[11px] text-slate-400">Energy &amp; reserve</p>
                      <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-white">
                        1.30 kWh · 60% arrival SoC
                      </p>
                    </div>
                    <div className="rounded-xl border border-slate-800 bg-[#0b1322] p-3">
                      <p className="text-[11px] text-slate-400">
                        Energy advisor action
                      </p>
                      <p className="mt-0.5 text-sm font-semibold text-emerald-300">
                        Continue (reserve satisfied)
                      </p>
                    </div>
                    <div className="rounded-xl border border-amber-500/25 bg-amber-950/15 p-3">
                      <p className="text-[11px] text-amber-200">
                        Relative wear score (heuristic)
                      </p>
                      <p className="mt-0.5 font-mono text-sm font-semibold tabular-nums text-amber-100">
                        1.60 · not measured degradation
                      </p>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Problem */}
        <section id="problem" className="mx-auto max-w-[1440px] px-4 py-16 sm:px-6">
          <div className="max-w-2xl">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              Distance-only routing misses what matters for EV fleets
            </h2>
            <p className="mt-3 text-sm leading-relaxed text-slate-300">
              Fleet operators balance delivery commitments, vehicle range, payload
              limits, charging compatibility, and battery health simultaneously.
              Assigning vehicles purely on distance or travel time can send an
              already strained pack on a demanding leg while suitable EVs sit idle.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 gap-6 md:grid-cols-3">
            {[
              {
                icon: ShieldAlert,
                title: 'Payload and range mismatches',
                body: 'Mixed fleets of scooters, cargo two-wheelers, cars, and vans fail differently when loads spike or SoC reserves drop.',
              },
              {
                icon: BatteryCharging,
                title: 'Opaque charge vs swap choices',
                body: 'Operators need side-by-side INR, time, and stranding-risk trade-offs before routing to a charger or battery swap cabinet.',
              },
              {
                icon: MapPin,
                title: 'Unverified station data',
                body: 'Public station feeds often lack live status. EVer surfaces source provenance and marks unknown availability honestly.',
              },
            ].map((item) => (
              <div
                key={item.title}
                className="rounded-xl border border-slate-800 bg-[#0f172a] p-5"
              >
                <item.icon className="h-5 w-5 text-cyan-400" aria-hidden="true" />
                <h3 className="mt-3 text-base font-semibold text-white">
                  {item.title}
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-400">
                  {item.body}
                </p>
              </div>
            ))}
          </div>
        </section>

        {/* How it works */}
        <section
          id="how-it-works"
          className="border-y border-slate-800/80 bg-[#0b1220]"
        >
          <div className="mx-auto max-w-[1440px] px-4 py-16 sm:px-6">
            <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              How EVer works
            </h2>
            <div className="mt-8 grid grid-cols-1 gap-6 sm:grid-cols-2 lg:grid-cols-4">
              {[
                {
                  step: '01',
                  title: 'Register your fleet',
                  body: 'Add electric 2W and 4W assets with battery capacity, SoC, SoH, payload, connector type, and data-quality tags.',
                },
                {
                  step: '02',
                  title: 'Set trip or batch jobs',
                  body: 'Enter a single origin-destination route or select multiple depot deliveries with priorities and reserve SoC targets.',
                },
                {
                  step: '03',
                  title: 'Evaluate trade-offs',
                  body: 'Inspect feasible vehicle rankings, infeasible reason codes, continue/charge/swap advisor tables, and baseline comparisons.',
                },
                {
                  step: '04',
                  title: 'Stress-test with what-ifs',
                  body: 'Override a station to unavailable or lower a vehicle SoC on a copy to check rerouting resilience before dispatch.',
                },
              ].map((s) => (
                <div key={s.step} className="space-y-2 border-t border-slate-700 pt-4">
                  <span className="font-mono text-xs text-cyan-300">{s.step}</span>
                  <h3 className="text-base font-semibold text-white">{s.title}</h3>
                  <p className="text-xs leading-relaxed text-slate-400">{s.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Features + Why EVer */}
        <section id="features" className="mx-auto max-w-[1440px] px-4 py-16 sm:px-6">
          <div className="grid grid-cols-1 gap-10 lg:grid-cols-12">
            <div className="lg:col-span-5">
              <h2 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
                Why EVer
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-300">
                Built as a focused dispatch prototype that keeps every assumption
                visible: no fabricated live telemetry, no hidden score math on the
                frontend, and clear labels when demo fixtures or straight-line
                estimates are in use.
              </p>
              <div className="mt-6 rounded-xl border border-amber-500/30 bg-amber-950/15 p-5">
                <p className="font-mono text-[11px] text-amber-300">
                  Core USP · BatteryLife Intelligence
                </p>
                <h3 className="mt-1.5 text-lg font-semibold text-white">
                  Wear-aware dispatch alongside cost and time
                </h3>
                <p className="mt-2 text-xs leading-relaxed text-slate-300">
                  EVer integrates an estimated relative battery-wear score into
                  route comparison and vehicle ranking workflows.{' '}
                  <strong>
                    This prototype score is a relative optimization heuristic — not
                    a measured battery degradation percentage or a substitute for
                    BMS telemetry.
                  </strong>
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:col-span-7">
              {[
                {
                  title: 'Fleet garage & specs',
                  body: 'Create, inspect, edit, and remove 2W and 4W vehicles with optional catalog pre-fill and data-quality badges.',
                },
                {
                  title: 'Explainable vehicle ranking',
                  body: 'Recommended vehicles are surfaced alongside ranked alternatives and explicit reason codes for infeasible options.',
                },
                {
                  title: 'Energy advisor option table',
                  body: 'Compare continue, plug-in charge, and battery swap options by INR, added time, CO₂, and stranding risk.',
                },
                {
                  title: 'Fleet Optimizer comparison',
                  body: 'Contrast Standard baseline against EVer assignments across multi-delivery routes with Scenario B overrides.',
                },
                {
                  title: 'Break-even analysis',
                  body: 'Inspect daily-km charge vs swap cost-per-km curves and crossover thresholds per vehicle.',
                },
                {
                  title: 'What-if sandbox',
                  body: 'Simulate lower SoC, scaled payloads, urgent drops, or station outages without mutating live fleet data.',
                },
              ].map((f) => (
                <div
                  key={f.title}
                  className="rounded-xl border border-slate-800 bg-[#0f172a] p-4"
                >
                  <h3 className="text-sm font-semibold text-white">{f.title}</h3>
                  <p className="mt-1.5 text-xs leading-relaxed text-slate-400">
                    {f.body}
                  </p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Industry relevance & scalability */}
        <section
          id="impact"
          className="border-t border-slate-800/80 bg-[#0b1220]"
        >
          <div className="mx-auto max-w-[1440px] px-4 py-16 sm:px-6">
            <div className="grid grid-cols-1 gap-10 lg:grid-cols-2">
              <div>
                <TrendingUp className="h-5 w-5 text-cyan-400" aria-hidden="true" />
                <h2 className="mt-3 text-2xl font-bold text-white">
                  Industry relevance
                </h2>
                <ul className="mt-4 space-y-2 text-sm text-slate-300">
                  <li>· Last-mile e-commerce and parcel delivery fleets</li>
                  <li>· Hyperlocal logistics, pharmacy, and food delivery operators</li>
                  <li>· Urban service and maintenance EV fleets</li>
                  <li>· Potential future SaaS/API workflow for fleet-management providers</li>
                </ul>
              </div>
              <div>
                <h2 className="mt-8 text-2xl font-bold text-white lg:mt-8">
                  Designed to scale incrementally
                </h2>
                <p className="mt-3 text-sm leading-relaxed text-slate-300">
                  Start with a single depot and a mixed 2W/4W fleet. The contract-first
                  architecture is structured to extend toward multiple depots, larger
                  dispatch batches, live traffic routing, verified charging-network
                  feeds, and direct BMS telemetry when available.
                </p>
              </div>
            </div>

            <div className="mt-12 flex flex-col items-start justify-between gap-4 rounded-2xl border border-slate-800 bg-[#0f172a] p-6 sm:flex-row sm:items-center sm:p-8">
              <div>
                <h2 className="text-xl font-bold text-white">
                  Explore the EVer prototype
                </h2>
                <p className="mt-1 text-xs text-slate-400">
                  Try the full journey in demo mode with pre-loaded vehicles, stations, and deliveries.
                </p>
              </div>
              <div className="flex shrink-0 gap-3">
                <Link
                  to="/login"
                  className="rounded-lg bg-cyan-500 px-5 py-2.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-cyan-400"
                >
                  Open demo workspace
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-800/80 bg-[#060b14] py-6 text-xs text-slate-400">
        <div className="mx-auto flex max-w-[1440px] flex-wrap items-center justify-between gap-3 px-4 sm:px-6">
          <span>EVer · TECHNEX-26 · PS ID: R2</span>
          <span>
            Prototype disclaimer: sample data, cost ledgers, and relative wear scores are illustrative heuristics, not measured commercial guarantees.
          </span>
        </div>
      </footer>
    </div>
  );
}

