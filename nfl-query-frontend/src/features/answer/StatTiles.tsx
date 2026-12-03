import { LABEL_TYPES, NUMERIC_TYPES, TIME_TYPES, type Column, type Row } from '@/api/contract';
import { Card } from '@/components/ui/Card';
import { columnHeader, formatCell } from '@/lib/format';

// A one-row answer (a single game, a career total) reads better as a box score than as a one-line table.
export function StatTiles({ columns, row }: { columns: Column[]; row: Row }) {
  const context = columns.filter((c) => LABEL_TYPES.has(c.type) || TIME_TYPES.has(c.type));
  const stats = columns.filter((c) => NUMERIC_TYPES.has(c.type));

  return (
    <Card className="p-4 sm:p-5">
      {context.length > 0 && (
        <p className="mb-4 text-sm text-muted">
          {context.map((c) => (
            <span key={c.key} className="mr-4 inline-block">
              {c.label}: <span className="font-medium text-text">{formatCell(row[c.key] ?? null, c)}</span>
            </span>
          ))}
        </p>
      )}
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
        {stats.map((c) => (
          <div key={c.key} className="rounded-xl bg-surface-2 px-3 py-2.5">
            <dt className="truncate text-xs text-muted">{columnHeader(c)}</dt>
            <dd className="mt-1 text-2xl font-semibold tabular-nums">{formatCell(row[c.key] ?? null, c)}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
