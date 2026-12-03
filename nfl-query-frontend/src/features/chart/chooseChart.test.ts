import { describe, expect, it } from 'vitest';

import type { Column, Row } from '@/api/contract';
import { chooseChart } from './chooseChart';

const player: Column = { key: 'player', label: 'Player', type: 'player' };
const team: Column = { key: 'team', label: 'Team', type: 'team' };
const season: Column = { key: 'season', label: 'Season', type: 'season' };
const week: Column = { key: 'week', label: 'Week', type: 'week' };
const yards: Column = { key: 'yards', label: 'Yards', type: 'int' };
const epa: Column = { key: 'epa', label: 'EPA', type: 'float' };
const cpoe: Column = { key: 'cpoe', label: 'CPOE', type: 'float' };

const ranked = Array.from({ length: 8 }, (_, i) => ({
  player: `P${i}`,
  team: 'KC',
  season: 2026,
  yards: 1000 + i,
  epa: 0.3 - i * 0.01,
  cpoe: i % 3,
})) satisfies Row[];

describe('chooseChart rules', () => {
  it('returns nothing for a single row', () => {
    expect(chooseChart([player, yards], [{ player: 'A', yards: 1 }])).toBeNull();
  });

  it('draws bars for a ranking and picks the column the rows are sorted by', () => {
    const chart = chooseChart([player, team, season, yards, epa, cpoe], ranked);
    expect(chart).toMatchObject({ kind: 'bar', category: player, value: epa, team });
  });

  it('ignores a season column that is the same on every row', () => {
    const chart = chooseChart([player, season, yards], ranked);
    expect(chart?.kind).toBe('bar');
  });

  it('draws one line per player for a week-by-week comparison', () => {
    const rows = [1, 2, 3].flatMap((w) => [
      { week: w, player: 'A', yards: 200 + w },
      { week: w, player: 'B', yards: 250 - w },
    ]);
    expect(chooseChart([week, player, yards], rows)).toMatchObject({ kind: 'line', x: week, series: player, ys: [yards] });
  });

  it('gives up on lines with too many players instead of drawing spaghetti', () => {
    const rows = Array.from({ length: 7 }, (_, p) => [1, 2].map((w) => ({ week: w, player: `P${p}`, yards: w }))).flat();
    expect(chooseChart([week, player, yards], rows)).toBeNull();
  });

  it('draws a scatter for two stats per entity', () => {
    const rows = ranked.map((r) => ({ team: r.player, epa: r.epa, cpoe: r.cpoe }));
    expect(chooseChart([team, epa, cpoe], rows)).toMatchObject({ kind: 'scatter', x: epa, y: cpoe });
  });

  it('returns nothing when there is nothing numeric', () => {
    expect(chooseChart([player, team], [{ player: 'A', team: 'KC' }, { player: 'B', team: 'BUF' }])).toBeNull();
  });
});

describe('chooseChart with a server suggestion', () => {
  it('uses a valid suggestion', () => {
    const chart = chooseChart([player, yards, epa], ranked, { kind: 'scatter', x: 'yards', y: 'epa', invertY: true });
    expect(chart).toMatchObject({ kind: 'scatter', x: yards, y: epa, invertY: true });
  });

  it('respects an explicit "none"', () => {
    expect(chooseChart([player, yards], ranked, { kind: 'none', x: '', y: '' })).toBeNull();
  });

  it('falls back to the rules when the suggestion names a missing column', () => {
    const chart = chooseChart([player, yards], ranked, { kind: 'line', x: 'nope', y: 'yards' });
    expect(chart?.kind).toBe('bar');
  });

  it('rejects a suggestion whose y column is not numeric', () => {
    const chart = chooseChart([player, yards], ranked, { kind: 'bar', x: 'yards', y: 'player' });
    expect(chart).toMatchObject({ kind: 'bar', category: player, value: yards });
  });
});
