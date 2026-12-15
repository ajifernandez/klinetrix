'use client'

import { useState } from 'react'
import Link from 'next/link'
import { api } from '@/lib/api'
import { Alert, Button, Card, Input } from '@/components/ui/components'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree } from '@/lib/i18n'

export default function ChangePasswordPage() {
  const [current, setCurrent] = useState('')
  const [pwd, setPwd] = useState('')
  const [pwd2, setPwd2] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    if (pwd.length < 8) return setError('La contraseña debe tener al menos 8 caracteres')
    if (pwd !== pwd2) return setError('Las contraseñas no coinciden')
    setBusy(true)
    try {
      await api('/auth/change-password', { method: 'POST', json: { current_password: current, new_password: pwd } })
      const me = await api<{ home: string }>('/auth/me')
      sessionStorage.removeItem('session_cache')
      window.location.href = me.home
    } catch (err: any) {
      setError(err.message)
      setBusy(false)
    }
  }

  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <Card className="w-full max-w-md">
        <Link href="/" className="mb-6 block text-lg font-semibold tracking-tight text-surface-900">{APP_BRAND_NAME}</Link>
        <h1 className="text-xl font-bold text-surface-900">Crea tu contraseña</h1>
        <p className="text-sm text-surface-500 mt-1 mb-6">
          Es tu primer acceso: sustituye la contraseña temporal por una propia.
        </p>
        {error && <Alert variant="error" className="mb-4">{error}</Alert>}
        <form onSubmit={submit} className="space-y-4">
          <Input label="Contraseña temporal (déjala vacía si es tu primer acceso)" type="password" value={current} onChange={(e) => setCurrent(e.target.value)} />
          <Input label="Nueva contraseña" type="password" required value={pwd} onChange={(e) => setPwd(e.target.value)} />
          <Input label="Repite la nueva contraseña" type="password" required value={pwd2} onChange={(e) => setPwd2(e.target.value)} />
          <Button type="submit" disabled={busy} className="w-full">{busy ? 'Guardando…' : 'Guardar y entrar'}</Button>
        </form>
      </Card>
    </div>
    </LocalizedTree>
  )
}
