import { describe, expect, it } from 'vitest';

import type { QueryResponse } from '@/api/contract';
import { ApiError } from '@/api/client';
import { contextFrom, MAX_CONTEXT_TURNS, type Turn } from './useConversation';

const response = (question: string, success = true): QueryResponse => ({
  contract_version: '1.0',
  success,
  question,
  interpretation: [],
  columns: [],
  rows: [],
  row_count: 0,
  truncated: false,
  entities: { players: [], teams: [] },
  suggestions: [],
  sql: `-- ${question}`,
  timing: { llm_ms: 0, db_ms: 0, total_ms: 0 },
});

describe('contextFrom', () => {
  it('sends only successful answers, oldest first, capped at the contract limit', () => {
    const turns: Turn[] = [
      ...Array.from({ length: 6 }, (_, i): Turn => ({ id: i, question: `q${i}`, status: 'answered', response: response(`q${i}`) })),
      { id: 10, question: 'bad', status: 'answered', response: response('bad', false) },
      { id: 11, question: 'err', status: 'failed', error: new ApiError('network', 'x') },
      { id: 12, question: 'pending', status: 'pending' },
    ];

    const context = contextFrom(turns);
    expect(context).toHaveLength(MAX_CONTEXT_TURNS);
    expect(context[0]).toEqual({ question: 'q1', sql: '-- q1' });
    expect(context.at(-1)?.question).toBe('q5');
  });
});
