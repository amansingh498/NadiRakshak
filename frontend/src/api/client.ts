import { QueryClient } from '@tanstack/react-query';
import type { paths } from './schema';

export type ApiPaths = paths;

export const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export async function fetchJson<T>(
  input: RequestInfo | URL,
  fetcher: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response> = fetch,
  init?: RequestInit
): Promise<T> {
  const res = await fetcher(input, init);
  const data = await res.json();
  if (!res.ok) {
    const detail =
      typeof data?.detail === 'string'
        ? data.detail
        : data?.detail?.message || data?.title || 'Request failed';
    throw new Error(detail);
  }
  return data as T;
}
