'use client'

import { Suspense, useEffect, useState } from 'react'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { IconStethoscope } from '@/components/ui/icons'
import { getApiBase } from '@/lib/api'
import { APP_BRAND_NAME } from '@/lib/brand'
import { oauthErrorText } from '@/lib/i18n'

function Login() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [hydrated, setHydrated] = useState(false)
  const [googleEnabled, setGoogleEnabled] = useState(false)
  const [googleBusy, setGoogleBusy] = useState(false)

  useEffect(() => {
    setHydrated(true)
    const oauthError = new URLSearchParams(window.location.search).get('oauth_error')
    if (oauthError) {
      setErr(oauthErrorText(oauthError))
      window.history.replaceState({}, '', window.location.pathname)
    }
    fetch(`${getApiBase()}/portal/google/config`)
      .then((response) => response.ok ? response.json() : { enabled: false })
      .then((config) => setGoogleEnabled(config.enabled === true))
      .catch(() => setGoogleEnabled(false))
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      const r = await fetch(`${getApiBase()}/portal/login-link`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) })
      if (!r.ok) throw new Error('No se pudo enviar el enlace')
      setSent(true)
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }

  const startGoogleLogin = async () => {
    setErr('')
    setGoogleBusy(true)
    try {
      const response = await fetch(`${getApiBase()}/portal/google/login/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({}),
      })
      const result = await response.json().catch(() => ({}))
      if (!response.ok || !result.authorization_url || !result.state) throw new Error(oauthErrorText(result.detail || 'provider_error'))
      sessionStorage.setItem('google_oauth_state', result.state)
      window.location.assign(result.authorization_url)
    } catch (reason: any) {
      setErr(reason?.message || oauthErrorText('provider_error'))
      setGoogleBusy(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <div className="flex items-center gap-3 mb-6"><div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center"><IconStethoscope className="w-6 h-6 text-white" /></div><div><h1 className="text-xl font-bold text-surface-900">Portal del paciente</h1><p className="text-xs text-surface-500">{APP_BRAND_NAME}</p></div></div>
        {sent ? (
          <Alert variant="success">Si tu email está registrado en alguna clínica con el portal activo, te hemos enviado un enlace de acceso. Caduca en 30 minutos y solo se puede usar una vez.</Alert>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <p className="text-sm text-surface-600">Escribe el email asociado a tus fichas y te enviaremos un enlace para consultar tus citas, documentos y facturas en las clínicas con el portal activo, sin contraseña. El email agrupa las fichas: no uses uno compartido con otras personas.</p>
            {err && <Alert variant="error">{err}</Alert>}
            <Input label="Email" type="email" required disabled={!hydrated} value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button type="submit" disabled={busy || !hydrated} className="w-full">{busy ? 'Enviando…' : 'Enviarme el enlace'}</Button>
          </form>
        )}
        {googleEnabled && (
          <div className="mt-5">
            <div className="mb-4 flex items-center gap-3 text-xs text-surface-400">
              <span className="h-px flex-1 bg-surface-200" />
              <span>o</span>
              <span className="h-px flex-1 bg-surface-200" />
            </div>
            <button
              type="button"
              onClick={startGoogleLogin}
              disabled={googleBusy || !hydrated}
              className="flex w-full items-center justify-center gap-3 rounded-lg border border-surface-300 bg-white px-4 py-2.5 text-sm font-medium text-surface-700 hover:bg-surface-50 disabled:opacity-50"
            >
              <span aria-hidden="true" className="flex h-5 w-5 items-center justify-center rounded-full border border-surface-300 font-semibold">G</span>
              {googleBusy ? 'Conectando…' : 'Continuar con Google'}
            </button>
            <p className="mt-3 text-center text-xs text-surface-500">
              El acceso con Google solo está disponible después de vincular la cuenta desde Seguridad del portal.
            </p>
          </div>
        )}
      </Card>
    </div>
  )
}

export default function PortalLoginPage() {
  return <Suspense fallback={<Spinner />}><Login /></Suspense>
}
