const PARAM = 'q';

export function questionFromUrl(): string | null {
  const value = new URLSearchParams(window.location.search).get(PARAM);
  return value && value.trim() ? value.trim() : null;
}

// Keeps the address bar pointing at the current question so it can be copied and shared.
export function setQuestionInUrl(question: string | null): void {
  const url = new URL(window.location.href);
  if (question) url.searchParams.set(PARAM, question);
  else url.searchParams.delete(PARAM);
  window.history.replaceState(null, '', url);
}

export function shareUrl(question: string): string {
  const url = new URL(window.location.origin + window.location.pathname);
  url.searchParams.set(PARAM, question);
  return url.toString();
}
