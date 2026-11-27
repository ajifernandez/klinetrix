'use client'

import { useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { Alert, Button, Card, Input } from '@/components/ui/components'
import { IconCheck, IconStethoscope } from '@/components/ui/icons'
import { clearSession, getApiBase, getWorkstationId } from '@/lib/api'

const PERKS = ['Sin tarjeta y sin permanencia', 'Agenda semanal, historia clínica, recetas y documentos', 'Datos de ejemplo para explorar desde el primer minuto', '2 facultativos y 2 usuarios administrativos incluidos']

// Cloudflare Turnstile site key — empty disables the widget
const TURNSTILE_SITE_KEY = typeof process.env !== 'undefined' ? (process.env.NEXT_PUBLIC_TURNSTILE_SITE_KEY || '') : ''

export default function SignupPage() {
  const [f, setF] = useState({ clinic_name: '', owner_name: '', email: '', password: '', demo_data: true, website: '', turnstile_token: '' })
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const turnstileRef = useRef(null)

  // Load Turnstile script dynamically
  useEffect(() => {
    if (!TURNSTILE_SITE_KEY) return
    if ((window as any).turnstile) return
    const script = document.createElement('script')
    script.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js?onload=onTurnstileReady'
    script.async = true
    script.defer = true
    ;(window as any).onTurnstileReady = () => {
      if (turnstileRef.current) {
        ;(window as any).turnstile.render(turnstileRef.current, {
          sitekey: TURNSTILE_SITE_KEY,
          theme: 'light',
          size: 'invisible',
          callback: (token: string) => setF({ ...f, turnstile_token: token }),
          'error-callback': () => setErr('Verificación de seguridad no disponible. Recarga la página.'),
        })
      }
    }
    document.head.appendChild(script)
    return () => {
      // Cleanup handled by Turnstile automatically
    }
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      // If Turnstile is active, get the token before submitting
      let body = { ...f }
      if (TURNSTILE_SITE_KEY && (window as any).turnstile) {
        const token = (await new Promise<string>((resolve, reject) => {
          ;(window as any).turnstile.execute(turnstileRef.current, {
            callback: (t: string) => resolve(t),
            'error-callback': () => reject(new Error('Verificación de seguridad fallida. Recarga la página e inténtalo de nuevo.')),
          })
        }))
        body = { ...body, turnstile_token: token }
      }
      const r = await fetch(`${getApiBase()}/public/signup`, { method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Workstation-ID': getWorkstationId() }, body: JSON.stringify(body) })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Revisa los datos (la contraseña necesita 8 caracteres)')
      clearSession()
      localStorage.setItem('access_token', d.access_token)
      localStorage.setItem('refresh_token', d.refresh_token)
      localStorage.setItem('auth_email', f.email)
      window.location.href = d.dashboard_url || '/admin'
    } catch (e: any) { setErr(e.message); setBusy(false) }
  }

  return (
    <div className="min-h-screen bg-surface-50 grid lg:grid-cols-2">
      <div className="hidden lg:flex bg-surface-900 text-white p-12 flex-col justify-center">
        <div className="flex items-center gap-3 mb-8"><div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center"><IconStethoscope className="w-6 h-6" /></div><span className="text-xl font-semibold">Telemed</span></div>
        <h1 className="text-3xl font-bold leading-tight">Prueba Telemed gratis</h1>
        <p className="mt-3 text-surface-500 dark:text-surface-400 max-w-md">Entra, mira cómo funciona con datos de ejemplo y decide más tarde si pasas a un plan de pago.</p>
        <ul className="mt-8 space-y-3">{PERKS.map((p) => <li key={p} className="flex gap-3 text-surface-200"><IconCheck className="w-5 h-5 text-success-500 flex-shrink-0" />{p}</li>)}</ul>
      </div>
      <div className="flex items-center justify-center px-6 py-10">
        <Card className="w-full max-w-md">
          <h2 className="text-xl font-bold text-surface-900">Crea tu clínica</h2>
          <p className="text-sm text-surface-500 mt-1 mb-5">¿Ya tienes cuenta? <Link href="/login" className="text-brand-600 hover:underline">Inicia sesión</Link></p>
          {err && <Alert variant="error" className="mb-4">{err}</Alert>}
          <form onSubmit={submit} className="space-y-4">
            <Input label="Nombre de la clínica" required value={f.clinic_name} onChange={(e) => setF({ ...f, clinic_name: e.target.value })} />
            <Input label="Tu nombre" required value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} />
            <Input label="Email" type="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
            <Input label="Contraseña (mín. 8 caracteres)" type="password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} />
            <input type="text" tabIndex={-1} autoComplete="off" aria-hidden className="hidden" value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} />
            {/* Turnstile invisible widget container */}
            <div ref={turnstileRef} style={{ display: 'none' }} />
            <label className="flex items-center gap-2 text-sm text-surface-700"><input type="checkbox" checked={f.demo_data} onChange={(e) => setF({ ...f, demo_data: e.target.checked })} />Añadir datos de ejemplo (pacientes y citas ficticios)</label>
            <Button type="submit" disabled={busy} className="w-full">{busy ? 'Creando…' : 'Empezar gratis'}</Button>
            <p className="text-xs text-surface-500 dark:text-surface-400">Al registrarte aceptas los <Link href="/terminos" className="underline">términos</Link> y la <Link href="/privacidad" className="underline">política de privacidad</Link>.</p>
          </form>
        </Card>
      </div>
    </div>
  )
}
