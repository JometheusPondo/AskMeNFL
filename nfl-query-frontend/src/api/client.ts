import { SUPPORTED_CONTRACT_MAJOR, type QueryRequest, type QueryResponse } from './contract';

const API_BASE = '/api';
const USE_MOCK = import.meta.env.VITE_API_MOCK === '1';

export type ApiErrorKind = 'unauthorized' | 'rate_limited' | 'http' | 'network' | 'contract';

// One error type for every failed request, so callers branch on `kind` instead of parsing messages.
export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly retryAfterSeconds: number | null;
  readonly body: unknown;

  constructor(
    kind: ApiErrorKind,
    message: string,
    options: { status?: number | null; retryAfterSeconds?: number | null; body?: unknown } = {},
  ) {
    super(message);
    this.name = 'ApiError';
    this.kind = kind;
    this.status = options.status ?? null;
    this.retryAfterSeconds = options.retryAfterSeconds ?? null;
    this.body = options.body ?? null;
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
  body?: unknown;
  token?: string | null;
  signal?: AbortSignal;
}

async function send(path: string, init: RequestInit): Promise<Response> {
  if (USE_MOCK) {
    const { mockFetch } = await import('./mock');
    return mockFetch(path, init);
  }
  return fetch(`${API_BASE}${path}`, init);
}

async function readJson(response: Response): Promise<unknown> {
  const text = await response.text();
  if (!text) return null;
  try {
    return JSON.parse(text);
  } catch {
    return text;
  }
}

function detailOf(body: unknown, fallback: string): string {
  if (body && typeof body === 'object') {
    const record = body as Record<string, unknown>;
    if (typeof record.detail === 'string') return record.detail;
    if (typeof record.message === 'string') return record.message;
  }
  return fallback;
}

// Sends a JSON request and maps every non-2xx status to an ApiError. 429 bodies are returned to the caller
// through the error so /query can still show its structured rate-limit message.
export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const headers: Record<string, string> = { Accept: 'application/json' };
  if (options.body !== undefined) headers['Content-Type'] = 'application/json';
  if (options.token) headers.Authorization = `Bearer ${options.token}`;

  let response: Response;
  try {
    response = await send(path, {
      method: options.method ?? 'GET',
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError('network', 'Could not reach the server. Check your connection and try again.');
  }

  const body = await readJson(response);
  if (response.ok) return body as T;

  if (response.status === 401) {
    throw new ApiError('unauthorized', 'Your sign-in has expired. Please sign in again.', { status: 401, body });
  }
  if (response.status === 429) {
    const retryAfter = Number(response.headers.get('Retry-After'));
    throw new ApiError('rate_limited', 'Too many questions in a short time.', {
      status: 429,
      retryAfterSeconds: Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null,
      body,
    });
  }
  throw new ApiError('http', detailOf(body, `Request failed (${response.status}).`), { status: response.status, body });
}

function assertContract(response: QueryResponse): QueryResponse {
  const major = Number.parseInt(String(response?.contract_version ?? '').split('.')[0] ?? '', 10);
  if (major !== SUPPORTED_CONTRACT_MAJOR) {
    throw new ApiError(
      'contract',
      `The server answered in a format this page doesn't understand (version ${response?.contract_version ?? 'missing'}). Reload the page.`,
    );
  }
  return response;
}

// Asks a question. A 429 still carries a contract body, so it is returned as a failed answer, not thrown.
export async function postQuery(body: QueryRequest, token: string | null, signal?: AbortSignal): Promise<QueryResponse> {
  try {
    const response = await request<QueryResponse>('/query', { method: 'POST', body, token, signal });
    return assertContract(response);
  } catch (error) {
    if (error instanceof ApiError && error.kind === 'rate_limited' && error.body && typeof error.body === 'object') {
      return assertContract(error.body as QueryResponse);
    }
    throw error;
  }
}
