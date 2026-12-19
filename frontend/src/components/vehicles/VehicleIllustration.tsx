import type { VehicleCategory, VehicleSubtype } from '@/types/enums';

export function VehicleIllustration({
  subtype,
  category,
  className = 'h-14 w-24',
  accent = '#d6b56d',
}: {
  subtype: VehicleSubtype | null;
  category: VehicleCategory;
  className?: string;
  accent?: string;
}) {
  const kind: VehicleSubtype =
    subtype ?? (category === 'four_wheeler' ? 'van' : 'scooter');

  if (kind === 'cargo_two_wheeler') {
    return (
      <svg viewBox="0 0 120 64" className={className} fill="none" aria-hidden="true">
        <line x1="8" y1="54" x2="112" y2="54" stroke="#1e293b" strokeWidth="2" />
        {/* Cargo box */}
        <rect x="20" y="14" width="38" height="24" rx="4" fill="#132238" stroke={accent} strokeWidth="1.8" />
        <path d="M27 22h24M27 29h14" stroke="#475569" strokeWidth="1.5" strokeLinecap="round" />
        {/* Frame */}
        <path d="M26 42h38l16-14h10l6 14" stroke="#cbd5e1" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M74 18h14l-2 10" stroke="#94a3b8" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
        {/* Handlebar light */}
        <circle cx="91" cy="24" r="2.2" fill={accent} />
        {/* Wheels */}
        <circle cx="32" cy="45" r="9" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="32" cy="45" r="3" fill={accent} />
        <circle cx="90" cy="45" r="9" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="90" cy="45" r="3" fill={accent} />
      </svg>
    );
  }

  if (kind === 'motorcycle') {
    return (
      <svg viewBox="0 0 120 64" className={className} fill="none" aria-hidden="true">
        <line x1="8" y1="54" x2="112" y2="54" stroke="#1e293b" strokeWidth="2" />
        <path d="M30 43 45 27h24l15 16" stroke="#cbd5e1" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        <path d="M46 28 60 22l18 4-9 10H52l-6-8Z" fill="#132238" stroke={accent} strokeWidth="1.7" strokeLinejoin="round" />
        <path d="M74 18h10l4 8" stroke="#94a3b8" strokeWidth="2" strokeLinecap="round" />
        <circle cx="88" cy="26" r="2" fill={accent} />
        <circle cx="29" cy="44" r="10" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="29" cy="44" r="3.5" fill={accent} />
        <circle cx="88" cy="44" r="10" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="88" cy="44" r="3.5" fill={accent} />
      </svg>
    );
  }

  if (kind === 'van') {
    return (
      <svg viewBox="0 0 120 64" className={className} fill="none" aria-hidden="true">
        <line x1="6" y1="54" x2="114" y2="54" stroke="#1e293b" strokeWidth="2" />
        {/* Body */}
        <path
          d="M14 44V18a4 4 0 0 1 4-4h58a4 4 0 0 1 3.4 1.9L92 30l12 4a4 4 0 0 1 2.7 3.8V44H14Z"
          fill="#132238"
          stroke="#cbd5e1"
          strokeWidth="1.9"
          strokeLinejoin="round"
        />
        {/* Windshield */}
        <path d="M74 18h3.5l10 12H74V18Z" fill="#d6b56d" fillOpacity="0.22" stroke={accent} strokeWidth="1.4" />
        {/* Electric accent strip */}
        <line x1="20" y1="31" x2="64" y2="31" stroke={accent} strokeWidth="2" strokeLinecap="round" />
        <line x1="20" y1="23" x2="48" y2="23" stroke="#334155" strokeWidth="1.6" strokeLinecap="round" />
        {/* Headlight */}
        <rect x="101" y="36" width="5" height="3" rx="1" fill={accent} />
        {/* Wheels */}
        <circle cx="32" cy="46" r="8" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="32" cy="46" r="2.8" fill={accent} />
        <circle cx="88" cy="46" r="8" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="88" cy="46" r="2.8" fill={accent} />
      </svg>
    );
  }

  if (kind === 'car') {
    return (
      <svg viewBox="0 0 120 64" className={className} fill="none" aria-hidden="true">
        <line x1="6" y1="54" x2="114" y2="54" stroke="#1e293b" strokeWidth="2" />
        <path
          d="M14 44v-7l14-4 15-12h31l16 12 14 4a3 3 0 0 1 2 2.9V44H14Z"
          fill="#132238"
          stroke="#cbd5e1"
          strokeWidth="1.9"
          strokeLinejoin="round"
        />
        <path d="M35 32 46 23h24l12 9H35Z" fill="#d6b56d" fillOpacity="0.22" stroke={accent} strokeWidth="1.4" strokeLinejoin="round" />
        <line x1="58" y1="23" x2="58" y2="32" stroke="#1e293b" strokeWidth="1.5" />
        <rect x="100" y="37" width="5" height="2.5" rx="1" fill={accent} />
        <circle cx="33" cy="46" r="8" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="33" cy="46" r="2.8" fill={accent} />
        <circle cx="87" cy="46" r="8" fill="#0f172a" stroke="#64748b" strokeWidth="2.5" />
        <circle cx="87" cy="46" r="2.8" fill={accent} />
      </svg>
    );
  }

  // scooter & other fallback
  return (
    <svg viewBox="0 0 120 64" className={className} fill="none" aria-hidden="true">
      <line x1="8" y1="54" x2="112" y2="54" stroke="#1e293b" strokeWidth="2" />
      <path
        d="M24 38c0-6 5-10 12-10h16l10 12h12l8-18h8"
        stroke="#cbd5e1"
        strokeWidth="2.3"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
      <path d="M26 30h24c2 0 4 2 4 5v4H26v-9Z" fill="#132238" stroke={accent} strokeWidth="1.6" />
      <path d="M77 18h10" stroke="#94a3b8" strokeWidth="2.4" strokeLinecap="round" />
      <circle cx="86" cy="24" r="2.1" fill={accent} />
      <circle cx="33" cy="45" r="8.5" fill="#0f172a" stroke="#64748b" strokeWidth="2.4" />
      <circle cx="33" cy="45" r="2.8" fill={accent} />
      <circle cx="86" cy="45" r="8.5" fill="#0f172a" stroke="#64748b" strokeWidth="2.4" />
      <circle cx="86" cy="45" r="2.8" fill={accent} />
    </svg>
  );
}
