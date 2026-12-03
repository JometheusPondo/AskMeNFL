import type { ApiError } from '@/api/client';
import type { QueryError } from '@/api/contract';
import { Button } from '@/components/ui/Button';
import { Card } from '@/components/ui/Card';
import { Icon } from '@/components/ui/Icon';
import { Suggestions } from './Suggestions';

interface ErrorViewProps {
  error: QueryError | ApiError;
  suggestions?: string[];
  onAsk: (question: string) => void;
  onRetry: () => void;
}

const RETRYABLE = new Set(['provider', 'timeout', 'network', 'http', 'rate_limited']);

function isQueryError(error: QueryError | ApiError): error is QueryError {
  return 'code' in error && !(error instanceof Error);
}

function headline(code: string): string {
  switch (code) {
    case 'ambiguous':
      return 'Which one did you mean?';
    case 'no_data':
      return 'No data for that question';
    case 'invalid_sql':
      return "I couldn't build a correct query for that";
    case 'timeout':
      return 'That question took too long';
    case 'rate_limited':
      return 'Slow down a little';
    case 'bad_request':
      return "That question couldn't be read";
    case 'unauthorized':
      return 'Please sign in again';
    case 'contract':
      return 'This page is out of date';
    default:
      return 'Something went wrong';
  }
}

// One place for every failure: "did you mean" options for ambiguous names, retry for transient errors.
export function ErrorView({ error, suggestions = [], onAsk, onRetry }: ErrorViewProps) {
  const code = isQueryError(error) ? error.code : error.kind;
  const options = isQueryError(error) ? error.options : [];
  const retryAfter = !isQueryError(error) ? error.retryAfterSeconds : null;
  const ambiguous = code === 'ambiguous';

  return (
    <Card className="space-y-4 p-5" role="alert">
      <div className="flex gap-3">
        <span className={ambiguous ? 'text-accent' : 'text-warning'}>
          <Icon name={ambiguous ? 'sparkle' : 'alert'} size={20} />
        </span>
        <div>
          <h3 className="font-semibold">{headline(code)}</h3>
          <p className="mt-1 text-sm text-muted">
            {error.message}
            {retryAfter ? ` Try again in ${retryAfter} seconds.` : ''}
          </p>
        </div>
      </div>
      {options.length > 0 && (
        <ul className="flex flex-col gap-2 sm:flex-row sm:flex-wrap">
          {options.map((option) => (
            <li key={option}>
              <Button variant="secondary" size="sm" onClick={() => onAsk(option)} className="h-auto min-h-8 py-1.5 text-left">
                {option}
              </Button>
            </li>
          ))}
        </ul>
      )}
      {RETRYABLE.has(code) && (
        <Button size="sm" onClick={onRetry}>
          <Icon name="refresh" size={16} /> Try again
        </Button>
      )}
      <Suggestions suggestions={suggestions} onAsk={onAsk} title="Try instead" />
    </Card>
  );
}
