import { useState, type FormEvent } from 'react';

import { Button } from '@/components/ui/Button';
import { Dialog } from '@/components/ui/Dialog';
import { useAuth } from './AuthContext';

type Mode = 'login' | 'register';

interface AuthDialogProps {
  open: boolean;
  onClose: () => void;
}

const inputClass =
  'mt-1 h-10 w-full rounded-lg border border-border bg-surface-2 px-3 text-sm text-text focus:border-accent focus:outline-none';

export function AuthDialog({ open, onClose }: AuthDialogProps) {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<Mode>('login');
  const [username, setUsername] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const close = () => {
    setPassword('');
    setError(null);
    onClose();
  };

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      if (mode === 'login') await login(username, password);
      else await register(username, email, password);
      close();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Something went wrong.');
    } finally {
      setBusy(false);
    }
  };

  const switchMode = () => {
    setMode((m) => (m === 'login' ? 'register' : 'login'));
    setError(null);
  };

  return (
    <Dialog open={open} onClose={close} title={mode === 'login' ? 'Sign in' : 'Create an account'}>
      <p className="mb-4 text-sm text-muted">Signing in lets you save questions and ask more of them per hour.</p>
      <form onSubmit={submit} className="space-y-3">
        <label className="block text-sm font-medium">
          Username
          <input
            className={inputClass}
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            autoComplete="username"
            minLength={3}
            maxLength={50}
            required
          />
        </label>
        {mode === 'register' && (
          <label className="block text-sm font-medium">
            Email
            <input className={inputClass} type="email" value={email} onChange={(e) => setEmail(e.target.value)} autoComplete="email" required />
          </label>
        )}
        <label className="block text-sm font-medium">
          Password
          <input
            className={inputClass}
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
            minLength={mode === 'register' ? 8 : undefined}
            required
          />
        </label>
        {error && (
          <p role="alert" className="text-sm text-danger">
            {error}
          </p>
        )}
        <Button type="submit" variant="primary" disabled={busy} className="w-full justify-center">
          {busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}
        </Button>
      </form>
      <p className="mt-4 text-center text-sm text-muted">
        {mode === 'login' ? 'New here?' : 'Already have an account?'}{' '}
        <button type="button" onClick={switchMode} className="font-medium text-accent hover:underline">
          {mode === 'login' ? 'Create an account' : 'Sign in'}
        </button>
      </p>
    </Dialog>
  );
}
