'use client'

import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import Link from 'next/link'
import { Alert, Spinner } from '@/components/ui/components'
import { getApiBase } from '@/lib/api'
import { PORTAL_KEY } from '@/lib/portal'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree } from '@/lib/i18n'

function Verify() {
  const token = useSearchParams().get('token')
  const [err, setErr] = useState('')
  useEffect(() => {
    if (!token) { setErr('Enlace no válido'); return }
    fetch(`${getApiBase()}/portal/verify`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ token }) })
      .then(async (r) => { if (!r.ok) throw new Error((await r.json().catch(() => null))?.detail || 'Enlace caducado'); return r.json() })
      .then((d) => { localStorage.setItem(PORTAL_KEY, d.access_token); window.location.replace('/portal/home') })
      .catch((e) => setErr(e.message))
  }, [token])
  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 flex flex-col items-center justify-center gap-4 px-4">
      <span className="text-sm font-semibold tracking-tight text-surface-700">{APP_BRAND_NAME}</span>
      {err ? <div className="max-w-sm text-center space-y-3"><Alert variant="error">{err}</Alert><Link href="/portal" className="text-sm text-brand-600">Pedir un enlace nuevo</Link></div> : <Spinner label="Entrando…" />}
    </div>
    </LocalizedTree>
  )
}

export default function VerifyPage() {
  return <Suspense fallback={<Spinner />}><Verify /></Suspense>
}
