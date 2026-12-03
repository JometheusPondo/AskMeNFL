import { useMemo } from 'react';

import type { Column, Row, TeamEntity } from '@/api/contract';
import { Card, CardHeader } from '@/components/ui/Card';
import { useTheme } from '@/hooks/useTheme';
import { columnHeader } from '@/lib/format';
import { buildOption, chartHeight } from './buildOption';
import { readChartTheme } from './chartTheme';
import { MAX_BARS, type ResolvedChart } from './chooseChart';
import { EChart } from './EChart';

interface ChartCardProps {
  chart: ResolvedChart;
  rows: Row[];
  teams: TeamEntity[];
}

function defaultTitle(chart: ResolvedChart): string {
  switch (chart.kind) {
    case 'bar':
      return columnHeader(chart.value);
    case 'line':
      return chart.series
        ? `${columnHeader(chart.ys[0]!)} by ${chart.x.label.toLowerCase()}`
        : `${chart.ys.map(columnHeader).join(', ')} by ${chart.x.label.toLowerCase()}`;
    case 'scatter':
      return `${columnHeader(chart.y)} vs ${columnHeader(chart.x)}`;
  }
}

function defaultSubtitle(chart: ResolvedChart, rows: Row[], hasTeam: boolean): string | null {
  const notes: string[] = [];
  if (chart.kind === 'bar' && rows.length > MAX_BARS) notes.push(`top ${MAX_BARS} of ${rows.length}`);
  if (chart.kind === 'scatter') {
    // The y axis has no room for a rotated name, so both axes are named here.
    const up = chart.invertY ? `${columnHeader(chart.y)} (lower is better, so better is up)` : columnHeader(chart.y);
    notes.push(`↑ ${up}`, `→ ${columnHeader(chart.x)}`, 'dashed lines = average');
  }
  if (chart.kind !== 'line' && hasTeam) notes.push('colored by team');
  return notes.length ? notes.join(' · ') : null;
}

function describe(chart: ResolvedChart, column: Column | null): string {
  return `${chart.kind} chart${column ? ` of ${column.label}` : ''}`;
}

export function ChartCard({ chart, rows, teams }: ChartCardProps) {
  const { theme } = useTheme();
  const option = useMemo(() => buildOption(chart, rows, teams, readChartTheme(theme === 'dark')), [chart, rows, teams, theme]);
  const hasTeam = chart.kind !== 'line' && chart.team !== null;
  const primary = chart.kind === 'bar' ? chart.value : chart.kind === 'line' ? (chart.ys[0] ?? null) : chart.y;

  return (
    <Card>
      <CardHeader title={chart.title ?? defaultTitle(chart)} subtitle={chart.subtitle ?? defaultSubtitle(chart, rows, hasTeam)} />
      <div className="px-2 pt-2 pb-3 sm:px-4">
        <EChart option={option} height={chartHeight(chart, rows)} ariaLabel={describe(chart, primary)} />
      </div>
    </Card>
  );
}
