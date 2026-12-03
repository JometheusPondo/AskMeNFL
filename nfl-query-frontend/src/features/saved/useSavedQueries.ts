import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import * as api from '@/api/endpoints';
import type { SavedQuery } from '@/api/endpoints';
import { useAuth } from '@/features/auth/AuthContext';

const key = (token: string | null) => ['saved-queries', token] as const;

// Saved questions for the signed-in user; every change refetches the list so the server stays the source of truth.
export function useSavedQueries() {
  const { token } = useAuth();
  const client = useQueryClient();
  const invalidate = () => client.invalidateQueries({ queryKey: key(token) });

  const list = useQuery({
    queryKey: key(token),
    queryFn: () => api.listSavedQueries(token!),
    enabled: Boolean(token),
  });

  const save = useMutation({
    mutationFn: ({ question, name }: { question: string; name: string }) => api.saveQuery(token!, question, name),
    onSuccess: invalidate,
  });

  const rename = useMutation({
    mutationFn: ({ query, name }: { query: SavedQuery; name: string }) => api.renameSavedQuery(token!, query, name),
    onSuccess: invalidate,
  });

  const remove = useMutation({
    mutationFn: (id: number) => api.deleteSavedQuery(token!, id),
    onSuccess: invalidate,
  });

  return { list, save, rename, remove, enabled: Boolean(token) };
}
