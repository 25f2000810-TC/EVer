// Formatting helpers enforcing contract rules:
// - null means unknown -> display "Unknown", never 0 or "N/A"
// - *_percent fields are 0-100 on the wire

export function fmtPercent(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unknown';
  return `${value.toFixed(digits)}%`;
}

export function fmtNumber(
  value: number | null | undefined,
  digits = 1,
  unit = '',
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unknown';
  const suffix = unit ? ` ${unit}` : '';
  return `${value.toFixed(digits)}${suffix}`;
}

export function fmtInr(value: number | null | undefined, digits = 0): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unknown';
  return `₹${value.toFixed(digits)}`;
}

export function fmtSignedInr(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unknown';
  const sign = value > 0 ? '+' : value < 0 ? '−' : '';
  return `${sign}₹${Math.abs(value).toFixed(digits)}`;
}

export function fmtSigned(
  value: number | null | undefined,
  digits = 2,
  unit = '',
): string {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Unknown';
  const sign = value > 0 ? '+' : value < 0 ? '−' : '';
  const suffix = unit ? ` ${unit}` : '';
  return `${sign}${Math.abs(value).toFixed(digits)}${suffix}`;
}

export function fmtCo2(grams: number | null | undefined): string {
  if (grams === null || grams === undefined || Number.isNaN(grams)) return 'Unknown';
  if (grams >= 1000) return `${(grams / 1000).toFixed(2)} kg`;
  return `${Math.round(grams)} g`;
}

export function fmtDuration(minutes: number | null | undefined): string {
  if (minutes === null || minutes === undefined || Number.isNaN(minutes)) return 'Unknown';
  const rounded = Math.round(minutes);
  if (rounded < 60) return `${rounded} min`;
  const h = Math.floor(rounded / 60);
  const m = rounded % 60;
  return m === 0 ? `${h}h` : `${h}h ${m}m`;
}

export function fmtDateTime(iso: string | null | undefined): string {
  if (!iso) return 'Unknown';
  try {
    return new Intl.DateTimeFormat('en-IN', {
      dateStyle: 'medium',
      timeStyle: 'short',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

export function humanizeEnum(value: string | null | undefined): string {
  if (!value) return 'Unknown';
  return value
    .replace(/_/g, ' ')
    .replace(/\b\w/g, (ch) => ch.toUpperCase());
}

export function formatAvailability(
  value: 'available' | 'unavailable' | 'unknown' | null | undefined,
): string {
  if (value === 'available') return 'Available';
  if (value === 'unavailable') return 'Unavailable';
  return 'Unknown';
}
