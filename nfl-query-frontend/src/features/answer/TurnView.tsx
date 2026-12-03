import type { Chip } from '@/api/contract';
import { Skeleton } from '@/components/ui/Skeleton';
import type { Turn } from '@/features/ask/useConversation';
import { AnswerView } from './AnswerView';
import { ErrorView } from './ErrorView';
import { useElapsedSeconds } from './useElapsedSeconds';

interface TurnViewProps {
  turn: Turn;
  onAsk: (question: string) => void;
  onAdjust: (chip: Chip) => void;
  onRetry: (id: number) => void;
}

function Pending() {
  const seconds = useElapsedSeconds();
  return (
    <div className="space-y-3" aria-busy="true" aria-live="polite">
      <p className="text-sm text-muted">Reading the question and querying the stats… {seconds > 2 && `${seconds}s`}</p>
      <Skeleton className="h-6 w-3/4" />
      <Skeleton className="h-4 w-1/2" />
      <Skeleton className="h-64 w-full rounded-2xl" />
    </div>
  );
}

export function TurnView({ turn, onAsk, onAdjust, onRetry }: TurnViewProps) {
  return (
    <article className="space-y-4" aria-label={turn.question}>
      <h2 className="text-sm font-semibold text-muted">
        <span className="sr-only">Question: </span>
        {turn.question}
      </h2>
      {turn.status === 'pending' && <Pending />}
      {turn.status === 'failed' && <ErrorView error={turn.error} onAsk={onAsk} onRetry={() => onRetry(turn.id)} />}
      {turn.status === 'answered' &&
        (turn.response.success ? (
          <AnswerView response={turn.response} onAsk={onAsk} onAdjust={onAdjust} />
        ) : (
          <ErrorView
            error={turn.response.error ?? { code: 'provider', message: 'The question failed without a reason.', options: [] }}
            suggestions={turn.response.suggestions}
            onAsk={onAsk}
            onRetry={() => onRetry(turn.id)}
          />
        ))}
    </article>
  );
}
