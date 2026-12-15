'use client'

import Link from 'next/link'
import { Suspense, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { api } from '@/lib/api'
import { Alert, Button, Card, Input } from '@/components/ui/components'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree } from '@/lib/i18n'

function ResetPasswordForm() {
  const token = useSearchParams().get('token') || ''
  const [pwd, setPwd] = useState('')
  const [pwd2, setPwd2] = useState('')
  const [error, setError] = useState('')
  const [done, setDone] = useState(false)
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (pwd.length < 8) return setError('La contraseña debe tener al menos 8 caracteres')
    if (pwd !== pwd2) return setError('Las contraseñas no coinciden')
    setBusy(true)
    try {
      await api('/auth/reset-password-confirm', { method: 'POST', json: { token, new_password: pwd } })
      setDone(true)
    } catch (err: any) {
      setError(/expired/i.test(err.message) ? 'El enlace ha caducado. Solicita uno nuevo.' : /invalid/i.test(err.message) ? 'El enlace no es válido o ya se usó. Solicita uno nuevo.' : err.message)
    } finally {
      setBusy(false)
    }
  }

  if (!token) {
    return (
      <div className="space-y-4">
        <Alert variant="error">Falta el enlace de recuperación. Solicítalo de nuevo.</Alert>
        <Link href="/forgot-password" className="text-sm text-brand-600 hover:underline">Recuperar contraseña</Link>
      </div>
    )
  }
  if (done) {
    return (
      <div className="space-y-4">
        <Alert variant="success">Contraseña actualizada. Ya puedes iniciar sesión.</Alert>
        <Link href="/login" className="text-sm text-brand-600 hover:underline">Ir a iniciar sesión</Link>
      </div>
    )
  }
  return (
    <>
      {error && <Alert variant="error" className="mb-4">{error}</Alert>}
      <form onSubmit={submit} className="space-y-4">
        <Input label="Nueva contraseña" type="password" autoComplete="new-password" required value={pwd} onChange={(e) => setPwd(e.target.value)} />
        <Input label="Repite la contraseña" type="password" autoComplete="new-password" required value={pwd2} onChange={(e) => setPwd2(e.target.value)} />
        <Button type="submit" disabled={busy} className="w-full">{busy ? 'Guardando…' : 'Guardar contraseña'}</Button>
      </form>
    </>
  )
}

export default function ResetPasswordPage() {
  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <Link href="/" className="mb-6 block text-lg font-semibold tracking-tight text-surface-900">{APP_BRAND_NAME}</Link>
        <h1 className="text-xl font-bold text-surface-900 mb-4">Crea una contraseña nueva</h1>
        <Suspense fallback={null}><ResetPasswordForm /></Suspense>
      </Card>
    </div>
    </LocalizedTree>
  )
}
