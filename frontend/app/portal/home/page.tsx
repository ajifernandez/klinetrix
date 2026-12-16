'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { Alert, Button, Card, EmptyState, Spinner, StatusBadge } from '@/components/ui/components'
import { IconStethoscope } from '@/components/ui/icons'
import { fmtDate, fmtDateTime, money } from '@/lib/api'
import { PORTAL_KEY, portalApi } from '@/lib/portal'
import { confirmDialog } from '@/components/ui/confirm'
import { APP_BRAND_NAME } from '@/lib/brand'
import { LocalizedTree, useI18n } from '@/lib/i18n'
import { clearExplicitLanguageSelection, getStoredLanguage, hasExplicitLanguageSelection } from '@/lib/locale'

type Tab = 'citas' | 'documentos' | 'facturas'

function groupByClinic(rows: any[], defaultClinicName: string) {
  const groups = new Map<number, { clinic: any; rows: any[] }>()
  rows.forEach((row) => {
    const clinic = row.clinic || { id: 0, name: defaultClinicName }
    const group = groups.get(clinic.id) || { clinic, rows: [] }
    group.rows.push(row)
    groups.set(clinic.id, group)
  })
  return Array.from(groups.values())
}

export default function PortalHome() {
  const { t, setLanguage, syncLanguage } = useI18n()
  const [tab, setTab] = useState<Tab>('citas')
  const [me, setMe] = useState<any>(null)
  const [data, setData] = useState<Record<string, any[]>>({})
  const [err, setErr] = useState('')
  const [busy, setBusy] = useState(false)
  const path: Record<Tab, string> = { citas: '/appointments', documentos: '/documents', facturas: '/invoices' }

  useEffect(() => {
    if (!localStorage.getItem(PORTAL_KEY)) { window.location.replace('/portal'); return }
    portalApi<any>('/me').then((profile) => {
      setMe(profile)
      const localLanguage = getStoredLanguage()
      if (hasExplicitLanguageSelection() && localLanguage !== profile.preferred_language) {
        setLanguage(localLanguage)
      } else {
        clearExplicitLanguageSelection()
        syncLanguage(profile.preferred_language)
      }
    }).catch((e) => setErr(e.message))
  }, [setLanguage, syncLanguage])
  const load = (t: Tab) => portalApi<any[]>(path[t]).then((d) => setData((p) => ({ ...p, [t]: d }))).catch((e) => setErr(e.message))
  useEffect(() => { if (!data[tab]) load(tab) }, [tab]) // eslint-disable-line react-hooks/exhaustive-deps

  const cancel = async (id: number) => {
    if (!(await confirmDialog('¿Anular esta cita?'))) return
    setBusy(true); setErr('')
    try { await portalApi(`/appointments/${id}/cancel`, { method: 'POST' }); await load('citas') } catch (e: any) { setErr(e.message) } finally { setBusy(false) }
  }
  const openPdf = async (id: number) => { const b = await portalApi<Blob>(`/documents/${id}/pdf`); window.open(URL.createObjectURL(b), '_blank') }
  const rows = data[tab]
  const groups = rows ? groupByClinic(rows, t('Clínica')) : []

  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50">
      <header className="bg-white border-b border-surface-200">
        <div className="max-w-3xl mx-auto px-5 h-16 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center"><IconStethoscope className="w-5 h-5 text-white" /></div>
            <div><div className="text-sm font-semibold text-surface-900">{t('Portal del paciente')}</div><div className="text-xs text-surface-500">{me?.email} · {APP_BRAND_NAME}</div></div>
          </div>
          <div className="flex items-center gap-4">
            <Link href="/portal/security" className="text-sm text-surface-600 hover:text-surface-900">{t('Seguridad')}</Link>
            <button className="text-sm text-surface-600 hover:text-surface-900" onClick={() => { localStorage.removeItem(PORTAL_KEY); window.location.href = '/portal' }}>{t('Salir')}</button>
          </div>
        </div>
      </header>
      {me?.email_is_suppressed && (
        <div className="mx-auto max-w-3xl px-5 pt-4">
          <Alert variant="warning">
            El email de tu cuenta no recibe mensajes. Contacta con la clínica para confirmar o corregir la dirección antes de solicitar recordatorios.
          </Alert>
        </div>
      )}
      <main className="max-w-3xl mx-auto px-5 py-6">
        {err && <Alert variant="error" className="mb-4">{err}</Alert>}
        <div className="flex gap-1 border-b border-surface-200 mb-5 overflow-x-auto">
          {(['citas', 'documentos', 'facturas'] as Tab[]).map((tabKey) => (
            <button key={tabKey} onClick={() => setTab(tabKey)} className={`px-4 py-2 text-sm capitalize border-b-2 -mb-px ${tab === tabKey ? 'border-brand-600 text-brand-700 font-medium' : 'border-transparent text-surface-500'}`}>{t(tabKey)}</button>
          ))}
        </div>
        {!rows ? <Spinner /> : rows.length === 0 ? <EmptyState title="Nada por aquí todavía" /> : (
          <div className="space-y-6">
            {groups.map((group) => (
              <section key={group.clinic.id} className="space-y-3">
                <div className="flex items-center justify-between border-b border-surface-200 pb-2">
                  <h2 className="font-semibold text-surface-900">{group.clinic.name}</h2>
                  {group.clinic.phone && <span className="text-xs text-surface-500">{group.clinic.phone}</span>}
                </div>
                <div className="space-y-3">
                  {tab === 'citas' && group.rows.map((a) => (
                    <Card key={a.id}><div className="flex items-center justify-between gap-3">
                      <div><div className="font-medium text-surface-900">{fmtDateTime(a.start)}</div><div className="text-sm text-surface-500">{a.doctor} · {a.specialty}</div></div>
                      <div className="flex items-center gap-2"><StatusBadge status={a.status} />{a.can_cancel && <Button size="sm" variant="ghost" disabled={busy} onClick={() => cancel(a.id)}>Anular</Button>}
                        {a.room_url && ['confirmed', 'waiting', 'in_progress'].includes(a.status) && <a href={a.room_url} target="_blank" rel="noreferrer"><Button size="sm">Entrar a la sala</Button></a>}</div>
                    </div></Card>
                  ))}
                  {tab === 'documentos' && group.rows.map((d) => (
                    <Card key={d.id}><div className="flex items-center justify-between"><div><div className="font-medium text-surface-900">{d.title}</div><div className="text-xs text-surface-500">{d.number} · {fmtDate(d.created_at)}</div></div><Button size="sm" variant="secondary" onClick={() => openPdf(d.id)}>Descargar PDF</Button></div></Card>
                  ))}
                  {tab === 'facturas' && group.rows.map((f) => (
                    <Card key={f.id}><div className="flex items-center justify-between"><div><div className="font-medium text-surface-900">{f.number}</div><div className="text-xs text-surface-500">{fmtDate(f.date)}</div></div><div className="flex items-center gap-3"><span className="font-medium">{money(f.total)}</span><StatusBadge status={f.status} /></div></div></Card>
                  ))}
                </div>
              </section>
            ))}
          </div>
        )}
        <p className="text-xs text-surface-500 dark:text-surface-400 mt-8">Para cambiar una cita con menos de 2 horas de antelación, contacta con la clínica correspondiente.</p>
      </main>
    </div>
    </LocalizedTree>
  )
}
