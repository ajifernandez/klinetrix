'use client'

import { useCallback, useEffect, useState } from 'react'
import { Alert, Button, Card, Spinner } from '@/components/ui/components'
import SidebarLayout from '@/components/ui/layout'
import { confirmDialog } from '@/components/ui/confirm'
import { api, fmtDateTime } from '@/lib/api'
import { oauthErrorText, useI18n } from '@/lib/i18n'

type LinkedIdentity = { linked: boolean; provider?: string | null; email?: string | null; linked_at?: string | null }

export default function AccountSecurityPage() {
  const { t } = useI18n()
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
      const [config, linked] = await Promise.all([
        api<{ enabled: boolean }>('/auth/google/config'),
        api<LinkedIdentity>('/auth/google/identity'),
      ])
      setAvailable(config.enabled)
      setIdentity(linked)
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo cargar la configuración de acceso.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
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
      const result = await api<{ authorization_url: string; state: string }>('/auth/google/link/start', { method: 'POST' })
      sessionStorage.setItem('google_oauth_state', result.state)
      window.location.assign(result.authorization_url)
    } catch (reason: any) {
      setError(oauthErrorText(reason?.message || 'provider_error'))
      setBusy(false)
    }
  }

  const unlinkGoogle = async () => {
    if (!(await confirmDialog(t('¿Seguro que quieres desvincular Google de esta cuenta?')))) return
    setBusy(true)
    setError('')
    try {
      await api('/auth/google/identity', { method: 'DELETE' })
      setIdentity({ linked: false })
      setNotice('La cuenta Google se ha desvinculado.')
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo desvincular la cuenta.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <SidebarLayout title="Seguridad de la cuenta" subtitle="Gestiona las opciones de acceso vinculadas a tu cuenta">
      <div className="mx-auto max-w-3xl space-y-4">
        {error && <Alert variant="error">{error}</Alert>}
        {notice && <Alert variant="success">{notice}</Alert>}
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-surface-900 dark:text-surface-100">Google</h2>
              <p className="mt-1 max-w-2xl text-sm text-surface-600 dark:text-surface-300">
                Vincula Google solo después de iniciar sesión en esta cuenta. La vinculación no cambia tu rol ni los permisos de la clínica.
              </p>
            </div>
            {loading ? <Spinner /> : identity?.linked ? (
              <Button variant="danger" disabled={busy} onClick={unlinkGoogle}>Desvincular</Button>
            ) : (
              <Button disabled={busy || !available} onClick={linkGoogle}>
                {busy ? 'Conectando…' : 'Vincular cuenta Google'}
              </Button>
            )}
          </div>
          {!loading && !available && (
            <p className="mt-4 text-sm text-surface-500">Google no está configurado para esta plataforma.</p>
          )}
          {!loading && identity?.linked && (
            <div className="mt-5 rounded-lg border border-surface-200 bg-surface-50 p-4 text-sm dark:border-surface-700 dark:bg-surface-900">
              <p><strong>{t('Cuenta Google vinculada')}:</strong> {identity.email}</p>
              {identity.linked_at && <p className="mt-1 text-surface-500">{t('Vinculada el')} {fmtDateTime(identity.linked_at)}</p>}
            </div>
          )}
        </Card>
      </div>
    </SidebarLayout>
  )
}