import {
  LABEL_TYPES,
  NUMERIC_TYPES,
  TIME_TYPES,
  type ChartSpec,
  type Column,
  type Row,
} from '@/api/contract';
import { toNumber } from '@/lib/format';

export const MAX_BARS = 25;
export const MAX_LINE_SERIES = 6;
export const MIN_SCATTER_POINTS = 5;

export type ResolvedChart =
  | { kind: 'bar'; category: Column; value: Column; team: Column | null; title: string | null; subtitle: string | null }
  | { kind: 'line'; x: Column; ys: Column[]; series: Column | null; title: string | null; subtitle: string | null }
  | {
      kind: 'scatter';
      x: Column;
      y: Column;
      label: Column | null;
      team: Column | null;
      invertY: boolean;
      title: string | null;
      subtitle: string | null;
    };

interface Shape {
  numeric: Column[];
  label: Column | null;
  time: Column | null;
  team: Column | null;
}

function distinctCount(rows: Row[], key: string): number {
  return new Set(rows.map((r) => r[key])).size;
}

// A time column only counts as an axis when it varies; "2026" repeated on every row of a ranking is just a filter.
function shapeOf(columns: Column[], rows: Row[]): Shape {
  return {
    numeric: columns.filter((c) => NUMERIC_TYPES.has(c.type)),
    label: columns.find((c) => c.type === 'player') ?? columns.find((c) => LABEL_TYPES.has(c.type)) ?? null,
    time: columns.find((c) => TIME_TYPES.has(c.type) && distinctCount(rows, c.key) > 1) ?? null,
    team: columns.find((c) => c.type === 'team') ?? null,
  };
}

// The column the rows are ordered by, which is what a "top N" question ranked on. Descending order wins over
// ascending (rankings are usually "most"), and the first metric is the fallback.
export function rankedColumn(numeric: Column[], rows: Row[]): Column | null {
  const sortedBy = (key: string, direction: 1 | -1) => {
    const values = rows.map((r) => toNumber(r[key] ?? null));
    if (values.some((v) => v === null) || new Set(values).size < 2) return false;
    return values.every((v, i) => i === 0 || (v! - values[i - 1]!) * direction >= 0);
  };
  return (
    numeric.find((c) => sortedBy(c.key, -1)) ?? numeric.find((c) => sortedBy(c.key, 1)) ?? numeric[0] ?? null
  );
}

function byKey(columns: Column[], key: string | null | undefined): Column | null {
  return key ? (columns.find((c) => c.key === key) ?? null) : null;
}

// Accepts the server's suggestion only if it names real columns of the right kind; otherwise returns undefined
// so the shape rules decide. `null` means the server explicitly asked for no chart.
function fromSpec(spec: ChartSpec, columns: Column[], rows: Row[]): ResolvedChart | null | undefined {
  if (spec.kind === 'none') return null;

  const shape = shapeOf(columns, rows);
  const x = byKey(columns, spec.x);
  const yKeys = Array.isArray(spec.y) ? spec.y : [spec.y];
  const ys = yKeys.map((k) => byKey(columns, k));
  if (!x || ys.length === 0 || ys.some((y) => !y || !NUMERIC_TYPES.has(y.type))) return undefined;

  const metrics = ys as Column[];
  const title = spec.title ?? null;
  const subtitle = spec.subtitle ?? null;

  if (spec.kind === 'bar') {
    return { kind: 'bar', category: x, value: metrics[0]!, team: shape.team, title, subtitle };
  }
  if (spec.kind === 'line') {
    const series = byKey(columns, spec.series);
    if (series && distinctCount(rows, series.key) > MAX_LINE_SERIES) return undefined;
    return { kind: 'line', x, ys: metrics, series, title, subtitle };
  }
  if (!NUMERIC_TYPES.has(x.type)) return undefined;
  return {
    kind: 'scatter',
    x,
    y: metrics[0]!,
    label: byKey(columns, spec.label) ?? shape.label,
    team: shape.team,
    invertY: spec.invertY ?? false,
    title,
    subtitle,
  };
}

// Picks the chart from the result's shape. Deterministic, so a bad model suggestion can't produce a nonsense chart.
export function chooseChart(columns: Column[], rows: Row[], spec?: ChartSpec | null): ResolvedChart | null {
  if (rows.length < 2) return null;

  if (spec) {
    const resolved = fromSpec(spec, columns, rows);
    if (resolved !== undefined) return resolved;
  }

  const shape = shapeOf(columns, rows);
  if (shape.numeric.length === 0) return null;

  if (shape.time) {
    const seriesCount = shape.label ? distinctCount(rows, shape.label.key) : 1;
    if (seriesCount > MAX_LINE_SERIES) return null;
    const ys = shape.label ? shape.numeric.slice(0, 1) : shape.numeric.slice(0, 3);
    return {
      kind: 'line',
      x: shape.time,
      ys,
      series: seriesCount > 1 ? shape.label : null,
      title: null,
      subtitle: null,
    };
  }

  if (!shape.label) return null;

  if (shape.numeric.length === 2 && rows.length >= MIN_SCATTER_POINTS) {
    return {
      kind: 'scatter',
      x: shape.numeric[0]!,
      y: shape.numeric[1]!,
      label: shape.label,
      team: shape.team,
      invertY: false,
      title: null,
      subtitle: null,
    };
  }

  const value = rankedColumn(shape.numeric, rows);
  if (!value) return null;
  return { kind: 'bar', category: shape.label, value, team: shape.team, title: null, subtitle: null };
}
