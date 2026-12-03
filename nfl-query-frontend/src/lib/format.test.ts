import { describe, expect, it } from 'vitest';

import type { Column } from '@/api/contract';
import { columnHeader, formatCell } from './format';

const col = (type: Column['type'], extra: Partial<Column> = {}): Column => ({ key: 'k', label: 'Label', type, ...extra });

describe('formatCell', () => {
  it('never adds thousands separators to seasons or weeks', () => {
    expect(formatCell(2026, col('season'))).toBe('2026');
    expect(formatCell(12, col('week'))).toBe('12');
  });

  it('groups integers and rounds floats to the column decimals', () => {
    expect(formatCell(5123, col('int'))).toBe('5,123');
    expect(formatCell(0.18456, col('float', { decimals: 3 }))).toBe('0.185');
    expect(formatCell(1.5, col('float'))).toBe('1.50');
  });

  it('treats pct as 0–100', () => {
    expect(formatCell(64.25, col('pct'))).toBe('64.3%');
  });

  it('shows a dash for empty cells and Yes/No for booleans', () => {
    expect(formatCell(null, col('int'))).toBe('—');
    expect(formatCell('', col('text'))).toBe('—');
    expect(formatCell(true, col('text'))).toBe('Yes');
  });

  it('formats dates in UTC so the day never shifts', () => {
    expect(formatCell('2026-09-10', col('date'))).toBe('Sep 10, 2026');
  });

  it('falls back to the raw value when a number column holds text', () => {
    expect(formatCell('N/A', col('int'))).toBe('N/A');
  });
});

describe('columnHeader', () => {
  it('adds the unit except for percentages', () => {
    expect(columnHeader(col('int', { unit: 'yds' }))).toBe('Label (yds)');
    expect(columnHeader(col('pct', { unit: '%' }))).toBe('Label');
  });
});
