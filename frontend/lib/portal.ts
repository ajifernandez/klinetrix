'use client'

import { getApiBase } from './api'

export const PORTAL_KEY = 'portal_token'

/** Patient-portal requests (separate token from staff sessions). 401 -> back to the portal login. */
export async function portalApi<T = any>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const token = localStorage.getItem(PORTAL_KEY)
  const headers: Record<string, string> = { ...(init.headers as Record<string, string>) }
  if (token) headers.Authorization = `Bearer ${token}`
  let body = init.body
  if (init.json !== undefined) { headers['Content-Type'] = 'application/json'; body = JSON.stringify(init.json) }
  const res = await fetch(`${getApiBase()}/portal${path}`, { ...init, headers, body })
  if (res.status === 401) {
    localStorage.removeItem(PORTAL_KEY)
    window.location.href = '/portal'
    throw new Error('Sesión caducada')
  }
  if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail || res.statusText)
  return ((res.headers.get('content-type') || '').includes('json') ? res.json() : res.blob()) as Promise<T>
}
