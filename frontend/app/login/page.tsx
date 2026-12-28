'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { clearSession, getApiBase, getWorkstationId } from '@/lib/api'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree, oauthErrorText, useI18n } from '@/lib/i18n'

export default function UnifiedLoginPage() {
  const { t } = useI18n()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [googleEnabled, setGoogleEnabled] = useState(false)
  const [googleLoading, setGoogleLoading] = useState(false)
  const [error, setError] = useState('')
  const [verificationRequired, setVerificationRequired] = useState(false)
  const [resendingVerification, setResendingVerification] = useState(false)
  const [resendMessage, setResendMessage] = useState('')

  const apiBase = getApiBase()

  useEffect(() => {
    const oauthError = new URLSearchParams(window.location.search).get('oauth_error')
    if (oauthError) {
      setError(oauthErrorText(oauthError))
      window.history.replaceState({}, '', window.location.pathname)
    }
    let active = true
    fetch(`${apiBase}/auth/google/config`)
      .then((response) => response.ok ? response.json() : { enabled: false })
      .then((config) => { if (active) setGoogleEnabled(config.enabled === true) })
      .catch(() => { if (active) setGoogleEnabled(false) })
    return () => { active = false }
  }, [apiBase])

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')

    try {
      const res = await fetch(`${apiBase}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-Workstation-ID': getWorkstationId() },
        body: JSON.stringify({ email, password }),
      })

      if (!res.ok) {
        const j = await res.json().catch(() => null)
        const detail = j?.detail
        if (res.status === 403 && detail === 'Email not verified. Request a verification link.') {
          setVerificationRequired(true)
          throw new Error(t('Confirma tu correo para acceder.'))
        }
        throw new Error(res.status === 401 ? 'Email o contraseña incorrectos' : (typeof detail === 'string' ? detail : detail?.message) || 'No se pudo iniciar sesión')
      }

      const data = await res.json()
      const { access_token, refresh_token, dashboard_url, requires_password_change } = data

      const target = requires_password_change ? '/change-password' : dashboard_url || '/'

      // New session replaces any previous one (including leftover impersonation state)
      clearSession()
      localStorage.setItem('access_token', access_token)
      localStorage.setItem('refresh_token', refresh_token)
      localStorage.setItem('auth_email', data.user?.email || email)

      // Full reload so every page starts with a clean session cache
      window.location.href = target
    } catch (e: any) {
      setError(e?.message || 'Error al iniciar sesión')
    } finally {
      setLoading(false)
    }
  }

  const resendVerification = async () => {
    setResendingVerification(true)
    setError('')
    setResendMessage('')
    try {
      const response = await fetch(`${apiBase}/auth/verify-email/resend`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email }),
      })
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : t('No se pudo reenviar el enlace.'))
      setResendMessage(t('Si la cuenta necesita verificación, recibirás otro enlace en breve.'))
    } catch (reason: any) {
      setError(reason?.message || t('No se pudo reenviar el enlace.'))
    } finally {
      setResendingVerification(false)
    }
  }

  const startGoogleLogin = async () => {
    setError('')
    setGoogleLoading(true)
    try {
      const response = await fetch(`${apiBase}/auth/google/login/start`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ workstation_id: getWorkstationId() }),
      })
      const result = await response.json().catch(() => ({}))
      if (!response.ok || !result.authorization_url || !result.state) {
        throw new Error(oauthErrorText(result.detail || 'provider_error'))
      }
      sessionStorage.setItem('google_oauth_state', result.state)
      window.location.assign(result.authorization_url)
    } catch (reason: any) {
      setError(reason?.message || oauthErrorText('provider_error'))
      setGoogleLoading(false)
    }
  }

  return (
    <LocalizedTree>
    <div className="min-h-screen flex">
      {/* Left panel - branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-surface-900 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-brand-900 via-surface-900 to-surface-950" />
        <div className="absolute inset-0 opacity-10">
          <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-brand-500 rounded-full blur-3xl" />
          <div className="absolute bottom-1/4 right-1/4 w-64 h-64 bg-brand-400 rounded-full blur-3xl" />
        </div>
        <div className="relative z-10 flex flex-col justify-between p-12 w-full">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
              <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-xl font-semibold tracking-tight text-white">{APP_BRAND_NAME}</span>
          </div>
          <div>
            <h2 className="text-3xl font-bold text-white leading-tight">
              Gestión clínica presencial
              <br />ágil y especializada
            </h2>
            <p className="mt-4 text-surface-500 dark:text-surface-400 text-lg max-w-md">
              Software integral para clínicas de odontología, medicina, fisioterapia y más especialidades.
            </p>
          </div>
          <div className="flex items-center gap-6 text-sm text-surface-500">
            <div className="flex items-center gap-2">
              <svg className="w-4 h-4 text-success-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="20,6 9,17 4,12" />
              </svg>
              Acceso por roles
            </div>
            <div className="flex items-center gap-2">
              <svg className="w-4 h-4 text-success-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="20,6 9,17 4,12" />
              </svg>
              Consentimientos y exportación RGPD
            </div>
          </div>
        </div>
      </div>

      {/* Right panel - form */}
      <div className="flex-1 flex items-center justify-center px-6 bg-white">
        <div className="w-full max-w-md">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
              <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-xl font-semibold tracking-tight text-surface-900">{APP_BRAND_NAME}</span>
          </div>

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-surface-900">Iniciar sesión</h1>
            <p className="mt-2 text-sm text-surface-500">
              Accede a tu panel. Se redirigirá según tu rol.
            </p>
          </div>

          {error && (
            <div className="mb-6 px-4 py-3 bg-danger-50 border border-danger-200 rounded-lg text-sm text-danger-700">
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1.5">
                Email
              </label>
              <input
                type="email"
                required
                className="w-full px-3 py-2.5 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-colors"
                value={email}
                onChange={(e) => { setEmail(e.target.value); setVerificationRequired(false); setResendMessage('') }}
                placeholder="tu@email.com"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1.5">
                Contraseña
              </label>
              <input
                type="password"
                required
                className="w-full px-3 py-2.5 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-colors"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-600 text-white py-2.5 rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 transition-colors"
            >
              {loading ? 'Iniciando sesión...' : 'Iniciar sesión'}
            </button>
          </form>

          {verificationRequired && (
            <div className="mt-4 rounded-lg border border-warning-200 bg-warning-50 p-4">
              <p className="text-sm text-warning-800">{t('Confirma tu correo para acceder.')}</p>
              <button type="button" onClick={resendVerification} disabled={resendingVerification} className="mt-3 text-sm font-medium text-brand-700 underline disabled:opacity-50">
                {resendingVerification ? t('Enviando…') : t('Reenviar enlace de verificación')}
              </button>
              {resendMessage && <p role="status" className="mt-2 text-sm text-success-700">{resendMessage}</p>}
            </div>
          )}

          {googleEnabled && (
            <div className="mt-5">
              <div className="mb-4 flex items-center gap-3 text-xs text-surface-400">
                <span className="h-px flex-1 bg-surface-200" />
                <span>{t('o')}</span>
                <span className="h-px flex-1 bg-surface-200" />
              </div>
              <button
                type="button"
                onClick={startGoogleLogin}
                disabled={googleLoading}
                className="flex w-full items-center justify-center gap-3 rounded-lg border border-surface-300 bg-white px-4 py-2.5 text-sm font-medium text-surface-700 hover:bg-surface-50 disabled:opacity-50"
              >
                <span aria-hidden="true" className="flex h-5 w-5 items-center justify-center rounded-full border border-surface-300 font-semibold">G</span>
                {googleLoading ? t('Conectando…') : t('Continuar con Google')}
              </button>
              <p className="mt-3 text-center text-xs text-surface-500">
                {t('Para usar Google, inicia sesión una vez y vincúlalo desde Seguridad de la cuenta.')}
              </p>
            </div>
          )}

          <div className="mt-6 text-center text-sm text-surface-500 space-y-2">
            <p><Link href="/forgot-password" className="text-brand-600 hover:underline">¿Has olvidado tu contraseña?</Link></p>
            <p>¿Aún no tienes cuenta? <Link href="/signup" className="text-brand-600 hover:underline">Prueba gratis</Link></p>
          </div>

          <div className="mt-8 text-center">
            <Link href="/" className="text-sm text-surface-500 hover:text-surface-700 transition-colors">
              ← Volver al inicio
            </Link>
          </div>

        </div>
      </div>
    </div>
    </LocalizedTree>
  )
}
