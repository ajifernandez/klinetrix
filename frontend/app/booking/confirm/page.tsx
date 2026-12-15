'use client'

import Link from 'next/link'
import { Suspense, useEffect, useState } from 'react'
import { useSearchParams } from 'next/navigation'

import { getApiBase } from '@/lib/api'
import { LocalizedTree } from '@/lib/i18n'

// Opened from the verification email. Confirming is a POST made here (not a GET), so mail scanners that prefetch links do not confirm for the patient.
function ConfirmContent() {
  const params = useSearchParams()
  const id = Number(params.get('id'))
  const t = params.get('t')
  const clinic = params.get('clinic')
  const [state, setState] = useState<'busy' | 'ok' | 'expired' | 'error'>('busy')
  const [roomUrl, setRoomUrl] = useState<string | null>(null)

  useEffect(() => {
    if (!id || !t) { setState('error'); return }
    let active = true
    fetch(`${getApiBase()}/consultations/public/confirm`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ id, t }),
    }).then(async (res) => {
      if (!active) return
      if (res.ok) { setRoomUrl((await res.json()).waiting_room_url || null); setState('ok') }
      else setState(res.status === 410 ? 'expired' : 'error')
    }).catch(() => active && setState('error'))
    return () => { active = false }
  }, [id, t])

  const copy = {
    busy: ['Confirmando tu cita…', ''],
    ok: ['¡Cita confirmada!', 'Recibirás un email con los detalles en unos minutos.'],
    expired: ['La reserva ha caducado', 'No se confirmó a tiempo y la hora se ha liberado. Puedes pedir una nueva cita.'],
    error: ['Enlace no válido', 'Abre el enlace desde el email que te enviamos.'],
  }[state]

  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <div className="w-full max-w-md bg-white rounded-xl border border-surface-200 shadow-sm p-8 text-center">
        <h1 className="text-xl font-semibold text-surface-900">{copy[0]}</h1>
        <p role="status" aria-live="polite" className="mt-2 text-sm text-surface-600">{copy[1]}</p>
        {state === 'ok' && roomUrl && <a href={roomUrl} className="inline-block mt-5 rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-brand-700">Ir a la sala de espera</a>}
        {(state === 'expired' || state === 'error') && <Link href={`/booking${clinic ? `?clinic=${encodeURIComponent(clinic)}` : ''}`} className="inline-block mt-5 text-sm text-brand-600 hover:underline">Reservar de nuevo</Link>}
      </div>
    </div>
    </LocalizedTree>
  )
}

export default function BookingConfirmPage() {
  return <Suspense fallback={<div className="min-h-screen bg-surface-50" />}><ConfirmContent /></Suspense>
}
