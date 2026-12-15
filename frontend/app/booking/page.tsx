'use client'

import { Suspense, useEffect, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { Alert, Button, Card, Input, Spinner, inputCls } from '@/components/ui/components'
import { IconCheck, IconStethoscope } from '@/components/ui/icons'
import { getApiBase, getIntlLocale } from '@/lib/api'
import { LocalizedTree, useI18n } from '@/lib/i18n'

type Doctor = { id: number; full_name: string; specialty?: string | null }

function Booking() {
  const { language } = useI18n()
  const clinicParam = useSearchParams().get('clinic') || ''
  const q = clinicParam ? `?clinic=${encodeURIComponent(clinicParam)}` : ''
  const [clinic, setClinic] = useState<{ id: number; name: string; primary_color?: string | null; portal?: boolean } | null>(null)
  const [doctors, setDoctors] = useState<Doctor[] | null>(null)
  const [step, setStep] = useState(1)
  const [doctor, setDoctor] = useState<Doctor | null>(null)
  const [day, setDay] = useState('')
  const [slot, setSlot] = useState('')
  const [slots, setSlots] = useState<string[] | null>(null)
  const when = day && slot ? `${day}T${slot}` : ''
  const [f, setF] = useState({ name: '', email: '', phone: '', phone_secondary: '', reason: '' })
  const [privacy, setPrivacy] = useState(false)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [done, setDone] = useState<{ url: string | null; emailSent: boolean } | null>(null)

  useEffect(() => {
    const base = getApiBase()
    fetch(`${base}/consultations/public/clinic${q}`).then((r) => (r.ok ? r.json() : null)).then(setClinic).catch(() => {})
    fetch(`${base}/consultations/public/doctors${q}`).then((r) => (r.ok ? r.json() : [])).then(setDoctors).catch(() => setDoctors([]))
  }, [q])

  const minDate = new Date().toISOString().slice(0, 10)
  useEffect(() => {
    if (!doctor || !day) return
    setSlots(null)
    setSlot('')
    fetch(`${getApiBase()}/consultations/public/availability?doctor_id=${doctor.id}&day=${day}${clinic ? `&clinic_id=${clinic.id}` : ''}`)
      .then((r) => (r.ok ? r.json() : { slots: [] })).then((d) => setSlots(d.slots)).catch(() => setSlots([]))
  }, [doctor, day])

  const submit = async () => {
    setBusy(true)
    setError('')
    try {
      const res = await fetch(`${getApiBase()}/consultations/public/book`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          doctor_id: doctor!.id, clinic_id: clinic?.id, patient: { full_name: f.name, email: f.email, phone: f.phone || null, phone_secondary: f.phone_secondary || null, preferred_language: language },
          specialty: doctor!.specialty || 'Medicina general', reason_for_visit: f.reason || null,
          scheduled_at: new Date(when).toISOString(), duration_minutes: 30, accept_privacy: privacy,
        }),
      })
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail || 'No se pudo reservar')
      const data = await res.json()
      setDone({
        url: null,
        emailSent: data.verification_notification_status === 'queued' || !!data.patient_email_sent,
      })
    } catch (e: any) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const steps = ['Médico', 'Fecha y hora', 'Tus datos']
  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50">
      <header className="bg-white border-b border-surface-200">
        <div className="max-w-3xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center"><IconStethoscope className="w-5 h-5 text-white" /></div>
            <span className="text-lg font-semibold text-surface-900">{clinic?.name || 'Reserva online'}</span>
          </div>
          <div className="flex gap-4">{clinic?.portal && <Link href={`/portal${q}`} className="text-sm text-surface-600 hover:text-surface-900">Mi portal</Link>}<Link href="/login" className="text-sm text-surface-600 hover:text-surface-900">Acceso profesionales</Link></div>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-8">
        {done ? (
          <Card className="text-center py-10">
            <div className="w-12 h-12 rounded-full bg-success-100 text-success-600 flex items-center justify-center mx-auto"><IconCheck className="w-6 h-6" /></div>
            <h1 className="mt-4 text-xl font-bold text-surface-900">Casi listo: confirma tu cita</h1>
            <p className="mt-2 text-sm text-surface-600">{doctor?.full_name} · {new Date(when).toLocaleString(getIntlLocale(), { dateStyle: 'full', timeStyle: 'short' })}</p>
            <p className="mt-1 text-sm text-surface-500">{done.emailSent ? `Tu reserva está pendiente. Te enviaremos un email a ${f.email}; pulsa el botón del mensaje en los próximos 30 minutos para confirmar la cita. Si no, la hora se libera.` : 'No hemos podido programar el email de confirmación. Inténtalo de nuevo en unos minutos.'}</p>
          </Card>
        ) : (
          <>
            <ol className="flex items-center gap-2 mb-6">
              {steps.map((s, i) => (
                <li key={s} className="flex items-center gap-2 flex-1">
                  <span className={`w-7 h-7 rounded-full text-xs font-semibold flex items-center justify-center ${step > i + 1 ? 'bg-success-600 text-white' : step === i + 1 ? 'bg-brand-600 text-white' : 'bg-surface-200 text-surface-500'}`}>{i + 1}</span>
                  <span className={`text-sm ${step === i + 1 ? 'font-medium text-surface-900' : 'text-surface-500'}`}>{s}</span>
                  {i < 2 && <span className="flex-1 h-px bg-surface-200" />}
                </li>
              ))}
            </ol>
            {error && <Alert variant="error" className="mb-4">{error}</Alert>}

            {step === 1 && (
              doctors === null ? <Spinner /> : doctors.length === 0 ? <Alert variant="warning">Esta clínica no tiene profesionales disponibles para reserva online.</Alert> : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {doctors.map((d) => (
                    <button key={d.id} onClick={() => { setDoctor(d); setStep(2) }} className="text-left bg-white border border-surface-200 rounded-xl p-4 hover:border-brand-500 hover:shadow-md transition">
                      <div className="w-10 h-10 rounded-full bg-brand-100 text-brand-700 font-semibold flex items-center justify-center">{d.full_name[0]}</div>
                      <div className="mt-3 font-medium text-surface-900">{d.full_name}</div>
                      <div className="text-sm text-surface-500">{d.specialty || 'Medicina general'}</div>
                    </button>
                  ))}
                </div>
              )
            )}

            {step === 2 && (
              <Card>
                <p className="text-sm text-surface-600 mb-4">Consulta con <strong>{doctor?.full_name}</strong></p>
                <Input label="Día" type="date" min={minDate} value={day} onChange={(e) => setDay(e.target.value)} />
                {day && (
                  <div className="mt-4">
                    <div className="text-sm font-medium text-surface-700 mb-2">Huecos libres</div>
                    {slots === null ? <Spinner /> : slots.length === 0 ? <p className="text-sm text-surface-500">No quedan huecos este día. Prueba otro.</p> : (
                      <div className="flex flex-wrap gap-2">{slots.map((s) => <button key={s} onClick={() => setSlot(s)} className={`px-3 py-1.5 rounded-lg text-sm border ${slot === s ? 'bg-brand-600 text-white border-brand-600' : 'bg-white border-surface-300 hover:border-brand-500'}`}>{s}</button>)}</div>
                    )}
                  </div>
                )}
                <div className="mt-6 flex justify-between"><Button variant="ghost" onClick={() => setStep(1)}>Atrás</Button><Button disabled={!when} onClick={() => setStep(3)}>Continuar</Button></div>
              </Card>
            )}

            {step === 3 && (
              <Card>
                <div className="space-y-4">
                  <Input label="Nombre y apellidos" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <Input label="Email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
                    <Input label="Teléfono principal (opcional)" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />
                    <Input label="Teléfono secundario (opcional)" value={f.phone_secondary} onChange={(e) => setF({ ...f, phone_secondary: e.target.value })} />
                  </div>
                  <label className="block"><span className="block text-sm font-medium text-surface-700 mb-1.5">Motivo de la consulta (opcional)</span><textarea className={inputCls} rows={3} value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} /></label>
                  <label className="flex items-start gap-2 text-sm text-surface-600"><input type="checkbox" className="mt-1" checked={privacy} onChange={(e) => setPrivacy(e.target.checked)} />Acepto el tratamiento de mis datos de salud para la gestión de mi consulta, conforme al RGPD.</label>
                </div>
                <div className="mt-6 flex justify-between"><Button variant="ghost" onClick={() => setStep(2)}>Atrás</Button><Button disabled={busy || !privacy || !f.name || !f.email || (Boolean(f.phone_secondary.trim()) && !f.phone.trim())} onClick={submit}>{busy ? 'Reservando…' : 'Confirmar reserva'}</Button></div>
              </Card>
            )}
          </>
        )}
      </main>
    </div>
    </LocalizedTree>
  )
}

export default function BookingPage() {
  return <Suspense fallback={<Spinner />}><Booking /></Suspense>
}
