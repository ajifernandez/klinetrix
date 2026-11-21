// Central API helpers: base URL, token lookup, authenticated fetch, formatting.
// Relative base (/api/v1) works behind the Nginx proxy; override with NEXT_PUBLIC_API_BASE for local dev.

export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_BASE) return process.env.NEXT_PUBLIC_API_BASE
  return '/api/v1'
}

const LEGACY_KEYS = ['superadmin_token', 'admin_token', 'doctor_token', 'default_token']

/** Real login token (single key since the unified login; legacy keys kept for old sessions). */
function realToken(): string | null {
  const t = localStorage.getItem('access_token')
  if (t) return t
  for (const k of LEGACY_KEYS) {
    const v = localStorage.getItem(k)
    if (v) return v
  }
  return null
}

/**
 * Token for the current route. While impersonating, the impersonation token wins everywhere
 * except /superadmin (where the superadmin's own token must keep working).
 */
export function getToken(): string | null {
  if (typeof window === 'undefined') return null
  const real = realToken()
  const imp = localStorage.getItem('impersonation_token')
  if (window.location.pathname.startsWith('/superadmin')) return real || imp
  return imp || real
}

export function clearSession() {
  ;['access_token', 'impersonation_token', 'impersonation_info', 'session_cache', ...LEGACY_KEYS].forEach((k) => {
    localStorage.removeItem(k)
    sessionStorage.removeItem(k)
  })
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/**
 * Single-segment collection paths (/agenda, /documents, /prescriptions, /consultations) are served at "/x/".
 * Calling them with the slash avoids the proxy's 308 redirect, which also used to drop the query string.
 */
export function withSlash(path: string): string {
  return path.replace(/^(\/[A-Za-z0-9_-]+)(\?|$)/, '$1/$2')
}

/** JSON request with bearer token. Throws ApiError(detail); 401 sends the user to /login. */
export async function api<T = any>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const token = getToken()
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (token) headers.Authorization = `Bearer ${token}`
  let body = init.body
  if (init.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(init.json)
  }
  const res = await fetch(`${getApiBase()}${withSlash(path)}`, { ...init, headers, body })
  if (res.status === 401 && typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
    clearSession()
    window.location.href = '/login'
    throw new ApiError('Sesión caducada', 401)
  }
  if (!res.ok) {
    let detail = res.statusText
    try {
      const j = await res.json()
      detail = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail ?? j)
    } catch {
      /* not json */
    }
    throw new ApiError(detail, res.status)
  }
  if (res.status === 204) return undefined as T
  const ct = res.headers.get('content-type') || ''
  return (ct.includes('json') ? res.json() : res.blob()) as Promise<T>
}

/** Download/open an authenticated file (PDF, CSV) in a new tab or as a download. */
export async function openFile(path: string, filename?: string) {
  const blob = await api<Blob>(path)
  const url = URL.createObjectURL(blob)
  if (filename) {
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    a.click()
  } else {
    window.open(url, '_blank')
  }
  setTimeout(() => URL.revokeObjectURL(url), 60_000)
}

export const money = (n: number | null | undefined, cur = 'EUR') =>
  new Intl.NumberFormat('es-ES', { style: 'currency', currency: cur }).format(Number(n || 0))

export const fmtDate = (s?: string | null) => (s ? new Date(s).toLocaleDateString('es-ES') : '—')
export const fmtDateTime = (s?: string | null) =>
  s ? new Date(s).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' }) : '—'
