'use client'

import Link from 'next/link'
import { useState } from 'react'
import { api } from '@/lib/api'
import { Alert, Button, Card, Input } from '@/components/ui/components'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree } from '@/lib/i18n'

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await api('/auth/reset-password', { method: 'POST', json: { email } })
      setSent(true)  // the API answers the same whether or not the account exists
    } catch (err: any) {
      setError(err.message || 'No se pudo enviar la solicitud')
    } finally {
      setBusy(false)
    }
  }

  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <Link href="/" className="mb-6 block text-lg font-semibold tracking-tight text-surface-900">{APP_BRAND_NAME}</Link>
        <h1 className="text-xl font-bold text-surface-900">Recuperar contraseña</h1>
        {sent ? (
          <div className="mt-4 space-y-4">
            <Alert variant="success">Si existe una cuenta con ese email, te hemos enviado un enlace para crear una contraseña nueva. Caduca en pocas horas.</Alert>
            <Link href="/login" className="text-sm text-brand-600 hover:underline">Volver a iniciar sesión</Link>
          </div>
        ) : (
          <>
            <p className="text-sm text-surface-500 mt-1 mb-6">Escribe el email de tu cuenta y te enviaremos un enlace.</p>
            {error && <Alert variant="error" className="mb-4">{error}</Alert>}
            <form onSubmit={submit} className="space-y-4">
              <Input label="Email" type="email" autoComplete="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
              <Button type="submit" disabled={busy || !email} className="w-full">{busy ? 'Enviando…' : 'Enviar enlace'}</Button>
            </form>
            <p className="mt-4 text-sm"><Link href="/login" className="text-brand-600 hover:underline">Volver a iniciar sesión</Link></p>
          </>
        )}
      </Card>
    </div>
    </LocalizedTree>
  )
}
