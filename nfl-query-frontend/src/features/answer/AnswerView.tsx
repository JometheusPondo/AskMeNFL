import { lazy, Suspense, useMemo } from 'react';

import type { Chip, QueryResponse } from '@/api/contract';
import { NUMERIC_TYPES } from '@/api/contract';
import { Card, CardHeader } from '@/components/ui/Card';
import { Skeleton } from '@/components/ui/Skeleton';
import { chooseChart, rankedColumn } from '@/features/chart/chooseChart';
import { ResultsTable } from '@/features/table/ResultsTable';
import { AnswerActions } from './AnswerActions';
import { EntityStrip } from './EntityStrip';
import { Interpretation } from './Interpretation';
import { StatTiles } from './StatTiles';
import { Suggestions } from './Suggestions';

// ECharts is most of the bundle, so it loads with the first chart instead of with the page.
const ChartCard = lazy(() => import('@/features/chart/ChartCard').then((m) => ({ default: m.ChartCard })));

interface AnswerViewProps {
  response: QueryResponse;
  onAsk: (question: string) => void;
  onAdjust: (chip: Chip) => void;
}

// Answer first, then how it was read, who it's about, the picture, and the full numbers.
export function AnswerView({ response, onAsk, onAdjust }: AnswerViewProps) {
  const { columns, rows, entities } = response;
  const chart = useMemo(() => chooseChart(columns, rows, response.chart), [columns, rows, response.chart]);
  const rankedKey = useMemo(
    () => rankedColumn(columns.filter((c) => NUMERIC_TYPES.has(c.type)), rows)?.key ?? null,
    [columns, rows],
  );
  // The in-cell bars follow the ranked column only when the table is a ranking (bar chart or no chart at all).
  const tableHighlight = chart?.kind === 'bar' ? chart.value.key : chart ? null : rankedKey;
  const singleRow = rows.length === 1 && columns.some((c) => NUMERIC_TYPES.has(c.type));

  const tableSubtitle = response.truncated
    ? `Showing the first ${rows.length.toLocaleString('en-US')} of ${response.row_count.toLocaleString('en-US')} rows`
    : undefined;

  return (
    <div className="space-y-4">
      {response.answer && <p className="text-lg leading-relaxed font-medium text-balance sm:text-xl">{response.answer}</p>}
      <Interpretation chips={response.interpretation} onAdjust={onAdjust} />
      <EntityStrip entities={entities} />

      {rows.length === 0 && (
        <Card className="p-5 text-sm text-muted">The question ran, but no rows matched. Try widening the seasons or filters.</Card>
      )}
      {singleRow && <StatTiles columns={columns} row={rows[0]!} />}
      {chart && (
        <Suspense fallback={<Skeleton className="h-72 w-full rounded-2xl" />}>
          <ChartCard chart={chart} rows={rows} teams={entities.teams} />
        </Suspense>
      )}
      {rows.length > 0 && !singleRow && (
        <Card className="overflow-hidden">
          <CardHeader title="All results" subtitle={tableSubtitle} />
          <div className="mt-3">
            <ResultsTable columns={columns} rows={rows} teams={entities.teams} initialSortKey={tableHighlight} />
          </div>
        </Card>
      )}

      <AnswerActions response={response} />
      <Suggestions suggestions={response.suggestions} onAsk={onAsk} />
    </div>
  );
}
