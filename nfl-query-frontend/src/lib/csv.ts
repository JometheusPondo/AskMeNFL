import type { Cell, Column, Row } from '@/api/contract';

// Leading characters that spreadsheet apps execute as formulas.
const FORMULA_PREFIX = /^[=+\-@\t\r]/;

function escapeField(value: Cell): string {
  if (value === null || value === undefined) return '';

  let text = String(value);
  if (typeof value === 'string' && FORMULA_PREFIX.test(text)) text = `'${text}`;

  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

// RFC 4180 CSV with raw values (no display formatting) so the numbers stay usable in a spreadsheet.
export function toCsv(columns: Column[], rows: Row[]): string {
  const header = columns.map((c) => escapeField(c.label)).join(',');
  const body = rows.map((row) => columns.map((c) => escapeField(row[c.key] ?? null)).join(','));
  return [header, ...body].join('\r\n');
}

export function downloadCsv(filename: string, columns: Column[], rows: Row[]): void {
  const blob = new Blob(['﻿', toCsv(columns, rows)], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

export function slugify(text: string): string {
  return (
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 60) || 'results'
  );
}
