export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly fields: {field:string; message:string}[] = []) { super(message); }
}

export async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  const file = data instanceof Blob;
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), file ? 60000 : 25000);
  let response: Response;
  let result: any;
  try {
    response = await fetch('/api' + path, {
      method,
      credentials: 'same-origin',
      headers: data === undefined ? undefined : { 'Content-Type': file ? 'application/octet-stream' : 'application/json' },
      body: data === undefined ? undefined : file ? data : JSON.stringify(data),
      signal: controller.signal,
    });
    result = await response.json().catch(() => null);
    if (controller.signal.aborted) throw new Error('Timed out');
  } catch {
    throw new ApiError(controller.signal.aborted ? 'The request took too long. Refresh to check what was saved before trying again.'
      : 'Couldn’t reach Cohertia. Check your connection and try again.', 0);
  } finally { clearTimeout(deadline); }
  if (!response.ok) {
    const detail = result?.detail;
    const message = typeof detail === 'string' ? detail : Array.isArray(detail)
      ? detail.map(item => [item.field?.replace(/_/g, ' '), item.message].filter(Boolean).join(' — ')).join(' ')
      : 'Cohertia could not complete the request. Please try again.';
    if (response.status === 401 && !['/auth/me','/auth/login'].includes(path)) {
      window.dispatchEvent(new Event('cohertia-session-ended'));
    }
    throw new ApiError(message, response.status, Array.isArray(detail) ? detail : []);
  }
  return result as T;
}

export function go(route: string) { window.location.hash = route; }
export function split(value: string) { return value.split(',').map(item => item.trim()).filter(Boolean); }
export function label(value: string) { return value.replace(/_/g, ' '); }
export function dates(value: string) {
  return new Intl.DateTimeFormat(undefined, { dateStyle: 'medium' }).format(new Date(value.length === 10 ? value + 'T12:00:00' : value));
}
