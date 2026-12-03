import { useCallback, useEffect, useRef, useState } from 'react';

import type { Chip } from '@/api/contract';
import { Header } from '@/components/Header';
import { Dialog } from '@/components/ui/Dialog';
import { TurnView } from '@/features/answer/TurnView';
import { AskBar, type AskBarHandle } from '@/features/ask/AskBar';
import { useConversation } from '@/features/ask/useConversation';
import { useRecentQuestions } from '@/features/ask/useRecentQuestions';
import { AuthDialog } from '@/features/auth/AuthDialog';
import { useAuth } from '@/features/auth/AuthContext';
import { FALLBACK_EXAMPLES, Sidebar, useExamples } from '@/features/sidebar/Sidebar';
import { questionFromUrl, setQuestionInUrl } from '@/lib/shareLink';

function Welcome({ onAsk }: { onAsk: (q: string) => void }) {
  const examples = useExamples();
  const list = (examples.data?.length ? examples.data : FALLBACK_EXAMPLES).slice(0, 4);

  return (
    <div className="py-6 sm:py-12">
      <h1 className="text-3xl font-semibold tracking-tight text-balance sm:text-4xl">Ask anything about NFL stats.</h1>
      <p className="mt-3 max-w-2xl text-muted">
        Plain-English questions about players, teams and games from 1999 to today. You'll get the answer, a chart that fits it,
        and every number behind it.
      </p>
      <ul className="mt-8 grid gap-3 sm:grid-cols-2">
        {list.map((q) => (
          <li key={q}>
            <button
              type="button"
              onClick={() => onAsk(q)}
              className="h-full w-full rounded-xl border border-border bg-surface p-4 text-left text-sm shadow-sm hover:border-accent"
            >
              {q}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function App() {
  const { token, ready, logout } = useAuth();
  const { turns, pending, ask, retry, reset } = useConversation({ token, onUnauthorized: logout });
  const { recent, remember, clear } = useRecentQuestions();
  const [authOpen, setAuthOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const askBar = useRef<AskBarHandle>(null);
  const bottom = useRef<HTMLDivElement>(null);

  const askQuestion = useCallback(
    (question: string) => {
      setMenuOpen(false);
      remember(question);
      setQuestionInUrl(question);
      ask(question);
    },
    [ask, remember],
  );

  const startOver = useCallback(() => {
    reset();
    setQuestionInUrl(null);
  }, [reset]);

  const adjust = useCallback((chip: Chip) => askBar.current?.prefill(`Change ${chip.label.toLowerCase()} to `), []);

  // A shared link (?q=...) asks its question once the stored login has been checked.
  const askedFromUrl = useRef(false);
  useEffect(() => {
    if (!ready || askedFromUrl.current) return;
    askedFromUrl.current = true;
    const shared = questionFromUrl();
    // Reading the URL is a one-time sync with an external source, which is what an effect is for.
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (shared) askQuestion(shared);
  }, [ready, askQuestion]);

  const lastTurnId = turns.at(-1)?.id;
  useEffect(() => {
    if (lastTurnId !== undefined) bottom.current?.scrollIntoView?.({ behavior: 'smooth', block: 'end' });
  }, [lastTurnId]);

  const lastAnswered = [...turns].reverse().find((t) => t.status === 'answered' && t.response.success);
  const sidebar = <Sidebar recent={recent} onClearRecent={clear} onAsk={askQuestion} />;

  return (
    <div className="min-h-dvh">
      {import.meta.env.VITE_API_MOCK === '1' && (
        <p className="bg-warning px-4 py-1 text-center text-xs font-medium text-bg">Mock mode: answers are made-up sample data.</p>
      )}
      <Header onHome={startOver} onSignIn={() => setAuthOpen(true)} onOpenMenu={() => setMenuOpen(true)} />

      <div className="mx-auto flex max-w-7xl gap-8 px-4">
        <aside className="sticky top-14 hidden h-[calc(100dvh-3.5rem)] w-64 shrink-0 overflow-y-auto py-6 lg:block">{sidebar}</aside>

        <main className="min-w-0 flex-1 pb-40">
          {turns.length === 0 ? (
            <Welcome onAsk={askQuestion} />
          ) : (
            <div className="space-y-12 py-6">
              {turns.map((turn) => (
                <TurnView key={turn.id} turn={turn} onAsk={askQuestion} onAdjust={adjust} onRetry={retry} />
              ))}
            </div>
          )}
          <div ref={bottom} />
        </main>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-10 bg-gradient-to-t from-bg via-bg/95 to-transparent pt-6 pb-4">
        <div className="mx-auto max-w-7xl px-4 lg:pl-[calc(16rem+3rem)]">
          <AskBar ref={askBar} onAsk={askQuestion} onNewConversation={startOver} followUpTo={lastAnswered?.question ?? null} busy={pending} />
        </div>
      </div>

      <Dialog open={menuOpen} onClose={() => setMenuOpen(false)} title="Questions" placement="left">
        {sidebar}
      </Dialog>
      <AuthDialog open={authOpen} onClose={() => setAuthOpen(false)} />
    </div>
  );
}
