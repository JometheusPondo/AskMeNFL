// Development-only fake backend (npm run dev:mock). Numbers are made up to exercise the layouts, not real stats.
import type { Column, QueryResponse, Row } from './contract';

const TEAMS = ['BUF', 'BAL', 'KC', 'DET', 'PHI', 'SF', 'CIN', 'GB', 'LA', 'MIA', 'HOU', 'TB', 'MIN', 'DAL', 'SEA', 'LAC',
  'PIT', 'ATL', 'DEN', 'ARI', 'IND', 'WAS', 'JAX', 'NO', 'CHI', 'NYJ', 'LV', 'TEN', 'NE', 'NYG', 'CAR', 'CLE'];

const QBS: [string, string][] = [
  ['J.Allen', 'BUF'], ['L.Jackson', 'BAL'], ['P.Mahomes', 'KC'], ['J.Goff', 'DET'], ['J.Hurts', 'PHI'], ['B.Purdy', 'SF'],
  ['J.Burrow', 'CIN'], ['J.Love', 'GB'], ['M.Stafford', 'LA'], ['T.Tagovailoa', 'MIA'], ['C.Stroud', 'HOU'], ['B.Mayfield', 'TB'],
];

// Deterministic pseudo-random numbers so the mock looks the same on every reload.
function seeded(seed: number) {
  let state = seed;
  return () => {
    state = (state * 16807) % 2147483647;
    return (state - 1) / 2147483646;
  };
}

function base(question: string): QueryResponse {
  return {
    contract_version: '1.0',
    success: true,
    question,
    answer: null,
    interpretation: [],
    columns: [],
    rows: [],
    row_count: 0,
    truncated: false,
    chart: null,
    entities: { players: [], teams: [] },
    suggestions: [],
    sql: null,
    timing: { llm_ms: 1840, db_ms: 12, total_ms: 1870 },
    error: null,
  };
}

function withRows(response: QueryResponse, columns: Column[], rows: Row[]): QueryResponse {
  return { ...response, columns, rows, row_count: rows.length };
}

function ranking(question: string): QueryResponse {
  const rand = seeded(7);
  const rows = QBS.map(([name, team]) => ({
    player: name,
    team,
    dropbacks: Math.round(320 + rand() * 180),
    epa_per_db: Number((0.05 + rand() * 0.25).toFixed(3)),
    cpoe: Number((-2 + rand() * 7).toFixed(1)),
    success_rate: Number((42 + rand() * 12).toFixed(1)),
  })).sort((a, b) => b.epa_per_db - a.epa_per_db);
  const leader = rows[0]!;

  return withRows(
    {
      ...base(question),
      answer: `${leader.player} leads qualified quarterbacks at ${leader.epa_per_db.toFixed(2)} EPA per dropback (sample data).`,
      interpretation: [
        { label: 'Season', value: '2026 (current)' },
        { label: 'Games', value: 'Regular season, weeks 1–13' },
        { label: 'Players', value: 'QBs with 200+ dropbacks' },
        { label: '"Efficient"', value: 'EPA per dropback' },
      ],
      entities: { players: [{ gsis_id: 'mock-1', name: 'Josh Allen', position: 'QB', team: 'BUF' }], teams: [] },
      suggestions: ['Same list but only the 4th quarter', 'Show success rate instead', 'Compare the top two week by week'],
      sql: "SELECT player, team, COUNT(*) AS dropbacks, AVG(epa) AS epa_per_db\nFROM plays\nWHERE season = 2026 AND season_type = 'REG' AND qb_dropback = 1\nGROUP BY 1, 2\nHAVING COUNT(*) >= 200\nORDER BY epa_per_db DESC",
    },
    [
      { key: 'player', label: 'QB', type: 'player' },
      { key: 'team', label: 'Team', type: 'team' },
      { key: 'dropbacks', label: 'Dropbacks', type: 'int' },
      { key: 'epa_per_db', label: 'EPA/dropback', type: 'float', decimals: 3 },
      { key: 'cpoe', label: 'CPOE', type: 'float', decimals: 1 },
      { key: 'success_rate', label: 'Success rate', type: 'pct' },
    ],
    rows,
  );
}

function trend(question: string): QueryResponse {
  const rand = seeded(11);
  const rows: Row[] = [];
  for (const player of ['B.Purdy', 'J.Burrow']) {
    for (let week = 1; week <= 12; week++) rows.push({ week, player, passing_yards: Math.round(180 + rand() * 170) });
  }

  return withRows(
    {
      ...base(question),
      answer: 'Both quarterbacks averaged between 250 and 270 passing yards per game (sample data).',
      interpretation: [{ label: 'Season', value: '2026' }, { label: 'Stat', value: 'Passing yards per game' }],
      entities: {
        players: [
          { gsis_id: 'mock-2', name: 'Brock Purdy', position: 'QB', team: 'SF' },
          { gsis_id: 'mock-3', name: 'Joe Burrow', position: 'QB', team: 'CIN' },
        ],
        teams: [],
      },
    },
    [
      { key: 'week', label: 'Week', type: 'week' },
      { key: 'player', label: 'Player', type: 'player' },
      { key: 'passing_yards', label: 'Passing yards', type: 'int', unit: 'yds' },
    ],
    rows,
  );
}

function quadrant(question: string): QueryResponse {
  const rand = seeded(23);
  const rows = TEAMS.map((team) => ({
    team,
    off_epa: Number((-0.15 + rand() * 0.3).toFixed(3)),
    def_epa: Number((-0.15 + rand() * 0.3).toFixed(3)),
  }));

  return withRows(
    {
      ...base(question),
      answer: 'Teams in the top-right are good on both sides of the ball (sample data).',
      interpretation: [{ label: 'Season', value: '2026' }, { label: 'Stat', value: 'EPA per play, offense vs defense' }],
      chart: { kind: 'scatter', x: 'off_epa', y: 'def_epa', label: 'team', invertY: true, title: 'Offense vs defense EPA per play' },
    },
    [
      { key: 'team', label: 'Team', type: 'team' },
      { key: 'off_epa', label: 'Offense EPA/play', type: 'float', decimals: 3 },
      { key: 'def_epa', label: 'Defense EPA/play allowed', type: 'float', decimals: 3 },
    ],
    rows,
  );
}

function lastTime(question: string): QueryResponse {
  return withRows(
    {
      ...base(question),
      answer: 'The most recent 4-interception game was in week 9 of 2026 (sample data).',
      interpretation: [{ label: 'Games', value: 'Regular season and playoffs, 1999–2026' }],
      entities: { players: [{ gsis_id: 'mock-4', name: 'Sample Quarterback', position: 'QB', team: 'NYJ' }], teams: [] },
    },
    [
      { key: 'player', label: 'QB', type: 'player' },
      { key: 'season', label: 'Season', type: 'season' },
      { key: 'week', label: 'Week', type: 'week' },
      { key: 'opponent', label: 'Opponent', type: 'team' },
      { key: 'interceptions', label: 'Interceptions', type: 'int' },
      { key: 'passing_yards', label: 'Passing yards', type: 'int', unit: 'yds' },
      { key: 'completion_pct', label: 'Completion', type: 'pct' },
    ],
    [{ player: 'Sample Quarterback', season: 2026, week: 9, opponent: 'NE', interceptions: 4, passing_yards: 212, completion_pct: 58.1 }],
  );
}

function ambiguous(question: string): QueryResponse {
  return {
    ...base(question),
    success: false,
    error: {
      code: 'ambiguous',
      message: 'Two players match "Josh Allen".',
      options: [`${question.replace(/josh allen/i, 'Josh Allen (QB, BUF)')}`, `${question.replace(/josh allen/i, 'Josh Allen (EDGE, JAX)')}`],
    },
  };
}

function noData(question: string): QueryResponse {
  return {
    ...base(question),
    success: false,
    error: { code: 'no_data', message: 'Play-by-play data starts in 1999.', options: [] },
    suggestions: ['Most rushing yards in a season since 1999'],
  };
}

function route(question: string): QueryResponse {
  const q = question.toLowerCase();
  if (q.includes('josh allen') && !q.includes('(')) return ambiguous(question);
  if (/19[0-8]\d/.test(q)) return noData(question);
  if (q.includes('last time') || q.includes('when was')) return lastTime(question);
  if (q.includes('week by week') || q.includes(' vs ') || q.includes('compare')) return trend(question);
  if (q.includes('offense') && q.includes('defense')) return quadrant(question);
  return ranking(question);
}

function json(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

export async function mockFetch(path: string, init: RequestInit): Promise<Response> {
  await delay(path === '/query' ? 900 : 100);

  if (path === '/status') return json({ connected: true, latestSeason: 2026, latestCompletedWeek: 13 });
  if (path === '/examples') {
    return json({
      examples: [
        'Most efficient QBs this season',
        'Purdy vs Burrow passing yards week by week',
        'Which teams are good on both offense and defense?',
        'When was the last time a QB threw 4 picks in a game?',
        'Josh Allen sacks in 2024',
        'Most rushing yards in 1985',
      ],
    });
  }
  if (path === '/query') {
    const body = JSON.parse(String(init.body ?? '{}')) as { question?: string };
    return json(route(body.question ?? ''));
  }
  if (path === '/auth/login' || path === '/auth/register') {
    const body = JSON.parse(String(init.body ?? '{}')) as { username?: string; email?: string };
    return json({ success: true, message: 'ok', token: 'mock-token', user: { id: 1, username: body.username, email: body.email ?? 'mock@example.com' } });
  }
  if (path === '/auth/profile') return json({ id: 1, username: 'mock-user', email: 'mock@example.com' });
  if (path === '/queries') return json({ success: true, queries: [], count: 0 });
  return json({ success: true, message: 'ok' });
}
