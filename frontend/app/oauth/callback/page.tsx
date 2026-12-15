'use client'

import { useEffect, useState } from 'react'
import { Alert, Button, Card, Spinner } from '@/components/ui/components'
import { getApiBase, clearSession, api } from '@/lib/api'
import { LocalizedTree, oauthErrorText } from '@/lib/i18n'
import { PORTAL_KEY, portalApi } from '@/lib/portal'

export default function GoogleOAuthCallbackPage() {
  const [error, setError] = useState('')
  const apiBase = getApiBase()

  useEffect(() => {
    const params = new URLSearchParams(window.location.search)
    const ticket = params.get('ticket')
    const flow = params.get('flow')
    const callbackState = params.get('state')
    const savedState = sessionStorage.getItem('google_oauth_state')
    if (!ticket || !callbackState || !savedState || callbackState !== savedState || ![
      'staff_login', 'patient_login', 'staff_link', 'patient_link',
    ].includes(flow || '')) {
      setError('El enlace de acceso no es válido o ha caducado.')
      return
    }

    let active = true
    const exchange = async () => {
      try {
        let result: any
        if (flow === 'staff_link') {
          result = await api('/auth/google/link/complete', { method: 'POST', json: { ticket } })
        } else if (flow === 'patient_link') {
          result = await portalApi('/google/link/complete', { method: 'POST', json: { ticket } })
        } else {
          const path = flow === 'patient_login' ? '/portal/google/exchange' : '/auth/google/exchange'
          const response = await fetch(`${apiBase}${path}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ ticket }),
          })
          result = await response.json().catch(() => ({}))
          if (!response.ok) throw new Error(result.detail || 'oauth_ticket_invalid')
        }
        if (!active) return

        sessionStorage.removeItem('google_oauth_state')
        if (flow === 'patient_link' || flow === 'staff_link') {
          const returnTo = new URL(result.return_to || (flow === 'patient_link' ? '/portal/security' : '/account/security'), window.location.origin)
          returnTo.searchParams.set('oauth_link', 'success')
          window.location.replace(returnTo.toString())
          return
        }

        if (flow === 'patient_login') {
          localStorage.setItem(PORTAL_KEY, result.access_token)
          window.location.replace('/portal/home')
          return
        }

        clearSession()
        localStorage.setItem('access_token', result.access_token)
        localStorage.setItem('refresh_token', result.refresh_token)
        localStorage.setItem('auth_email', result.email)
        window.location.replace(result.requires_password_change ? '/change-password' : result.dashboard_url || '/admin')
      } catch (reason: any) {
        if (active) setError(oauthErrorText(reason?.message || 'provider_error'))
      }
    }
    void exchange()
    return () => { active = false }
  }, [apiBase])

  return (
    <LocalizedTree>
      <div className="flex min-h-screen items-center justify-center bg-surface-50 px-4 dark:bg-surface-950">
        <Card className="w-full max-w-md text-center">
          {error ? (
            <>
              <Alert variant="error" className="mb-4">{error}</Alert>
              <Button variant="secondary" onClick={() => {
                const flow = new URLSearchParams(window.location.search).get('flow') || ''
                window.location.href = flow.startsWith('patient') ? '/portal' : '/login'
              }}>Volver al acceso</Button>
            </>
          ) : (
            <Spinner label="Completando el inicio de sesión…" />
          )}
        </Card>
      </div>
    </LocalizedTree>
  )
}