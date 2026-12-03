import { Icon } from '@/components/ui/Icon';

export function Suggestions({ suggestions, onAsk, title = 'Ask next' }: { suggestions: string[]; onAsk: (q: string) => void; title?: string }) {
  if (suggestions.length === 0) return null;

  return (
    <div>
      <p className="mb-2 text-xs font-medium tracking-wide text-muted uppercase">{title}</p>
      <ul className="flex flex-wrap gap-2">
        {suggestions.map((s) => (
          <li key={s}>
            <button
              type="button"
              onClick={() => onAsk(s)}
              className="inline-flex items-center gap-1.5 rounded-full border border-border bg-surface px-3 py-1.5 text-left text-sm hover:border-accent hover:text-accent"
            >
              <Icon name="sparkle" size={14} />
              {s}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
