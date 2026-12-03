import { useCallback, useState } from 'react';

const STORAGE_KEY = 'recent-questions';
const MAX_RECENT = 15;

function read(): string[] {
  try {
    const parsed: unknown = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '[]');
    return Array.isArray(parsed) ? parsed.filter((q): q is string => typeof q === 'string').slice(0, MAX_RECENT) : [];
  } catch {
    return [];
  }
}

// This browser's recent questions, newest first. Purely a convenience; losing it loses nothing important.
export function useRecentQuestions() {
  const [recent, setRecent] = useState<string[]>(read);

  const remember = useCallback((question: string) => {
    setRecent((current) => {
      const next = [question, ...current.filter((q) => q.toLowerCase() !== question.toLowerCase())].slice(0, MAX_RECENT);
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // Storage blocked: keep the list in memory only.
      }
      return next;
    });
  }, []);

  const clear = useCallback(() => {
    setRecent([]);
    try {
      localStorage.removeItem(STORAGE_KEY);
    } catch {
      // Nothing to clear.
    }
  }, []);

  return { recent, remember, clear };
}
