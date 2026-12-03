import { useState } from 'react';

import type { QueryResponse } from '@/api/contract';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { useSavedQueries } from '@/features/saved/useSavedQueries';
import { downloadCsv, slugify } from '@/lib/csv';
import { formatDuration } from '@/lib/format';
import { shareUrl } from '@/lib/shareLink';

type ShareState = 'idle' | 'copied' | 'failed';

export function AnswerActions({ response }: { response: QueryResponse }) {
  const { enabled: canSave, save } = useSavedQueries();
  const [showSql, setShowSql] = useState(false);
  const [share, setShare] = useState<ShareState>('idle');
  const [saved, setSaved] = useState(false);

  const copyLink = async () => {
    try {
      await navigator.clipboard.writeText(shareUrl(response.question));
      setShare('copied');
    } catch {
      setShare('failed');
    }
    window.setTimeout(() => setShare('idle'), 2000);
  };

  const saveQuestion = () =>
    save.mutate({ question: response.question, name: response.question.slice(0, 80) }, { onSuccess: () => setSaved(true) });

  const timing = [
    `${response.row_count.toLocaleString('en-US')} ${response.row_count === 1 ? 'row' : 'rows'}`,
    response.timing.total_ms > 0 ? `answered in ${formatDuration(response.timing.total_ms)}` : null,
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="mr-auto text-xs text-muted">{timing}</span>
        {response.sql && (
          <Button size="sm" variant="ghost" onClick={() => setShowSql((v) => !v)} aria-expanded={showSql}>
            <Icon name="code" size={16} /> {showSql ? 'Hide SQL' : 'How this was computed'}
          </Button>
        )}
        <Button size="sm" variant="ghost" onClick={copyLink}>
          <Icon name="link" size={16} /> {share === 'copied' ? 'Link copied' : share === 'failed' ? 'Copy failed' : 'Share'}
        </Button>
        {canSave && (
          <Button size="sm" variant="ghost" onClick={saveQuestion} disabled={save.isPending || saved}>
            <Icon name="bookmark" size={16} /> {saved ? 'Saved' : 'Save'}
          </Button>
        )}
        {response.rows.length > 0 && (
          <Button
            size="sm"
            variant="ghost"
            onClick={() => downloadCsv(`${slugify(response.question)}.csv`, response.columns, response.rows)}
          >
            <Icon name="download" size={16} /> CSV
          </Button>
        )}
      </div>
      {save.isError && <p className="text-xs text-danger">Couldn't save: {save.error.message}</p>}
      {showSql && response.sql && (
        <pre className="overflow-x-auto rounded-xl border border-border bg-surface-2 p-4 font-mono text-xs leading-relaxed">
          <code>{response.sql}</code>
        </pre>
      )}
    </div>
  );
}
