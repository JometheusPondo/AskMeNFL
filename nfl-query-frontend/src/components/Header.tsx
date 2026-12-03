import { useQuery } from '@tanstack/react-query';

import { getStatus } from '@/api/endpoints';
import { Button } from '@/components/ui/Button';
import { Icon } from '@/components/ui/Icon';
import { useAuth } from '@/features/auth/AuthContext';
import { useTheme } from '@/hooks/useTheme';
import { cn } from '@/lib/cn';

interface HeaderProps {
  onHome: () => void;
  onSignIn: () => void;
  onOpenMenu: () => void;
}

function DataStatus() {
  const status = useQuery({ queryKey: ['status'], queryFn: getStatus, refetchInterval: 5 * 60_000, retry: false });
  const connected = status.data?.connected ?? false;
  const season = status.data?.latestSeason;
  const week = status.data?.latestCompletedWeek;
  const coverage = season ? `Data through ${season}${week ? `, week ${week}` : ''}` : 'Data connected';
  const label = status.isPending ? 'Checking data…' : connected ? coverage : 'Data offline';

  return (
    <span className="hidden items-center gap-2 text-xs text-muted md:inline-flex" title={status.data?.error ?? undefined}>
      <span className={cn('h-2 w-2 rounded-full', status.isPending ? 'bg-muted' : connected ? 'bg-success' : 'bg-danger')} />
      {label}
    </span>
  );
}

export function Header({ onHome, onSignIn, onOpenMenu }: HeaderProps) {
  const { user, logout } = useAuth();
  const { theme, toggle } = useTheme();

  return (
    <header className="sticky top-0 z-20 border-b border-border bg-bg/85 backdrop-blur">
      <div className="mx-auto flex h-14 max-w-7xl items-center gap-3 px-4">
        <Button variant="ghost" size="icon" className="lg:hidden" onClick={onOpenMenu} aria-label="Open questions menu">
          <Icon name="menu" />
        </Button>
        <button type="button" onClick={onHome} className="flex items-center gap-2 font-semibold tracking-tight">
          <img src="/favicon.svg" alt="" className="h-7 w-7" />
          Ask Me NFL
        </button>
        <div className="ml-auto flex items-center gap-2">
          <DataStatus />
          <Button variant="ghost" size="icon" onClick={toggle} aria-label={theme === 'dark' ? 'Switch to light theme' : 'Switch to dark theme'}>
            <Icon name={theme === 'dark' ? 'sun' : 'moon'} />
          </Button>
          {user ? (
            <div className="flex items-center gap-2">
              <span className="hidden text-sm text-muted sm:inline">{user.username}</span>
              <Button size="sm" variant="ghost" onClick={logout}>
                Sign out
              </Button>
            </div>
          ) : (
            <Button size="sm" onClick={onSignIn}>
              <Icon name="user" size={16} /> Sign in
            </Button>
          )}
        </div>
      </div>
    </header>
  );
}
