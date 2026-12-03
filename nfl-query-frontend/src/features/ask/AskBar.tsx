import { forwardRef, useImperativeHandle, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';

import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';

const MAX_LENGTH = 500;

export interface AskBarHandle {
  prefill: (text: string) => void;
}

interface AskBarProps {
  onAsk: (question: string) => void;
  onNewConversation: () => void;
  followUpTo: string | null;
  busy: boolean;
}

// The question box. While a conversation is open, a new question is sent as a follow-up to the earlier ones.
export const AskBar = forwardRef<AskBarHandle, AskBarProps>(function AskBar({ onAsk, onNewConversation, followUpTo, busy }, ref) {
  const [text, setText] = useState('');
  const input = useRef<HTMLTextAreaElement>(null);

  useImperativeHandle(ref, () => ({
    prefill: (value: string) => {
      setText(value);
      requestAnimationFrame(() => {
        const element = input.current;
        if (!element) return;
        element.focus();
        element.setSelectionRange(value.length, value.length);
      });
    },
  }));

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const question = text.trim();
    if (!question || busy) return;
    onAsk(question);
    setText('');
  };

  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === 'Enter' && !event.shiftKey) {
      event.preventDefault();
      submit();
    }
  };

  return (
    <form onSubmit={submit} className="rounded-2xl border border-border bg-surface p-2 shadow-sm focus-within:border-accent">
      {followUpTo && (
        <div className="flex items-center gap-2 px-2 pt-1 pb-2 text-xs text-muted">
          <span className="truncate">
            Following up on <span className="font-medium text-text">“{followUpTo}”</span>
          </span>
          <button type="button" onClick={onNewConversation} className="ml-auto shrink-0 font-medium text-accent hover:underline">
            New question
          </button>
        </div>
      )}
      <div className="flex items-end gap-2">
        <label htmlFor="ask-input" className="sr-only">
          Ask a question about NFL stats
        </label>
        <textarea
          id="ask-input"
          ref={input}
          rows={1}
          value={text}
          maxLength={MAX_LENGTH}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={onKeyDown}
          placeholder={followUpTo ? 'Ask a follow-up, e.g. "now just the playoffs"' : 'Ask anything, e.g. "Most efficient QBs this season"'}
          className="field-sizing-content max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2 py-2 text-base text-text placeholder:text-muted focus:outline-none"
        />
        <Button type="submit" variant="primary" disabled={busy || !text.trim()} aria-label="Ask">
          <Icon name="search" size={16} />
          <span className="hidden sm:inline">Ask</span>
        </Button>
      </div>
    </form>
  );
});
