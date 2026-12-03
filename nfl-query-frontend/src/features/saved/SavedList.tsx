import { useState } from 'react';

import type { SavedQuery } from '@/api/endpoints';
import { Icon } from '@/components/ui/Icon';
import { useSavedQueries } from './useSavedQueries';

function SavedItem({ query, onAsk }: { query: SavedQuery; onAsk: (q: string) => void }) {
  const { rename, remove } = useSavedQueries();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(query.queryName ?? '');
  const [confirming, setConfirming] = useState(false);

  const commit = () => {
    const trimmed = name.trim();
    if (trimmed && trimmed !== query.queryName) rename.mutate({ query, name: trimmed });
    setEditing(false);
  };

  if (editing) {
    return (
      <li>
        <input
          autoFocus
          aria-label="Saved question name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          onBlur={commit}
          onKeyDown={(e) => {
            if (e.key === 'Enter') commit();
            if (e.key === 'Escape') setEditing(false);
          }}
          className="h-8 w-full rounded-md border border-accent bg-surface-2 px-2 text-sm focus:outline-none"
        />
      </li>
    );
  }

  return (
    <li className="group flex items-center gap-1">
      <button
        type="button"
        onClick={() => onAsk(query.queryContent)}
        title={query.queryContent}
        className="min-w-0 flex-1 truncate rounded-md px-2 py-1.5 text-left text-sm hover:bg-surface-2"
      >
        {query.queryName || query.queryContent}
      </button>
      {confirming ? (
        <span className="flex shrink-0 items-center gap-1 text-xs">
          <button type="button" onClick={() => remove.mutate(query.id)} className="font-medium text-danger">
            Delete
          </button>
          <button type="button" onClick={() => setConfirming(false)} className="text-muted">
            Keep
          </button>
        </span>
      ) : (
        <span className="flex shrink-0 opacity-100 sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
          <button type="button" onClick={() => setEditing(true)} aria-label="Rename" className="rounded p-1 text-muted hover:text-text">
            <Icon name="edit" size={14} />
          </button>
          <button type="button" onClick={() => setConfirming(true)} aria-label="Delete" className="rounded p-1 text-muted hover:text-danger">
            <Icon name="trash" size={14} />
          </button>
        </span>
      )}
    </li>
  );
}

export function SavedList({ onAsk }: { onAsk: (q: string) => void }) {
  const { list } = useSavedQueries();

  if (list.isPending) return <p className="px-2 text-sm text-muted">Loading…</p>;
  if (list.isError) return <p className="px-2 text-sm text-danger">Couldn't load saved questions.</p>;
  if (list.data.length === 0) return <p className="px-2 text-sm text-muted">Save an answer to find it here later.</p>;

  return (
    <ul className="space-y-0.5">
      {list.data.map((q) => (
        <SavedItem key={q.id} query={q} onAsk={onAsk} />
      ))}
    </ul>
  );
}
