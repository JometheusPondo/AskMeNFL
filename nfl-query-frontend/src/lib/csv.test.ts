import { describe, expect, it } from 'vitest';

import type { Column } from '@/api/contract';
import { slugify, toCsv } from './csv';

const columns: Column[] = [
  { key: 'name', label: 'Name', type: 'text' },
  { key: 'yards', label: 'Yards', type: 'int' },
];

describe('toCsv', () => {
  it('quotes commas, quotes and newlines per RFC 4180', () => {
    const csv = toCsv(columns, [{ name: 'Smith, "Big" Joe\nJr', yards: 1200 }]);
    expect(csv).toBe('Name,Yards\r\n"Smith, ""Big"" Joe\nJr",1200');
  });

  it('keeps raw numbers without display formatting', () => {
    expect(toCsv(columns, [{ name: 'A', yards: 12345 }])).toBe('Name,Yards\r\nA,12345');
  });

  it('neutralises spreadsheet formulas in text cells but not negative numbers', () => {
    const csv = toCsv(columns, [{ name: '=HYPERLINK("x")', yards: -3 }]);
    expect(csv).toBe(`Name,Yards\r\n"'=HYPERLINK(""x"")",-3`);
  });

  it('writes empty fields for nulls and missing keys', () => {
    expect(toCsv(columns, [{ name: null }])).toBe('Name,Yards\r\n,');
  });
});

describe('slugify', () => {
  it('makes a safe filename', () => {
    expect(slugify('Top 5 QBs: 2026!')).toBe('top-5-qbs-2026');
    expect(slugify('???')).toBe('results');
  });
});
