const BASE = (import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000').replace(/\/$/, '');

export const apiUrl = (path: string) => BASE + path;
export const exportUrl = () => apiUrl('/api/dataset/export.csv');

export async function api<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(apiUrl(path), {
    ...options,
    headers: { ...(options?.body != null ? { 'Content-Type': 'application/json' } : {}), ...options?.headers },
  });
  if (!response.ok) {
    const detail = (await response.json().catch(() => ({}))).detail;
    const message = Array.isArray(detail) ? detail.map((issue) =>
      (issue.loc?.filter((part: string) => part !== 'body').join('.') || 'Network') + ' — ' + issue.msg).join(' ') : detail;
    throw new Error(typeof message === 'string' ? message : 'Request failed (' + response.status + ')');
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}
