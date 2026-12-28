'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Alert, Button, Card } from '@/components/ui/components'
import { getApiBase } from '@/lib/api'
import { LocalizedTree } from '@/lib/i18n'

export default function VerifyEmailPage() {
  const [token, setToken] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [verified, setVerified] = useState(false)

  useEffect(() => {
    const verificationToken = new URLSearchParams(window.location.search).get('token') || ''
    setToken(verificationToken)
    if (!verificationToken) setError('Este enlace no es válido o ha caducado.')
    window.history.replaceState({}, '', '/verify-email')
  }, [])

  const verify = async () => {
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${getApiBase()}/auth/verify-email`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token }),
      })
      const data = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'No se pudo verificar el correo.')
      setVerified(true)
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo verificar el correo.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <LocalizedTree>
      <main className="min-h-screen flex items-center justify-center bg-surface-50 px-6 py-10">
        <Card className="w-full max-w-md space-y-4">
          <h1 className="text-xl font-bold text-surface-900">Verifica tu correo</h1>
          {verified ? (
            <>
              <Alert variant="success">Tu correo está verificado. Ya puedes iniciar sesión.</Alert>
              <Link href="/login" className="block text-center text-sm text-brand-600 hover:underline">Volver al inicio de sesión</Link>
            </>
          ) : (
            <>
              {error && <Alert variant="error">{error}</Alert>}
              {token && <Button type="button" disabled={loading} onClick={verify} className="w-full">{loading ? 'Verificando…' : 'Verificar correo'}</Button>}
              <p className="text-center text-sm text-surface-500"><Link href="/login" className="text-brand-600 hover:underline">Volver al inicio de sesión</Link></p>
            </>
          )}
        </Card>
      </main>
    </LocalizedTree>
  )
}