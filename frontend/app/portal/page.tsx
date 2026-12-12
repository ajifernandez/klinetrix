'use client'

import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { IconStethoscope } from '@/components/ui/icons'
import { getApiBase } from '@/lib/api'

function Login() {
  const clinic = useSearchParams().get('clinic') || ''
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState('')
  const [hydrated, setHydrated] = useState(false)

  useEffect(() => { setHydrated(true) }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr('')
    try {
      const r = await fetch(`${getApiBase()}/portal/login-link`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email, clinic: clinic || null }) })
      if (!r.ok) throw new Error('No se pudo enviar el enlace')
      setSent(true)
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }

  return (
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <div className="flex items-center gap-3 mb-6"><div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center"><IconStethoscope className="w-6 h-6 text-white" /></div><h1 className="text-xl font-bold text-surface-900">Portal del paciente</h1></div>
        {sent ? (
          <Alert variant="success">Si tu email está registrado en la clínica, te hemos enviado un enlace de acceso. Caduca en 15 minutos.</Alert>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <p className="text-sm text-surface-600">Escribe el email con el que te registraste en la clínica y te enviaremos un enlace para entrar, sin contraseña.</p>
            {err && <Alert variant="error">{err}</Alert>}
            <Input label="Email" type="email" required disabled={!hydrated} value={email} onChange={(e) => setEmail(e.target.value)} />
            <Button type="submit" disabled={busy || !hydrated} className="w-full">{busy ? 'Enviando…' : 'Enviarme el enlace'}</Button>
          </form>
        )}
      </Card>
    </div>
  )
}

export default function PortalLoginPage() {
  return <Suspense fallback={<Spinner />}><Login /></Suspense>
}
