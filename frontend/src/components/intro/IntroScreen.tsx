import { useEffect } from 'react';

export function IntroScreen({ onComplete }: { onComplete: () => void }) {
  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const delay = prefersReduced ? 650 : 3750;
    const timer = window.setTimeout(() => {
      onComplete();
    }, delay);
    return () => window.clearTimeout(timer);
  }, [onComplete]);

  return (
    <div
      className="fixed inset-0 z-[2000] flex flex-col items-center justify-center overflow-hidden bg-[#060b14] px-6 text-slate-100"
      aria-label="EVer intro animation"
    >
      <div className="absolute right-6 top-6">
        <button
          type="button"
          onClick={onComplete}
          className="rounded-lg border border-slate-700/80 bg-[#0f172a] px-4 py-2 text-xs font-medium text-slate-200 transition-colors hover:border-cyan-400/60 hover:text-cyan-200"
        >
          Skip intro
        </button>
      </div>

      <div className="w-full max-w-xl">
        <svg
          viewBox="0 0 560 190"
          className="h-auto w-full overflow-visible"
          fill="none"
          aria-hidden="true"
        >
          {/* Ground line */}
          <line
            x1="20"
            y1="150"
            x2="540"
            y2="150"
            stroke="rgba(148,163,184,0.2)"
            strokeWidth="2"
          />

          {/* Charging station */}
          <g className="intro-station">
            <rect
              x="76"
              y="62"
              width="48"
              height="88"
              rx="8"
              fill="#0f172a"
              stroke="#d6b56d"
              strokeWidth="2"
            />
            <rect x="86" y="76" width="28" height="22" rx="4" fill="#0b1322" stroke="#1e293b" />
            <path
              d="M101 80 94 89h6l-1 6 7-9h-6l1-6Z"
              fill="#38c987"
            />
            <rect x="68" y="144" width="64" height="6" rx="3" fill="#334155" />
          </g>

          {/* Cable & pulse */}
          <path
            d="M124 104 C162 104, 162 134, 198 124 C216 119, 224 114, 240 114"
            stroke="#d6b56d"
            strokeWidth="3.5"
            strokeLinecap="round"
            className="intro-cable"
          />
          <path
            d="M124 104 C162 104, 162 134, 198 124 C216 119, 224 114, 240 114"
            stroke="#cffafe"
            strokeWidth="4"
            strokeLinecap="round"
            className="intro-pulse"
          />

          {/* Wordmark and tagline above the ground line, right of the charging point */}
          <g className="intro-wordmark">
            <text
              x="150"
              y="112"
              fill="#ffffff"
              fontSize="40"
              fontWeight="700"
              letterSpacing="-1"
              fontFamily="Plus Jakarta Sans, system-ui, sans-serif"
            >
              EVer
            </text>
            <text
              x="152"
              y="136"
              fill="#94a3b8"
              fontSize="11"
              fontFamily="Plus Jakarta Sans, system-ui, sans-serif"
            >
              BatteryLife-aware EV fleet and route optimization
            </text>
          </g>

          {/* EV car + battery bar */}
          <g className="intro-car">
            {/* Body */}
            <path
              d="M238 134v-18l24-8 24-22h62l28 22 24 8a6 6 0 0 1 4 5.6V134H238Z"
              fill="#111d32"
              stroke="#e2e8f0"
              strokeWidth="2.4"
              strokeLinejoin="round"
            />
            {/* Windows */}
            <path
              d="M272 108l20-16h48l21 16H272Z"
              fill="#0ea5e9"
              fillOpacity="0.22"
              stroke="#d6b56d"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
            {/* Battery fill bar inside vehicle */}
            <rect
              x="278"
              y="117"
              width="76"
              height="10"
              rx="3"
              fill="#0b1322"
              stroke="rgba(148,163,184,0.35)"
              strokeWidth="1"
            />
            <rect
              x="280"
              y="119"
              width="72"
              height="6"
              rx="2"
              fill="#38c987"
              className="intro-battery-bar"
            />
            {/* Headlight */}
            <rect x="394" y="120" width="9" height="4" rx="2" fill="#38c987" />
            {/* Wheels */}
            <circle cx="278" cy="136" r="15" fill="#080e1a" stroke="#64748b" strokeWidth="4" />
            <circle cx="278" cy="136" r="5" fill="#38c987" />
            <circle cx="364" cy="136" r="15" fill="#080e1a" stroke="#64748b" strokeWidth="4" />
            <circle cx="364" cy="136" r="5" fill="#38c987" />
          </g>
        </svg>
      </div>
    </div>
  );
}
