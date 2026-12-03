import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import App from './App';
import type { QueryResponse } from './api/contract';
import { AuthProvider } from './features/auth/AuthContext';
import { ThemeProvider } from './hooks/useTheme';

vi.mock('./features/chart/ChartCard', () => ({
  ChartCard: ({ chart }: { chart: { kind: string } }) => <div data-testid="chart">{chart.kind}</div>,
}));

const ranking: QueryResponse = {
  contract_version: '1.0',
  success: true,
  question: 'Top passers 2026',
  answer: 'Passer A leads with 4,100 yards.',
  interpretation: [{ label: 'Season', value: '2026' }],
  columns: [
    { key: 'player', label: 'Player', type: 'player' },
    { key: 'team', label: 'Team', type: 'team' },
    { key: 'yards', label: 'Passing yards', type: 'int' },
  ],
  rows: [
    { player: 'Passer A', team: 'KC', yards: 4100 },
    { player: 'Passer B', team: 'BUF', yards: 3900 },
  ],
  row_count: 2,
  truncated: false,
  chart: null,
  entities: { players: [], teams: [] },
  suggestions: ['Now just the playoffs'],
  sql: 'SELECT 1',
  timing: { llm_ms: 1000, db_ms: 5, total_ms: 1005 },
  error: null,
};

const ambiguous: QueryResponse = {
  ...ranking,
  success: false,
  question: 'Josh Allen sacks',
  answer: null,
  columns: [],
  rows: [],
  row_count: 0,
  suggestions: [],
  error: { code: 'ambiguous', message: 'Two players match.', options: ['Josh Allen (QB, BUF) sacks', 'Josh Allen (EDGE, JAX) sacks'] },
};

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
}

let queryBodies: { question: string; context: { question: string }[] }[] = [];
let nextQuery: QueryResponse = ranking;

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <ThemeProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </ThemeProvider>
    </QueryClientProvider>,
  );
}

beforeEach(() => {
  queryBodies = [];
  nextQuery = ranking;
  window.history.replaceState(null, '', '/');
  vi.stubGlobal(
    'fetch',
    vi.fn(async (url: string, init?: RequestInit) => {
      if (url === '/api/status') return json({ connected: true, latestSeason: 2026, latestCompletedWeek: 13 });
      if (url === '/api/examples') return json({ examples: ['Top passers 2026'] });
      if (url === '/api/query') {
        const body = JSON.parse(String(init?.body));
        queryBodies.push(body);
        return json({ ...nextQuery, question: body.question });
      }
      return json({}, 404);
    }),
  );
});

afterEach(() => vi.unstubAllGlobals());

describe('App', () => {
  it('asks an example and shows the answer, chips, chart and table', async () => {
    const user = userEvent.setup();
    renderApp();

    const main = screen.getByRole('main');
    await user.click(await within(main).findByRole('button', { name: 'Top passers 2026' }));

    expect(await screen.findByText('Passer A leads with 4,100 yards.')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /Season\s*2026/ })).toBeInTheDocument();
    expect(await screen.findByTestId('chart')).toHaveTextContent('bar');
    expect(screen.getByRole('cell', { name: '4,100' })).toBeInTheDocument();
    expect(window.location.search).toBe('?q=Top+passers+2026');
  });

  it('sends earlier turns as context for a follow-up, and clears them on "New question"', async () => {
    const user = userEvent.setup();
    renderApp();

    const input = screen.getByLabelText('Ask a question about NFL stats');
    await user.type(input, 'Top passers 2026{Enter}');
    await screen.findByText('Passer A leads with 4,100 yards.');

    await user.type(input, 'now just the playoffs{Enter}');
    await waitFor(() => expect(queryBodies).toHaveLength(2));
    expect(queryBodies[1]!.context).toEqual([{ question: 'Top passers 2026', sql: 'SELECT 1' }]);

    await screen.findAllByText('Passer A leads with 4,100 yards.');
    await user.click(screen.getByRole('button', { name: 'New question' }));
    await user.type(input, 'fresh start{Enter}');
    await waitFor(() => expect(queryBodies).toHaveLength(3));
    expect(queryBodies[2]!.context).toEqual([]);
  });

  it('offers "did you mean" options for an ambiguous name and asks the chosen one', async () => {
    const user = userEvent.setup();
    nextQuery = ambiguous;
    renderApp();

    await user.type(screen.getByLabelText('Ask a question about NFL stats'), 'Josh Allen sacks{Enter}');
    expect(await screen.findByText('Which one did you mean?')).toBeInTheDocument();

    nextQuery = ranking;
    await user.click(screen.getByRole('button', { name: 'Josh Allen (EDGE, JAX) sacks' }));
    await waitFor(() => expect(queryBodies.at(-1)?.question).toBe('Josh Allen (EDGE, JAX) sacks'));
  });

  it('asks the question from a shared link on load', async () => {
    window.history.replaceState(null, '', '/?q=Top+passers+2026');
    renderApp();

    expect(await screen.findByText('Passer A leads with 4,100 yards.')).toBeInTheDocument();
    expect(queryBodies).toHaveLength(1);
  });
});
