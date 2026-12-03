import type { ReactNode } from 'react';
import { useQuery } from '@tanstack/react-query';

import { getExamples } from '@/api/endpoints';
import { Icon, type IconName } from '@/components/ui/Icon';
import { useAuth } from '@/features/auth/AuthContext';
import { SavedList } from '@/features/saved/SavedList';

export const FALLBACK_EXAMPLES = [
  'Top 10 QBs by EPA per dropback this season',
  'Compare Josh Allen and Lamar Jackson passing stats since 2022',
  'When was the last time a QB threw 4 interceptions in a game?',
  'Which teams have the best offense and defense EPA this season?',
];

function Section({ title, icon, action, children }: { title: string; icon: IconName; action?: ReactNode; children: ReactNode }) {
  return (
    <section>
      <div className="mb-1 flex items-center gap-2 px-2 text-xs font-semibold tracking-wide text-muted uppercase">
        <Icon name={icon} size={14} />
        {title}
        {action && <span className="ml-auto normal-case">{action}</span>}
      </div>
      {children}
    </section>
  );
}

function QuestionList({ questions, onAsk }: { questions: string[]; onAsk: (q: string) => void }) {
  return (
    <ul className="space-y-0.5">
      {questions.map((q) => (
        <li key={q}>
          <button type="button" onClick={() => onAsk(q)} className="w-full rounded-md px-2 py-1.5 text-left text-sm hover:bg-surface-2">
            {q}
          </button>
        </li>
      ))}
    </ul>
  );
}

interface SidebarProps {
  recent: string[];
  onClearRecent: () => void;
  onAsk: (q: string) => void;
}

export function useExamples() {
  return useQuery({ queryKey: ['examples'], queryFn: getExamples, staleTime: Infinity, retry: false });
}

export function Sidebar({ recent, onClearRecent, onAsk }: SidebarProps) {
  const { user } = useAuth();
  const examples = useExamples();
  const exampleList = examples.data?.length ? examples.data : FALLBACK_EXAMPLES;

  return (
    <nav aria-label="Questions" className="space-y-6">
      {user && (
        <Section title="Saved" icon="bookmark">
          <SavedList onAsk={onAsk} />
        </Section>
      )}
      {recent.length > 0 && (
        <Section
          title="Recent"
          icon="history"
          action={
            <button type="button" onClick={onClearRecent} className="text-xs text-muted hover:text-text">
              Clear
            </button>
          }
        >
          <QuestionList questions={recent.slice(0, 8)} onAsk={onAsk} />
        </Section>
      )}
      <Section title="Examples" icon="sparkle">
        <QuestionList questions={exampleList} onAsk={onAsk} />
      </Section>
    </nav>
  );
}
