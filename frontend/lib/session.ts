'use client'

import { useEffect, useState } from 'react'
import { api, clearSession, getToken } from './api'

export type Session = {
  id: number
  email: string
  full_name: string | null
  role: string | null
  is_superuser: boolean
  is_medical_professional: boolean
  permissions: string[]
  addons: string[]
  home: string
  billing: { has_card: boolean; card_last4: string | null; status: string; trial_ends_at: string | null; gateway_live: boolean; is_free: boolean; suspension_reason: string | null } | null
  clinic: { id: number; name: string; logo_url?: string | null; primary_color?: string | null; status?: string | null; plan_name?: string | null } | null
}

const CACHE_KEY = 'session_cache'

function readCache(token: string): Session | null {
  try {
    const raw = sessionStorage.getItem(CACHE_KEY)
    if (!raw) return null
    const { t, s } = JSON.parse(raw)
    return t === token.slice(-24) ? s : null
  } catch {
    return null
  }
}

/** Current user + permissions + add-ons. Redirects to /login when there is no valid token. */
export function useSession(): { session: Session | null; loading: boolean } {
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const token = getToken()
    if (!token) {
      window.location.href = '/login'
      return
    }
    // always fetch fresh: billing status, permissions, add-ons can change externally
    api<Session>('/auth/me')
      .then((s) => {
        setSession(s)
        sessionStorage.setItem(CACHE_KEY, JSON.stringify({ t: token.slice(-24), s }))
      })
      .catch(() => {
        // fallback to cache only on network error
        const cached = readCache(token)
        if (cached) setSession(cached)
      })
      .finally(() => setLoading(false))
  }, [])

  return { session, loading }
}

export const can = (s: Session | null, perm?: string | string[]) =>
  !perm || !!s?.is_superuser || [perm].flat().some((p) => s?.permissions.includes(p))

export async function logout(stopImpersonation = false) {
  if (stopImpersonation) {
    try {
      await api('/impersonation/stop-impersonation', { method: 'POST' })
    } catch {
      /* ignore */
    }
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    sessionStorage.removeItem(CACHE_KEY)
    window.location.href = '/superadmin'
    return
  }
  clearSession()
  window.location.href = '/login'
}
