export class ApiError extends Error { constructor(public status: number, message: string) { super(message) } }

export async function api<T = any>(path: string, opts: { method?: string; body?: unknown; keepalive?: boolean } = {}): Promise<T> {
  const r = await fetch('/api' + path, {
    method: opts.method ?? (opts.body !== undefined ? 'POST' : 'GET'), credentials: 'same-origin', keepalive: opts.keepalive,
    headers: { 'X-ZainSim': '1', ...(opts.body !== undefined ? { 'Content-Type': 'application/json' } : {}) },
    body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
  })
  if (r.status === 204) return undefined as T
  const data = await r.json().catch(() => ({}))
  if (!r.ok) throw new ApiError(r.status, typeof data.detail === 'string' ? data.detail : Array.isArray(data.detail) ? data.detail.map((d: any) => d.msg).join('. ') : 'Request failed.')
  return data as T
}
export const uid = () => crypto.randomUUID()
