'use client'

import { useCallback, useEffect, useState } from 'react'
import Link from 'next/link'
import { Alert, Button, Card, Spinner } from '@/components/ui/components'
import { confirmDialog } from '@/components/ui/confirm'
import { oauthErrorText, useI18n } from '@/lib/i18n'
import { PORTAL_KEY, portalApi } from '@/lib/portal'

type LinkedIdentity = { linked: boolean; provider?: string | null; email?: string | null; linked_at?: string | null }

export default function PortalSecurityPage() {
  const { t } = useI18n()
  const [patientEmail, setPatientEmail] = useState('')
  const [available, setAvailable] = useState(false)
  const [identity, setIdentity] = useState<LinkedIdentity | null>(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const load = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const [profile, config, linked] = await Promise.all([
        portalApi<any>('/me'),
        portalApi<{ enabled: boolean }>('/google/config'),
        portalApi<LinkedIdentity>('/google/identity'),
      ])
      setPatientEmail(profile.email || '')
      setAvailable(config.enabled === true)
      setIdentity(linked)
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo cargar la configuración de acceso.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    if (!localStorage.getItem(PORTAL_KEY)) {
      window.location.replace('/portal')
      return
    }
    const params = new URLSearchParams(window.location.search)
    if (params.get('oauth_link') === 'success') setNotice('Cuenta Google vinculada correctamente.')
    const oauthError = params.get('oauth_error')
    if (oauthError) setError(oauthErrorText(oauthError))
    if (params.has('oauth_link') || oauthError) window.history.replaceState({}, '', window.location.pathname)
    void load()
  }, [load])

  const linkGoogle = async () => {
    setBusy(true)
    setError('')
    try {
      const result = await portalApi<{ authorization_url: string; state: string }>('/google/link/start', { method: 'POST' })
      sessionStorage.setItem('google_oauth_state', result.state)
      window.location.assign(result.authorization_url)
    } catch (reason: any) {
      setError(oauthErrorText(reason?.message || 'provider_error'))
      setBusy(false)
    }
  }

  const unlinkGoogle = async () => {
    if (!(await confirmDialog(t('¿Seguro que quieres desvincular Google de este acceso al portal?')))) return
    setBusy(true)
    setError('')
    try {
      await portalApi('/google/identity', { method: 'DELETE' })
      setIdentity({ linked: false })
      setNotice('La cuenta Google se ha desvinculado.')
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo desvincular la cuenta.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface-50 px-4 py-8 dark:bg-surface-950">
      <div className="mx-auto max-w-2xl space-y-4">
        <Link href="/portal/home" className="text-sm text-brand-700 hover:underline">← {t('Volver al portal')}</Link>
        <Card>
          <div className="mb-5">
            <h1 className="text-xl font-semibold text-surface-900 dark:text-surface-100">{t('Seguridad del portal')}</h1>
            <p className="mt-1 text-sm text-surface-600 dark:text-surface-300">{patientEmail}</p>
          </div>
          {error && <Alert variant="error" className="mb-4">{error}</Alert>}
          {notice && <Alert variant="success" className="mb-4">{notice}</Alert>}
          {loading ? <Spinner /> : (
            <section className="rounded-lg border border-surface-200 p-4 dark:border-surface-700">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <h2 className="font-semibold text-surface-900 dark:text-surface-100">Google</h2>
                  <p className="mt-1 max-w-lg text-sm text-surface-600 dark:text-surface-300">
                    Vincula Google solo desde este portal autenticado. La vinculación no da acceso a fichas con otro email.
                  </p>
                </div>
                {identity?.linked ? (
                  <Button variant="danger" disabled={busy} onClick={unlinkGoogle}>{t('Desvincular')}</Button>
                ) : (
                  <Button disabled={busy || !available} onClick={linkGoogle}>{busy ? t('Conectando…') : t('Vincular cuenta Google')}</Button>
                )}
              </div>
              {!available && <p className="mt-3 text-sm text-surface-500">{t('Google no está configurado para esta plataforma.')}</p>}
              {identity?.linked && (
                <p className="mt-4 text-sm text-surface-700 dark:text-surface-300">
                  <strong>{t('Cuenta Google vinculada')}:</strong> {identity.email}
                </p>
              )}
            </section>
          )}
        </Card>
      </div>
    </div>
  )
}