import { useMemo, useState } from 'react';
import {
  flexRender,
  getCoreRowModel,
  getSortedRowModel,
  useReactTable,
  type ColumnDef,
  type SortingState,
} from '@tanstack/react-table';

import { NUMERIC_TYPES, TIME_TYPES, type Column, type Row, type TeamEntity } from '@/api/contract';
import { useSurfaceColor } from '@/hooks/useTheme';
import { visibleColor } from '@/lib/color';
import { cn } from '@/lib/cn';
import { columnHeader, formatCell, toNumber } from '@/lib/format';
import { lookupTeam } from '@/lib/teams';

const PAGE = 100;

interface ResultsTableProps {
  columns: Column[];
  rows: Row[];
  teams: TeamEntity[];
  initialSortKey?: string | null;
}

function isRightAligned(column: Column): boolean {
  return NUMERIC_TYPES.has(column.type) || TIME_TYPES.has(column.type);
}

function compareCells(a: Row[string], b: Row[string]): number {
  const na = toNumber(a ?? null);
  const nb = toNumber(b ?? null);
  if (na !== null && nb !== null) return na - nb;
  if (a === null || a === undefined) return 1;
  if (b === null || b === undefined) return -1;
  return String(a).localeCompare(String(b));
}

function extent(rows: Row[], key: string): [number, number] {
  const values = rows.map((r) => toNumber(r[key] ?? null)).filter((v): v is number => v !== null);
  return values.length ? [Math.min(0, ...values), Math.max(0, ...values)] : [0, 0];
}

// Sortable, sticky-header table. The sorted numeric column gets an in-cell bar so the ranking reads at a glance.
export function ResultsTable({ columns, rows, teams, initialSortKey }: ResultsTableProps) {
  const [sorting, setSorting] = useState<SortingState>([]);
  const [limit, setLimit] = useState(PAGE);
  const surface = useSurfaceColor();

  const sortedKey = sorting[0]?.id ?? initialSortKey ?? null;
  const barColumn = columns.find((c) => c.key === sortedKey && NUMERIC_TYPES.has(c.type)) ?? null;
  const [low, high] = useMemo(() => (barColumn ? extent(rows, barColumn.key) : [0, 0]), [barColumn, rows]);

  const defs = useMemo<ColumnDef<Row>[]>(
    () =>
      columns.map((column) => ({
        id: column.key,
        accessorFn: (row) => row[column.key] ?? null,
        header: columnHeader(column),
        sortingFn: (a, b, id) => compareCells(a.getValue(id), b.getValue(id)),
        sortDescFirst: NUMERIC_TYPES.has(column.type),
        meta: column,
      })),
    [columns],
  );

  // This app doesn't use the React Compiler, so TanStack's unmemoizable API is fine here.
  // eslint-disable-next-line react-hooks/incompatible-library
  const table = useReactTable({
    data: rows,
    columns: defs,
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
  });

  const visibleRows = table.getRowModel().rows.slice(0, limit);

  const renderCell = (column: Column, value: Row[string]) => {
    const text = formatCell(value ?? null, column);

    if (column.type === 'team') {
      const team = lookupTeam(typeof value === 'string' ? value : null, teams);
      return (
        <span className="inline-flex items-center gap-2">
          {team && <span className="h-2.5 w-2.5 rounded-full" style={{ background: visibleColor(team.color, team.color2, surface) }} aria-hidden="true" />}
          {text}
        </span>
      );
    }

    if (barColumn && column.key === barColumn.key && high !== low) {
      const n = toNumber(value ?? null) ?? 0;
      const width = (Math.abs(n) / Math.max(Math.abs(high), Math.abs(low))) * 100;
      return (
        <span className="relative inline-flex w-full min-w-24 justify-end">
          <span
            className="absolute inset-y-0.5 right-0 rounded-sm bg-accent/15"
            style={{ width: `${width}%` }}
            aria-hidden="true"
          />
          <span className="relative">{text}</span>
        </span>
      );
    }

    return text;
  };

  return (
    <div>
      <div className="max-h-[32rem] overflow-auto">
        <table className="w-full border-collapse text-sm">
          <thead className="sticky top-0 z-10 bg-surface-2">
            {table.getHeaderGroups().map((group) => (
              <tr key={group.id}>
                {group.headers.map((header) => {
                  const column = header.column.columnDef.meta as Column;
                  const direction = header.column.getIsSorted();
                  return (
                    <th
                      key={header.id}
                      scope="col"
                      aria-sort={direction === 'asc' ? 'ascending' : direction === 'desc' ? 'descending' : 'none'}
                      className={cn(
                        'border-b border-border px-3 py-2 text-xs font-semibold whitespace-nowrap text-muted',
                        isRightAligned(column) ? 'text-right' : 'text-left',
                      )}
                    >
                      <button
                        type="button"
                        onClick={header.column.getToggleSortingHandler()}
                        className="inline-flex items-center gap-1 hover:text-text"
                      >
                        {flexRender(header.column.columnDef.header, header.getContext())}
                        <span aria-hidden="true" className="w-3">
                          {direction === 'asc' ? '▲' : direction === 'desc' ? '▼' : ''}
                        </span>
                      </button>
                    </th>
                  );
                })}
              </tr>
            ))}
          </thead>
          <tbody>
            {visibleRows.map((row) => (
              <tr key={row.id} className="border-b border-border/60 last:border-0 hover:bg-surface-2/60">
                {row.getVisibleCells().map((cell) => {
                  const column = cell.column.columnDef.meta as Column;
                  return (
                    <td
                      key={cell.id}
                      className={cn(
                        'px-3 py-2 whitespace-nowrap',
                        isRightAligned(column) ? 'text-right tabular-nums' : 'text-left',
                        column.type === 'player' && 'font-medium',
                      )}
                    >
                      {renderCell(column, cell.getValue() as Row[string])}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {rows.length > limit && (
        <div className="border-t border-border px-4 py-2 text-center">
          <button type="button" onClick={() => setLimit(rows.length)} className="text-sm font-medium text-accent hover:underline">
            Show all {rows.length.toLocaleString('en-US')} rows
          </button>
        </div>
      )}
    </div>
  );
}
