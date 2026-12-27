'use client'

import { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { Alert, Button, Card, Input } from '@/components/ui/components'
import { IconCheck, IconStethoscope } from '@/components/ui/icons'
import { clearSession, getApiBase, getWorkstationId } from '@/lib/api'
import { clinicTypeForSelection, toggleClinicProfile, type ClinicType } from '@/lib/clinic-config'
import { useClinicProfiles } from '@/lib/useClinicProfiles'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree, useI18n } from '@/lib/i18n'

const PERKS = ['Sin tarjeta y sin permanencia', 'Agenda, historia clínica y cobros adaptados a tu actividad', 'Datos de ejemplo acordes al tipo de clínica', 'Profesionales y usuarios administrativos con acceso propio']

// Cloudflare Turnstile site key is injected at build time by Docker Compose.
const TURNSTILE_SITE_KEY = typeof process.env !== 'undefined' ? (process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY || '') : ''
const TURNSTILE_REQUIRED = typeof process.env !== 'undefined' && process.env.NEXT_PUBLIC_TURNSTILE_REQUIRED === '1'

export default function SignupPage() {
  const { language } = useI18n()
  const [f, setF] = useState({ clinic_name: '', owner_name: '', email: '', password: '', clinic_specialties: [] as ClinicType[], demo_data: true, website: '', turnstile_token: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const [verificationEmail, setVerificationEmail] = useState('')
  const [resending, setResending] = useState(false)
  const [resendMessage, setResendMessage] = useState('')
  const turnstileRef = useRef<HTMLDivElement | null>(null)
  const turnstileWidgetId = useRef<string | null>(null)
  const resolveTurnstileToken = useRef<((token: string) => void) | null>(null)
  const rejectTurnstileToken = useRef<((error: Error) => void) | null>(null)
  const { profiles, loading: profilesLoading, error: profilesError } = useClinicProfiles()

  useEffect(() => {
    if (!profiles.length) return
    const requestedType = new URLSearchParams(window.location.search).get('clinic_type')
    const requestedProfiles = new URLSearchParams(window.location.search).get('clinic_specialties')?.split(',').filter(Boolean)
      ?? (requestedType ? [requestedType] : [])
    const selectable = new Set(profiles.filter((profile) => profile.availability === 'available').map((profile) => profile.code))
    const specialties = requestedProfiles.filter((code) => selectable.has(code))
    if (specialties.length) {
      setF((current) => ({ ...current, clinic_specialties: specialties }))
    }
  }, [profiles])

  // Load Turnstile script dynamically
  useEffect(() => {
    if (!TURNSTILE_SITE_KEY) return
    const renderWidget = () => {
      const turnstile = (window as any).turnstile
      if (!turnstile || !turnstileRef.current || turnstileWidgetId.current) return
      turnstileWidgetId.current = turnstile.render(turnstileRef.current, {
        sitekey: TURNSTILE_SITE_KEY,
        theme: 'light',
        size: 'invisible',
        callback: (token: string) => {
          setF((previous) => ({ ...previous, turnstile_token: token }))
          resolveTurnstileToken.current?.(token)
          resolveTurnstileToken.current = null
          rejectTurnstileToken.current = null
        },
        'error-callback': () => {
          const error = new Error('Verificación de seguridad no disponible. Recarga la página.')
          setErr(error.message)
          rejectTurnstileToken.current?.(error)
          resolveTurnstileToken.current = null
          rejectTurnstileToken.current = null
        },
        'expired-callback': () => {
          const error = new Error('La verificación ha caducado. Inténtalo de nuevo.')
          rejectTurnstileToken.current?.(error)
          resolveTurnstileToken.current = null
          rejectTurnstileToken.current = null
        },
      })
    }
    if ((window as any).turnstile) {
      renderWidget()
      return
    }
    const script = document.createElement('script')
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?onload=onTurnstileReady'
    script.async = true
    script.defer = true
    ;(window as any).onTurnstileReady = renderWidget
    script.onerror = () => setErr('No se pudo cargar la verificación de seguridad. Recarga la página.')
    document.head.appendChild(script)
  }, [])

  const getTurnstileToken = () => new Promise<string>((resolve, reject) => {
    const turnstile = (window as any).turnstile
    const widgetId = turnstileWidgetId.current
    if (!turnstile || !widgetId) {
      reject(new Error('La verificación de seguridad todavía no está lista. Recarga la página.'))
      return
    }

    const timeout = window.setTimeout(() => {
      resolveTurnstileToken.current = null
      rejectTurnstileToken.current = null
      reject(new Error('La verificación de seguridad tardó demasiado. Inténtalo de nuevo.'))
    }, 15000)
    resolveTurnstileToken.current = (token) => {
      window.clearTimeout(timeout)
      resolve(token)
    }
    rejectTurnstileToken.current = (error) => {
      window.clearTimeout(timeout)
      reject(error)
    }

    try {
      turnstile.reset(widgetId)
      turnstile.execute(widgetId)
    } catch {
      window.clearTimeout(timeout)
      resolveTurnstileToken.current = null
      rejectTurnstileToken.current = null
      reject(new Error('No se pudo iniciar la verificación de seguridad. Recarga la página.'))
    }
  })

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      if (!f.clinic_specialties.length) {
        throw new Error('Selecciona al menos una disciplina para configurar la clínica.')
      }
      if (TURNSTILE_REQUIRED && !TURNSTILE_SITE_KEY) {
        throw new Error('El registro está temporalmente no disponible: falta configurar la verificación de seguridad.')
      }
      let body = {
        ...f,
        clinic_type: clinicTypeForSelection(f.clinic_specialties),
        preferred_language: language,
      }
      if (TURNSTILE_SITE_KEY) {
        const token = await getTurnstileToken()
        body = { ...body, turnstile_token: token }
      }
      const r = await fetch(`${getApiBase()}/public/signup`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Workstation-ID': getWorkstationId() }, body: JSON.stringify(body) })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Revisa los datos (la contraseña necesita 8 caracteres)')
      clearSession()
      setVerificationEmail(d.email || f.email)
      setBusy(false)
    } catch (e: any) { setErr(e.message); setBusy(false) }
  }

  const resendVerification = async () => {
    setResending(true)
    setErr('')
    setResendMessage('')
    try {
      const response = await fetch(`${getApiBase()}/auth/verify-email/resend`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: verificationEmail }),
      })
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'No se pudo reenviar el enlace.')
      setResendMessage('Si la cuenta necesita verificación, recibirás otro enlace en breve.')
    } catch (e: any) {
      setErr(e.message)
    } finally {
      setResending(false)
    }
  }

  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 grid lg:grid-cols-2">
      <div className="hidden lg:flex bg-surface-900 text-white p-12 flex-col justify-center">
        <div className="flex items-center gap-3 mb-8"><div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center"><IconStethoscope className="w-6 h-6" /></div><span className="text-xl font-semibold tracking-tight">{APP_BRAND_NAME}</span></div>
        <h1 className="text-3xl font-bold leading-tight">Gestión integral para clínicas presenciales</h1>
        <p className="mt-3 text-surface-500 dark:text-surface-400 max-w-md">Elige tu tipo de clínica para preparar un entorno de prueba con vocabulario y datos de ejemplo relevantes.</p>
        <ul className="mt-8 space-y-3">{PERKS.map((p) => <li key={p} className="flex gap-3 text-surface-200"><IconCheck className="w-5 h-5 text-success-500 flex-shrink-0" />{p}</li>)}</ul>
      </div>
      <div className="flex items-center justify-center px-6 py-10">
        <Card className="w-full max-w-md">
          {verificationEmail ? (
            <div className="space-y-4">
              <h2 className="text-xl font-bold text-surface-900">Revisa tu correo</h2>
              <p className="text-sm text-surface-600">Enviamos un enlace de verificación a <strong>{verificationEmail}</strong>. Confirma tu dirección para acceder a tu clínica.</p>
              {err && <Alert variant="error">{err}</Alert>}
              {resendMessage && <Alert variant="success">{resendMessage}</Alert>}
              <Button type="button" disabled={resending} onClick={resendVerification} className="w-full">{resending ? 'Enviando…' : 'Reenviar enlace de verificación'}</Button>
              <p className="text-center text-sm text-surface-500"><Link href="/login" className="text-brand-600 hover:underline">Volver al inicio de sesión</Link></p>
            </div>
          ) : (
          <>
          <h2 className="text-xl font-bold text-surface-900">Crea tu espacio de clínica</h2>
          <p className="text-sm text-surface-500 mt-1 mb-5">¿Ya tienes cuenta? <Link href="/login" className="text-brand-600 hover:underline">Inicia sesión</Link></p>
          {err && <Alert variant="error" className="mb-4">{err}</Alert>}
          {TURNSTILE_REQUIRED && !TURNSTILE_SITE_KEY && <Alert variant="error" className="mb-4">El registro está temporalmente no disponible.</Alert>}
          <form onSubmit={submit} className="space-y-4">
            <Input label="Nombre de la clínica" required value={f.clinic_name} onChange={(e) => setF({ ...f, clinic_name: e.target.value })} />
            <fieldset>
              <legend className="mb-2 text-sm font-medium text-surface-700">Disciplinas de la clínica*</legend>
              {profilesLoading ? <p role="status" className="text-sm text-surface-500">Cargando catálogo…</p> : profilesError ? <Alert variant="error">{profilesError}</Alert> : (
                <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                  {profiles.map((profile) => (
                    <label key={profile.code} className={`rounded-lg border p-3 text-sm ${profile.availability !== 'available' ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'} ${f.clinic_specialties.includes(profile.code) ? 'border-brand-500 bg-brand-50' : 'border-surface-200'}`}>
                      <span className="flex items-start gap-2">
                        <input type="checkbox" name="clinic-specialties" value={profile.code} disabled={profile.availability !== 'available'} checked={f.clinic_specialties.includes(profile.code)} onChange={(event) => setF((current) => ({ ...current, clinic_specialties: toggleClinicProfile(current.clinic_specialties, profile.code, event.target.checked) }))} />
                        <span><strong className="block text-surface-900">{profile.short_label}</strong><span className="text-xs text-surface-500">{profile.description}</span><span className="mt-1 block text-[10px]">{profile.availability === 'planned' ? 'Planificado' : profile.availability === 'pilot' ? 'En piloto' : 'Disponible'}</span></span>
                      </span>
                    </label>
                  ))}
                </div>
              )}
            </fieldset>
            <Input label="Tu nombre" required value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} />
            <Input label="Email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
            <Input label="Contraseña (mín. 8 caracteres)" type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
            <input type="text" tabIndex={-1} autoComplete="off" aria-hidden className="hidden" value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} />
            {/* Turnstile invisible widget container */}
            <div ref={turnstileRef} />
            <label className="flex items-center gap-2 text-sm text-surface-700"><input type="checkbox" checked={f.demo_data} onChange={(e) => setF({ ...f, demo_data: e.target.checked })} />Añadir datos de ejemplo (pacientes y citas ficticios)</label>
            <Button type="submit" disabled={busy || !f.clinic_specialties.length || profilesLoading || !!profilesError || (TURNSTILE_REQUIRED && !TURNSTILE_SITE_KEY)} className="w-full">{busy ? 'Creando…' : 'Empezar gratis'}</Button>
            <p className="text-xs text-surface-500 dark:text-surface-400">Al registrarte aceptas los <Link href="/terminos" className="underline">términos</Link> y la <Link href="/privacidad" className="underline">política de privacidad</Link>.</p>
          </form>
          </>
          )}
        </Card>
      </div>
    </div>
    </LocalizedTree>
  )
}
