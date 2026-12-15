'use client'

import { useEffect, useRef, useState } from 'react'
import { api, clearSession, getToken } from './api'
import type { ClinicType } from './clinic-config'
import { useI18n } from './i18n'

export type Session = {
  id: number
  email: string
  full_name: string | null
  role: string | null
  is_superuser: boolean
  is_medical_professional: boolean
  preferred_language?: 'es' | 'en'
  permissions: string[]
  addons: string[]
  home: string
  billing: { has_card: boolean; card_last4: string | null; status: string; trial_ends_at: string | null; access_mode: string; read_only_until: string | null; gateway_live: boolean; is_free: boolean; suspension_reason: string | null } | null
  clinic: { id: number; name: string; logo_url?: string | null; primary_color?: string | null; status?: string | null; plan_name?: string | null; access_mode?: string | null; read_only_until?: string | null; clinic_type?: ClinicType; clinic_specialties?: string[]; enabled_modules?: string[] } | null
  membership_id: number | null
  memberships: { membership_id: number; clinic_id: number; clinic_name: string; role: string; is_current: boolean }[]
  support_access?: boolean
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
  useI18n()
  const [session, setSession] = useState<Session | null>(null)
  const [loading, setLoading] = useState(true)
  const lastActivity = useRef(Date.now())
  const lastHeartbeatActivity = useRef(0)
  const lastHeartbeatAt = useRef(0)
  const heartbeatPending = useRef(false)

  useEffect(() => {
    const syncClinicContext = (event: StorageEvent) => {
      if (event.key === 'access_token') window.location.reload()
    }
    window.addEventListener('storage', syncClinicContext)
    return () => window.removeEventListener('storage', syncClinicContext)
  }, [])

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

  useEffect(() => {
    if (!session?.clinic) return
    const refreshBillingState = () => {
      api<Session>('/auth/me').then((fresh) => {
        setSession(fresh)
        const token = getToken()
        if (token) sessionStorage.setItem(CACHE_KEY, JSON.stringify({ t: token.slice(-24), s: fresh }))
      }).catch(() => {})
    }
    const interval = window.setInterval(refreshBillingState, 60_000)
    return () => window.clearInterval(interval)
  }, [session?.clinic?.id])

  useEffect(() => {
    if (!session?.clinic) return
    lastActivity.current = Date.now()
    const heartbeat = () => {
      const activityAt = lastActivity.current
      if (
        Date.now() - activityAt > 90_000 ||
        activityAt <= lastHeartbeatActivity.current ||
        heartbeatPending.current
      ) return
      heartbeatPending.current = true
      api('/auth/workstations/heartbeat', { method: 'POST' })
        .then(() => {
          lastHeartbeatActivity.current = activityAt
          lastHeartbeatAt.current = Date.now()
        })
        .catch(() => {})
        .finally(() => { heartbeatPending.current = false })
    }
    const markActivity = () => {
      lastActivity.current = Date.now()
      if (Date.now() - lastHeartbeatAt.current >= 30_000) heartbeat()
    }
    const interval = window.setInterval(heartbeat, 60_000)
    const events: (keyof WindowEventMap)[] = ['pointerdown', 'keydown', 'touchstart', 'scroll', 'mousemove']
    events.forEach((event) => window.addEventListener(event, markActivity, { passive: true }))
    const onVisibilityChange = () => { if (!document.hidden) markActivity() }
    document.addEventListener('visibilitychange', onVisibilityChange)
    heartbeat()
    return () => {
      window.clearInterval(interval)
      events.forEach((event) => window.removeEventListener(event, markActivity))
      document.removeEventListener('visibilitychange', onVisibilityChange)
    }
  }, [session?.clinic?.id])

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
  try {
    await api('/auth/logout', { method: 'POST' })
  } catch {
    /* lease expiry releases the workstation if the server cannot be reached */
  }
  clearSession()
  window.location.href = '/login'
}

export async function changeActiveClinic(membershipId: number) {
  const result = await api<{
    access_token: string
    refresh_token: string
    dashboard_url: string
  }>('/auth/active-clinic', { method: 'POST', json: { membership_id: membershipId } })
  localStorage.setItem('access_token', result.access_token)
  localStorage.setItem('refresh_token', result.refresh_token)
  sessionStorage.removeItem(CACHE_KEY)
  window.location.href = result.dashboard_url || '/admin'
}
