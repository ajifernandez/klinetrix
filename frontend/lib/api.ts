// Central API helpers: base URL, token lookup, authenticated fetch, formatting.
// Relative base (/api/v1) works behind the Nginx proxy; override with NEXT_PUBLIC_API_BASE for local dev.

import { getIntlLocale } from './locale'

export { getIntlLocale }

export function getApiBase(): string {
  if (process.env.NEXT_PUBLIC_API_BASE) return process.env.NEXT_PUBLIC_API_BASE
  return '/api/v1'
}

const LEGACY_KEYS = ['superadmin_token', 'admin_token', 'doctor_token', 'default_token']
const WORKSTATION_ID_KEY = 'telemed_workstation_id'
let refreshInFlight: Promise<string | null> | null = null

/** Stable per browser profile, so all tabs use the same concurrent workstation. */
export function getWorkstationId(): string {
  if (typeof window === 'undefined') return ''
  const existing = localStorage.getItem(WORKSTATION_ID_KEY)
  if (existing && /^[A-Za-z0-9._:-]{16,128}$/.test(existing)) return existing
  const bytes = new Uint8Array(24)
  window.crypto.getRandomValues(bytes)
  const id = `telemed-${Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('')}`
  localStorage.setItem(WORKSTATION_ID_KEY, id)
  return id
}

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
  ;['access_token', 'refresh_token', 'auth_email', 'impersonation_token', 'impersonation_info', 'session_cache', ...LEGACY_KEYS].forEach((k) => {
    localStorage.removeItem(k)
    sessionStorage.removeItem(k)
  })
}

async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = localStorage.getItem('refresh_token')
  const email = localStorage.getItem('auth_email')
  if (!refreshToken || !email) return null
  if (!refreshInFlight) {
    refreshInFlight = fetch(`${getApiBase()}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password: refreshToken }),
    })
      .then(async (response) => {
        if (!response.ok) return null
        const tokens = await response.json()
        localStorage.setItem('access_token', tokens.access_token)
        localStorage.setItem('refresh_token', tokens.refresh_token)
        return tokens.access_token as string
      })
      .catch(() => null)
      .finally(() => { refreshInFlight = null })
  }
  return refreshInFlight
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

/**
 * Single-segment collection paths (/agenda, /documents, /consultations) are served at "/x/".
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
  if (typeof window !== 'undefined') headers['X-Workstation-ID'] = getWorkstationId()
  let body = init.body
  if (init.json !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(init.json)
  }
  const url = `${getApiBase()}${withSlash(path)}`
  let res = await fetch(url, { ...init, headers, body })
  const impersonationToken = localStorage.getItem('impersonation_token')
  if (res.status === 401 && token && token !== impersonationToken && path !== '/auth/refresh') {
    const refreshedToken = await refreshAccessToken()
    if (refreshedToken) {
      headers.Authorization = `Bearer ${refreshedToken}`
      res = await fetch(url, { ...init, headers, body })
    }
  }
  if (res.status === 401 && typeof window !== 'undefined' && !window.location.pathname.startsWith('/login')) {
    clearSession()
    window.location.href = '/login'
    throw new ApiError('Sesión caducada', 401)
  }
  if (!res.ok) {
    let detail = res.statusText
    try {
      const j = await res.json()
      detail = typeof j.detail === 'string' ? j.detail : j.detail?.message || JSON.stringify(j.detail ?? j)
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
  new Intl.NumberFormat(getIntlLocale(), { style: 'currency', currency: cur }).format(Number(n || 0))

export const fmtDate = (s?: string | null) => (s ? new Date(s).toLocaleDateString(getIntlLocale()) : '—')
export const fmtDateTime = (s?: string | null) =>
  s ? new Date(s).toLocaleString(getIntlLocale(), { dateStyle: 'short', timeStyle: 'short' }) : '—'
