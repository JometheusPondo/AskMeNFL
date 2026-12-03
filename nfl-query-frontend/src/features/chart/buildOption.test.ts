import { describe, expect, it } from 'vitest';

import type { Column, Row } from '@/api/contract';
import { buildOption } from './buildOption';
import type { ChartTheme } from './chartTheme';
import type { ResolvedChart } from './chooseChart';

const theme: ChartTheme = { text: '#000', muted: '#666', grid: '#eee', surface: '#ffffff', accent: '#2563eb', palette: ['#111'] };
const player: Column = { key: 'player', label: 'Player', type: 'player' };
const team: Column = { key: 'team', label: 'Team', type: 'team' };
const yards: Column = { key: 'yards', label: 'Yards', type: 'int' };

const rows: Row[] = [
  { player: '<img src=x onerror=alert(1)>', team: 'LV', yards: 1500 },
  { player: 'B', team: 'SF', yards: 1200 },
];

const bar: ResolvedChart = { kind: 'bar', category: player, value: yards, team, title: null, subtitle: null };

type BarOption = {
  yAxis: { data: string[] };
  series: { data: { value: number; itemStyle: { color: string } }[] }[];
  tooltip: { formatter: (p: { dataIndex: number }) => string };
};

describe('buildOption', () => {
  it('puts the leader at the top of a horizontal bar chart', () => {
    const option = buildOption(bar, rows, [], theme) as unknown as BarOption;
    expect(option.yAxis.data).toEqual(['B', '<img src=x onerror=alert(1)>']);
    expect(option.series[0]!.data.map((d) => d.value)).toEqual([1200, 1500]);
  });

  it('colors bars by team and swaps to the secondary color when the primary is invisible', () => {
    const option = buildOption(bar, rows, [], { ...theme, surface: '#000000' }) as unknown as BarOption;
    const colors = option.series[0]!.data.map((d) => d.itemStyle.color);
    expect(colors).toEqual(['#AA0000', '#A5ACAF']);
  });

  it('escapes names in tooltips', () => {
    const option = buildOption(bar, rows, [], theme) as unknown as BarOption;
    const html = option.tooltip.formatter({ dataIndex: 1 });
    expect(html).not.toContain('<img');
    expect(html).toContain('&lt;img');
  });
});
