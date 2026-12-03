import { format as echartsFormat } from 'echarts/core';
import type { EChartsCoreOption } from 'echarts/core';

import type { Column, Row, TeamEntity } from '@/api/contract';
import { visibleColor } from '@/lib/color';
import { formatCell, columnHeader, toNumber } from '@/lib/format';
import { lookupTeam } from '@/lib/teams';
import type { ChartTheme } from './chartTheme';
import { MAX_BARS, type ResolvedChart } from './chooseChart';

const escape = (text: string) => echartsFormat.encodeHTML(text);

const FONT = 'Inter, ui-sans-serif, system-ui, sans-serif';

function baseOption(theme: ChartTheme): EChartsCoreOption {
  return {
    backgroundColor: 'transparent',
    textStyle: { fontFamily: FONT, color: theme.text },
    animationDuration: 400,
    tooltip: {
      backgroundColor: theme.surface,
      borderColor: theme.grid,
      textStyle: { color: theme.text, fontFamily: FONT, fontSize: 12 },
      confine: true,
    },
  };
}

function axisStyle(theme: ChartTheme) {
  return {
    axisLine: { lineStyle: { color: theme.grid } },
    axisTick: { show: false },
    axisLabel: { color: theme.muted, fontSize: 11 },
    splitLine: { lineStyle: { color: theme.grid, type: 'dashed' as const } },
    nameTextStyle: { color: theme.muted, fontSize: 11 },
  };
}

function teamColor(row: Row, team: Column | null, teams: TeamEntity[], theme: ChartTheme): string {
  const info = team ? lookupTeam(String(row[team.key] ?? ''), teams) : null;
  return info ? visibleColor(info.color, info.color2, theme.surface) : theme.accent;
}

function cellText(row: Row, column: Column): string {
  return formatCell(row[column.key] ?? null, column);
}

function buildBar(chart: Extract<ResolvedChart, { kind: 'bar' }>, rows: Row[], teams: TeamEntity[], theme: ChartTheme) {
  const shown = rows.filter((r) => toNumber(r[chart.value.key] ?? null) !== null).slice(0, MAX_BARS);
  const ordered = [...shown].reverse(); // ECharts draws the first category at the bottom of a horizontal bar chart.

  return {
    ...baseOption(theme),
    grid: { left: 8, right: 56, top: 8, bottom: 8, containLabel: true },
    tooltip: {
      ...(baseOption(theme).tooltip as object),
      trigger: 'item',
      formatter: (p: { dataIndex: number }) => {
        const row = ordered[p.dataIndex];
        if (!row) return '';
        return `<strong>${escape(cellText(row, chart.category))}</strong><br/>${escape(columnHeader(chart.value))}: ${escape(cellText(row, chart.value))}`;
      },
    },
    xAxis: { type: 'value', ...axisStyle(theme), axisLabel: { show: false }, splitLine: { show: false } },
    yAxis: {
      type: 'category',
      data: ordered.map((r) => cellText(r, chart.category)),
      ...axisStyle(theme),
      axisLabel: { color: theme.text, fontSize: 12, width: 140, overflow: 'truncate' },
      axisLine: { show: false },
    },
    series: [
      {
        type: 'bar',
        barMaxWidth: 22,
        data: ordered.map((r) => ({
          value: toNumber(r[chart.value.key] ?? null),
          itemStyle: { color: teamColor(r, chart.team, teams, theme), borderRadius: [0, 4, 4, 0] },
        })),
        label: {
          show: true,
          position: 'right',
          color: theme.text,
          fontSize: 11,
          formatter: (p: { dataIndex: number }) => {
            const row = ordered[p.dataIndex];
            return row ? cellText(row, chart.value) : '';
          },
        },
      },
    ],
  };
}

function sortedDistinct(rows: Row[], column: Column): (string | number)[] {
  const values = Array.from(new Set(rows.map((r) => r[column.key]).filter((v) => v !== null && v !== undefined)));
  return (values as (string | number)[]).sort((a, b) => {
    const na = toNumber(a);
    const nb = toNumber(b);
    if (na !== null && nb !== null) return na - nb;
    return String(a).localeCompare(String(b));
  });
}

function buildLine(chart: Extract<ResolvedChart, { kind: 'line' }>, rows: Row[], theme: ChartTheme) {
  const xs = sortedDistinct(rows, chart.x);
  const valueAt = (subset: Row[], y: Column, x: string | number) => {
    const row = subset.find((r) => r[chart.x.key] === x);
    return row ? toNumber(row[y.key] ?? null) : null;
  };

  const series = chart.series
    ? sortedDistinct(rows, chart.series).map((name) => {
        const subset = rows.filter((r) => r[chart.series!.key] === name);
        return { name: String(name), data: xs.map((x) => valueAt(subset, chart.ys[0]!, x)) };
      })
    : chart.ys.map((y) => ({ name: columnHeader(y), data: xs.map((x) => valueAt(rows, y, x)) }));
  const primary = chart.ys[0]!;

  return {
    ...baseOption(theme),
    color: theme.palette,
    legend: series.length > 1 ? { top: 0, textStyle: { color: theme.text }, icon: 'roundRect' } : undefined,
    grid: { left: 8, right: 16, top: series.length > 1 ? 36 : 12, bottom: 32, containLabel: true },
    tooltip: {
      ...(baseOption(theme).tooltip as object),
      trigger: 'axis',
      valueFormatter: (v: number | null) => (v === null || v === undefined ? '—' : formatCell(v, primary)),
    },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: xs.map((x) => formatCell(x, chart.x)),
      name: chart.x.label,
      nameLocation: 'middle',
      nameGap: 28,
      ...axisStyle(theme),
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      scale: true,
      ...axisStyle(theme),
      axisLabel: { color: theme.muted, fontSize: 11, formatter: (v: number) => formatCell(v, primary) },
    },
    series: series.map((s) => ({
      type: 'line',
      name: s.name,
      data: s.data,
      connectNulls: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { width: 2 },
    })),
  };
}

const MAX_POINT_LABELS = 40;

function buildScatter(
  chart: Extract<ResolvedChart, { kind: 'scatter' }>,
  rows: Row[],
  teams: TeamEntity[],
  theme: ChartTheme,
) {
  const points = rows
    .map((row) => ({ row, x: toNumber(row[chart.x.key] ?? null), y: toNumber(row[chart.y.key] ?? null) }))
    .filter((p): p is { row: Row; x: number; y: number } => p.x !== null && p.y !== null);
  const mean = (values: number[]) => values.reduce((a, b) => a + b, 0) / Math.max(values.length, 1);
  const showLabels = Boolean(chart.label) && points.length <= MAX_POINT_LABELS;
  const averageLine = { color: theme.muted, type: 'dashed' as const, width: 1 };

  return {
    ...baseOption(theme),
    grid: { left: 8, right: 24, top: 16, bottom: 32, containLabel: true },
    tooltip: {
      ...(baseOption(theme).tooltip as object),
      trigger: 'item',
      formatter: (p: { dataIndex: number }) => {
        const point = points[p.dataIndex];
        if (!point) return '';
        const name = chart.label ? `<strong>${escape(cellText(point.row, chart.label))}</strong><br/>` : '';
        return `${name}${escape(columnHeader(chart.x))}: ${escape(cellText(point.row, chart.x))}<br/>${escape(columnHeader(chart.y))}: ${escape(cellText(point.row, chart.y))}`;
      },
    },
    xAxis: {
      type: 'value',
      scale: true,
      name: columnHeader(chart.x),
      nameLocation: 'middle',
      nameGap: 28,
      ...axisStyle(theme),
      axisLabel: { color: theme.muted, fontSize: 11, formatter: (v: number) => formatCell(v, chart.x) },
    },
    yAxis: {
      type: 'value',
      scale: true,
      inverse: chart.invertY,
      ...axisStyle(theme),
      axisLabel: { color: theme.muted, fontSize: 11, formatter: (v: number) => formatCell(v, chart.y) },
    },
    series: [
      {
        type: 'scatter',
        symbolSize: 11,
        data: points.map((p) => ({
          value: [p.x, p.y],
          itemStyle: { color: teamColor(p.row, chart.team, teams, theme), borderColor: theme.surface, borderWidth: 1 },
        })),
        label: {
          show: showLabels,
          position: 'right',
          color: theme.text,
          fontSize: 10,
          formatter: (p: { dataIndex: number }) => {
            const point = points[p.dataIndex];
            return point && chart.label ? cellText(point.row, chart.label) : '';
          },
        },
        labelLayout: { hideOverlap: true },
        markLine: {
          silent: true,
          symbol: 'none',
          label: { show: false },
          lineStyle: averageLine,
          data: [{ xAxis: mean(points.map((p) => p.x)) }, { yAxis: mean(points.map((p) => p.y)) }],
        },
      },
    ],
  };
}

// Pure: turns a resolved chart plus rows into an ECharts option. Kept separate from the component so it is testable.
export function buildOption(chart: ResolvedChart, rows: Row[], teams: TeamEntity[], theme: ChartTheme): EChartsCoreOption {
  switch (chart.kind) {
    case 'bar':
      return buildBar(chart, rows, teams, theme);
    case 'line':
      return buildLine(chart, rows, theme);
    case 'scatter':
      return buildScatter(chart, rows, teams, theme);
  }
}

export function chartHeight(chart: ResolvedChart, rows: Row[]): number {
  if (chart.kind !== 'bar') return 340;
  const bars = Math.min(rows.length, MAX_BARS);
  return Math.max(160, bars * 30 + 24);
}
