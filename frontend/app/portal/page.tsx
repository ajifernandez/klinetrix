'use client'

import { Suspense, useEffect, useState } from 'react'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { IconStethoscope } from '@/components/ui/icons'
import { getApiBase } from '@/lib/api'
import { APP_BRAND_NAME } from '@/lib/brand'

function Login() {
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
      const r = await fetch(`${getApiBase()}/portal/login-link`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ email }) })
      if (!r.ok) throw new Error('No se pudo enviar el enlace')
      setSent(true)
    } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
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
      </Card>
    </div>
  )
}

export default function PortalLoginPage() {
  return <Suspense fallback={<Spinner />}><Login /></Suspense>
}
