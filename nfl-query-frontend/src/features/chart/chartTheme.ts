export interface ChartTheme {
  text: string;
  muted: string;
  grid: string;
  surface: string;
  accent: string;
  palette: string[];
}

// Categorical palette checked for contrast on both the light and dark card surfaces.
const LIGHT_PALETTE = ['#2563eb', '#d97706', '#059669', '#db2777', '#7c3aed', '#0891b2'];
const DARK_PALETTE = ['#60a5fa', '#fbbf24', '#34d399', '#f472b6', '#a78bfa', '#22d3ee'];

function cssVar(name: string, fallback: string): string {
  if (typeof window === 'undefined') return fallback;
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
  return value || fallback;
}

// Reads the page's color tokens so charts follow the same light/dark theme as the rest of the UI.
export function readChartTheme(dark: boolean): ChartTheme {
  return {
    text: cssVar('--text', dark ? '#e5e7eb' : '#0f172a'),
    muted: cssVar('--muted', dark ? '#94a3b8' : '#64748b'),
    grid: cssVar('--border', dark ? '#1f2a3d' : '#e2e8f0'),
    surface: cssVar('--surface', dark ? '#111827' : '#ffffff'),
    accent: cssVar('--accent', dark ? '#60a5fa' : '#2563eb'),
    palette: dark ? DARK_PALETTE : LIGHT_PALETTE,
  };
}
