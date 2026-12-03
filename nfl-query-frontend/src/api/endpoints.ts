import { ApiError, request } from './client';

export interface DatabaseStatus {
  connected: boolean;
  latestSeason?: number | null;
  latestCompletedWeek?: number | null;
  error?: string | null;
}

export interface User {
  id: number;
  username: string;
  email: string;
  createdAt?: string;
  updatedAt?: string;
}

export interface AuthResponse {
  success: boolean;
  message: string;
  token?: string | null;
  user?: User | null;
}

export interface SavedQuery {
  id: number;
  userID: number;
  queryContent: string;
  queryName: string | null;
  createdAt: string;
}

interface SavedQueriesList {
  success: boolean;
  queries: SavedQuery[];
  count: number;
}

interface MutationResult {
  success: boolean;
  message: string;
}

// The auth and saved-query routes answer 200 with success=false on failure; surface that as an error.
async function ensureSuccess<T extends { success: boolean; message?: string }>(pending: Promise<T>): Promise<T> {
  const result = await pending;
  if (!result.success) throw new ApiError('http', result.message || 'Request failed.');
  return result;
}

export const getStatus = () => request<DatabaseStatus>('/status');

export const getExamples = () => request<{ examples: string[] }>('/examples').then((r) => r.examples);

export const login = (username: string, password: string) =>
  ensureSuccess(request<AuthResponse>('/auth/login', { method: 'POST', body: { username, password } }));

export const register = (username: string, email: string, password: string) =>
  ensureSuccess(request<AuthResponse>('/auth/register', { method: 'POST', body: { username, email, password } }));

export const getProfile = (token: string) => request<User>('/auth/profile', { token });

export const listSavedQueries = (token: string) =>
  ensureSuccess(request<SavedQueriesList>('/queries', { token })).then((r) => r.queries);

export const saveQuery = (token: string, queryText: string, queryName: string) =>
  ensureSuccess(request<MutationResult>('/queries/save', { method: 'POST', token, body: { queryText, queryName } }));

export const renameSavedQuery = (token: string, query: SavedQuery, queryName: string) =>
  ensureSuccess(
    request<MutationResult>(`/queries/${query.id}`, {
      method: 'PUT',
      token,
      body: { queryText: query.queryContent, queryName },
    }),
  );

export const deleteSavedQuery = (token: string, id: number) =>
  ensureSuccess(request<MutationResult>(`/queries/${id}`, { method: 'DELETE', token }));
