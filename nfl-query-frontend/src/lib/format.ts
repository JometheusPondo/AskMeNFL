import type { Cell, Column } from '@/api/contract';

const EMPTY = '—';

const integerFormat = new Intl.NumberFormat('en-US', { maximumFractionDigits: 0 });
const dateFormat = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' });

const decimalFormats = new Map<number, Intl.NumberFormat>();

function decimalFormat(decimals: number): Intl.NumberFormat {
  let format = decimalFormats.get(decimals);
  if (!format) {
    format = new Intl.NumberFormat('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });
    decimalFormats.set(decimals, format);
  }
  return format;
}

export function toNumber(value: Cell): number | null {
  if (typeof value === 'number') return Number.isFinite(value) ? value : null;
  if (typeof value === 'string' && value.trim() !== '') {
    const parsed = Number(value);
    return Number.isFinite(parsed) ? parsed : null;
  }
  return null;
}

// Formats one cell for display. Seasons and weeks never get thousands separators; pct values are 0–100.
export function formatCell(value: Cell, column: Column): string {
  if (value === null || value === undefined || value === '') return EMPTY;
  if (typeof value === 'boolean') return value ? 'Yes' : 'No';

  switch (column.type) {
    case 'season':
    case 'week':
      return String(value);
    case 'int': {
      const n = toNumber(value);
      return n === null ? String(value) : integerFormat.format(n);
    }
    case 'float': {
      const n = toNumber(value);
      return n === null ? String(value) : decimalFormat(column.decimals ?? 2).format(n);
    }
    case 'pct': {
      const n = toNumber(value);
      return n === null ? String(value) : `${decimalFormat(column.decimals ?? 1).format(n)}%`;
    }
    case 'date': {
      const parsed = new Date(String(value));
      return Number.isNaN(parsed.getTime()) ? String(value) : dateFormat.format(parsed);
    }
    default:
      return String(value);
  }
}

// Header text with the unit, e.g. "Air yards (yds)". Percent units are implied by the % on each cell.
export function columnHeader(column: Column): string {
  if (!column.unit || column.type === 'pct' || column.unit === '%') return column.label;
  return `${column.label} (${column.unit})`;
}

export function formatDuration(ms: number): string {
  if (ms < 1000) return `${Math.round(ms)} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}
