'use client'

import { useState } from 'react'

import { getApiBase } from '@/lib/api'
import { CLINIC_TYPE_OPTIONS, type ClinicType } from '@/lib/clinic-config'
import { APP_BRAND_NAME } from '@/lib/brand'

const input = 'mt-1 w-full rounded-lg border border-surface-300 dark:border-surface-600 bg-white dark:bg-surface-800 px-3 py-2 text-sm text-surface-900 dark:text-white'

export default function DemoForm() {
  const [f, setF] = useState({ name: '', clinic_name: '', email: '', phone: '', message: '', clinic_type: '' as ClinicType | '', consent: false, website: '' })
  const [state, setState] = useState<'idle' | 'busy' | 'done'>('idle')
  const [error, setError] = useState('')
  const set = (k: string, v: string | boolean) => setF((p) => ({ ...p, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setState('busy')
    setError('')
    try {
      const res = await fetch(`${getApiBase()}/public/demo-request`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name: f.name, clinic_name: f.clinic_name || null, email: f.email, clinic_type: f.clinic_type, phone: f.phone || null, message: f.message || null, contact_consent: f.consent, website: f.website }),
      })
      if (!res.ok) {
        const d = await res.json().catch(() => null)
        throw new Error(typeof d?.detail === 'string' ? d.detail : 'No se pudo enviar la solicitud. Revisa los datos.')
      }
      setState('done')
    } catch (err: any) {
      setError(err.message)
      setState('idle')
    }
  }

  if (state === 'done') {
    return (
      <div role="status" className="mt-10 rounded-xl border border-success-200 bg-success-50 dark:bg-success-900/20 p-6 text-center">
        <h2 className="font-semibold text-surface-900 dark:text-white">¡Solicitud recibida!</h2>
        <p className="mt-2 text-sm text-surface-600 dark:text-surface-300">Te escribiremos al email que nos has indicado para acordar la demo.</p>
      </div>
    )
  }

  return (
    <form onSubmit={submit} className="mt-10 rounded-xl border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800 p-6 space-y-4">
      <h2 className="font-semibold text-surface-900 dark:text-white">Solicitar una demo</h2>
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="text-sm text-surface-700 dark:text-surface-300">Nombre*
          <input className={input} required minLength={2} value={f.name} onChange={(e) => set('name', e.target.value)} autoComplete="name" />
        </label>
        <label className="text-sm text-surface-700 dark:text-surface-300">Clínica
          <input className={input} value={f.clinic_name} onChange={(e) => set('clinic_name', e.target.value)} autoComplete="organization" />
        </label>
        <label className="text-sm text-surface-700 dark:text-surface-300">Email*
          <input className={input} type="email" required value={f.email} onChange={(e) => set('email', e.target.value)} autoComplete="email" />
        </label>
        <label className="text-sm text-surface-700 dark:text-surface-300">Teléfono
          <input className={input} type="tel" value={f.phone} onChange={(e) => set('phone', e.target.value)} autoComplete="tel" />
        </label>
      </div>
      <fieldset>
        <legend className="text-sm font-medium text-surface-700 dark:text-surface-300">Tipo de clínica*</legend>
        <div className="mt-2 grid gap-2 sm:grid-cols-2">
          {CLINIC_TYPE_OPTIONS.map((option) => (
            <label key={option.value} className={`cursor-pointer rounded-lg border p-3 text-sm ${f.clinic_type === option.value ? 'border-brand-500 bg-brand-50 dark:bg-brand-900/20' : 'border-surface-200 dark:border-surface-700'}`}>
              <span className="flex items-start gap-2">
                <input type="radio" name="demo-clinic-type" value={option.value} required checked={f.clinic_type === option.value} onChange={() => set('clinic_type', option.value)} />
                <span><strong className="block text-surface-900 dark:text-white">{option.shortLabel}</strong><span className="text-xs text-surface-500 dark:text-surface-400">{option.description}</span></span>
              </span>
            </label>
          ))}
        </div>
      </fieldset>
      <label className="block text-sm text-surface-700 dark:text-surface-300">¿Qué te gustaría ver?
        <textarea className={input} rows={3} maxLength={1000} value={f.message} onChange={(e) => set('message', e.target.value)} />
      </label>
      {/* honeypot: hidden from people, bots fill it */}
      <input tabIndex={-1} autoComplete="off" aria-hidden="true" className="hidden" name="website" value={f.website} onChange={(e) => set('website', e.target.value)} />
      <label className="flex items-start gap-2 text-sm text-surface-600 dark:text-surface-300">
        <input type="checkbox" className="mt-1" checked={f.consent} onChange={(e) => set('consent', e.target.checked)} />
        <span>Acepto que {APP_BRAND_NAME} me contacte para acordar la demo y trate estos datos con ese fin, según la <a href="/privacidad" className="text-brand-600 hover:underline">política de privacidad</a>.</span>
      </label>
      {error && <p role="alert" className="text-sm text-danger-700">{error}</p>}
      <button type="submit" disabled={state === 'busy' || !f.consent} className="rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50">
        {state === 'busy' ? 'Enviando…' : 'Solicitar demo'}
      </button>
    </form>
  )
}
