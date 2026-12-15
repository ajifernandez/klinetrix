'use client'

import { FormEvent, useEffect, useState } from 'react'
import Link from 'next/link'
import { getApiBase } from '@/lib/api'
import { LocalizedTree } from '@/lib/i18n'

export default function AcceptInvitationPage() {
  const [token, setToken] = useState('')
  const [fullName, setFullName] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [accepted, setAccepted] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    setToken(new URLSearchParams(window.location.search).get('token') || '')
  }, [])

  const accept = async (event: FormEvent) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const response = await fetch(`${getApiBase()}/clinic/invitations/accept`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ token, full_name: fullName || null, password: password || null }),
      })
      const result = await response.json().catch(() => ({}))
      if (!response.ok) throw new Error(result.detail || 'No se pudo aceptar la invitación')
      setAccepted(true)
    } catch (reason: any) {
      setError(reason?.message || 'No se pudo aceptar la invitación')
    } finally {
      setLoading(false)
    }
  }

  return (
    <LocalizedTree>
    <main className="min-h-screen flex items-center justify-center bg-surface-50 dark:bg-surface-950 px-4 py-10">
      <div className="w-full max-w-md rounded-xl border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-900 p-6 shadow-sm">
        <h1 className="text-xl font-semibold text-surface-900 dark:text-white">Invitación a una clínica</h1>
        {accepted ? (
          <div className="mt-4 space-y-4 text-sm text-surface-600 dark:text-surface-300">
            <p>Invitación aceptada. Inicia sesión con tu cuenta para acceder a la clínica.</p>
            <Link href="/login" className="inline-flex rounded-lg bg-brand-600 px-4 py-2 text-white">Ir a iniciar sesión</Link>
          </div>
        ) : (
          <form onSubmit={accept} className="mt-4 space-y-4">
            <p className="text-sm text-surface-600 dark:text-surface-300">Si ya tienes una cuenta, deja estos campos vacíos y conserva tus credenciales. Si eres nuevo, crea tu perfil y contraseña.</p>
            {error && <div role="alert" className="rounded-lg bg-danger-50 p-3 text-sm text-danger-700">{error}</div>}
            <label className="block text-sm text-surface-700 dark:text-surface-200">Nombre completo <span className="text-surface-400">(solo cuenta nueva)</span>
              <input value={fullName} onChange={(event) => setFullName(event.target.value)} className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 dark:border-surface-700 dark:bg-surface-800" />
            </label>
            <label className="block text-sm text-surface-700 dark:text-surface-200">Contraseña <span className="text-surface-400">(solo cuenta nueva, mínimo 12 caracteres)</span>
              <input type="password" minLength={12} value={password} onChange={(event) => setPassword(event.target.value)} className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 dark:border-surface-700 dark:bg-surface-800" />
            </label>
            <button type="submit" disabled={loading || !token} className="w-full rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white disabled:opacity-50">{loading ? 'Aceptando…' : 'Aceptar invitación'}</button>
            {!token && <p className="text-sm text-danger-700">Falta el token de invitación.</p>}
          </form>
        )}
      </div>
    </main>
    </LocalizedTree>
  )
}