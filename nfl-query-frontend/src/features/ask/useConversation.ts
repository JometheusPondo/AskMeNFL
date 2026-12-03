import { useCallback, useRef, useState } from 'react';

import { ApiError, postQuery } from '@/api/client';
import type { PriorTurn, QueryResponse } from '@/api/contract';

export const MAX_CONTEXT_TURNS = 5;

export type Turn =
  | { id: number; question: string; status: 'pending' }
  | { id: number; question: string; status: 'answered'; response: QueryResponse }
  | { id: number; question: string; status: 'failed'; error: ApiError };

interface Options {
  token: string | null;
  onUnauthorized: () => void;
}

function toApiError(error: unknown): ApiError {
  if (error instanceof ApiError) return error;
  return new ApiError('network', error instanceof Error ? error.message : 'Something went wrong.');
}

// Earlier successful turns, oldest first, so the engine can resolve follow-ups like "now just 2023".
export function contextFrom(turns: Turn[]): PriorTurn[] {
  return turns
    .filter((t): t is Extract<Turn, { status: 'answered' }> => t.status === 'answered' && t.response.success)
    .slice(-MAX_CONTEXT_TURNS)
    .map((t) => ({ question: t.question, sql: t.response.sql ?? null }));
}

// Owns the list of question/answer turns. Each new question is a follow-up to the earlier ones until reset().
export function useConversation({ token, onUnauthorized }: Options) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const nextId = useRef(1);
  const inFlight = useRef<AbortController | null>(null);

  const settle = useCallback((id: number, update: Turn) => {
    setTurns((current) => current.map((t) => (t.id === id ? update : t)));
  }, []);

  const run = useCallback(
    async (id: number, question: string, context: PriorTurn[]) => {
      inFlight.current?.abort();
      const controller = new AbortController();
      inFlight.current = controller;

      const send = (bearer: string | null) =>
        postQuery({ question, include_sql: true, context }, bearer, controller.signal);

      try {
        let response: QueryResponse;
        try {
          response = await send(token);
        } catch (error) {
          // A stale login is cleared and the question retried anonymously rather than failing outright.
          if (!(error instanceof ApiError && error.kind === 'unauthorized' && token)) throw error;
          onUnauthorized();
          response = await send(null);
        }
        settle(id, { id, question, status: 'answered', response });
      } catch (error) {
        if (error instanceof DOMException && error.name === 'AbortError') return;
        settle(id, { id, question, status: 'failed', error: toApiError(error) });
      } finally {
        if (inFlight.current === controller) inFlight.current = null;
      }
    },
    [token, onUnauthorized, settle],
  );

  const ask = useCallback(
    (question: string) => {
      const trimmed = question.trim();
      if (!trimmed) return;

      const id = nextId.current++;
      const context = contextFrom(turns);
      setTurns((current) => [...current.filter((t) => t.status !== 'pending'), { id, question: trimmed, status: 'pending' }]);
      void run(id, trimmed, context);
    },
    [turns, run],
  );

  const retry = useCallback(
    (id: number) => {
      const index = turns.findIndex((t) => t.id === id);
      const turn = turns[index];
      if (!turn) return;

      settle(id, { id, question: turn.question, status: 'pending' });
      void run(id, turn.question, contextFrom(turns.slice(0, index)));
    },
    [turns, run, settle],
  );

  const reset = useCallback(() => {
    inFlight.current?.abort();
    inFlight.current = null;
    setTurns([]);
  }, []);

  const pending = turns.some((t) => t.status === 'pending');

  return { turns, pending, ask, retry, reset };
}
