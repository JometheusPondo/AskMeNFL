function channel(hex: string, offset: number): number {
  const value = Number.parseInt(hex.slice(offset, offset + 2), 16) / 255;
  return value <= 0.03928 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

function normalizeHex(hex: string): string | null {
  const trimmed = hex.trim().replace('#', '');
  if (/^[0-9a-f]{3}$/i.test(trimmed)) return trimmed.split('').map((c) => c + c).join('');
  return /^[0-9a-f]{6}$/i.test(trimmed) ? trimmed : null;
}

export function luminance(hex: string): number | null {
  const h = normalizeHex(hex);
  if (!h) return null;
  return 0.2126 * channel(h, 0) + 0.7152 * channel(h, 2) + 0.0722 * channel(h, 4);
}

export function contrastRatio(a: string, b: string): number {
  const la = luminance(a);
  const lb = luminance(b);
  if (la === null || lb === null) return 1;
  const [hi, lo] = la > lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

// Picks the team color that stays visible on the current background (e.g. Raiders black on a dark page).
export function visibleColor(primary: string, secondary: string, background: string, minimum = 1.6): string {
  if (contrastRatio(primary, background) >= minimum) return primary;
  if (contrastRatio(secondary, background) >= minimum) return secondary;
  return contrastRatio(primary, background) >= contrastRatio(secondary, background) ? primary : secondary;
}
