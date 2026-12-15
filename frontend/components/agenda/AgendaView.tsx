'use client'

import { useCallback, useEffect, useMemo, useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Input, Modal, Select, StatusBadge, Textarea, Toggle } from '@/components/ui/components'
import Combobox from '@/components/ui/Combobox'
import { IconChevronRight, IconPlus } from '@/components/ui/icons'
import { api, getIntlLocale, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { useClinicConfig } from '@/lib/useClinicConfig'
import WeekCalendar, { AgendaItem, iso, startOfWeek } from './WeekCalendar'
import { confirmDialog } from '@/components/ui/confirm'

const STATUS_FLOW: [string, string][] = [
  ['confirmed', 'Confirmada'], ['waiting', 'Ha llegado'], ['in_progress', 'En consulta'],
  ['completed', 'Finalizada'], ['no_show', 'No vino'], ['cancelled', 'Cancelar'],
]

const PAYMENT_METHODS: [string, string, string][] = [
  ['cash', 'Efectivo', '💵'],
  ['card', 'Tarjeta', '💳'],
  ['transfer', 'Transferencia', '🏦'],
  ['insurance', 'Aseguradora', '🛡️'],
]

const localDateTimeInput = (value: string) => {
  const date = new Date(value)
  return new Date(date.getTime() - date.getTimezoneOffset() * 60000).toISOString().slice(0, 16)
}

/** Weekly/daily agenda shared by reception (all doctors) and doctors (own column). */
export default function AgendaView({ title, subtitle, own }: { title: string; subtitle?: string; own?: boolean }) {
  const { session } = useSession()
  const clinicConfig = useClinicConfig()
  const [view, setView] = useState<'week' | 'day'>('week')
  const [groupBySpecialty, setGroupBySpecialty] = useState(false)
  const [cursor, setCursor] = useState(() => new Date())
  const [doctor, setDoctor] = useState('')
  const [specialty, setSpecialty] = useState('')
  const [pq, setPq] = useState('')
  const [resourceView, setResourceView] = useState<'professional' | 'chair'>('professional')
  const weekStart = view === 'week' ? startOfWeek(cursor) : new Date(new Date(cursor).setHours(0, 0, 0, 0))
  const days = (view === 'week' ? 7 : 1)
  const to = new Date(weekStart); to.setDate(to.getDate() + days - 1)
  const dayList = Array.from({ length: days }, (_, i) => { const d = new Date(weekStart); d.setDate(d.getDate() + i); return d })
  const qs = `from=${iso(weekStart)}&to=${iso(to)}${own ? '&own=true' : ''}${doctor ? '&doctor_id=' + doctor : ''}${specialty ? '&specialty=' + encodeURIComponent(specialty) : ''}`
  const data = useLoad<any>(`/agenda?${qs}`)
  const [sel, setSel] = useState<AgendaItem | null>(null)
  const [create, setCreate] = useState<{ date: string; time: string } | null>(null)
  const [blocking, setBlocking] = useState<{ date: string; time: string } | null>(null)
  const [block, setBlock] = useState<any>(null)
  const act = useAction()
  const cfg = data.data?.config || { start_hour: 8, end_hour: 21, slot_minutes: 30 }
  const doctors: any[] = data.data?.doctors || []
  const specialties: string[] = data.data?.specialties || []
  const chairs: any[] = data.data?.chairs || []
  const locations: any[] = data.data?.locations || []
  const doctorIndex = useMemo(() => Object.fromEntries(doctors.map((d, i) => [d.id, i])), [doctors])
  const manage = can(session, 'consultations.manage')
  const internalVideoAccess = !!session?.is_superuser || !!session?.support_access

  // Filter items by patient search query (client-side regex match on name, phone, reason)
  const filteredItems = useMemo(() => {
    const allItems = data.data?.items || []
    const q = pq.trim()
    if (q.length < 2) return allItems
    try {
      const re = new RegExp(q, 'i')
      return allItems.filter((it: AgendaItem) =>
        re.test(it.patient_name || '') ||
        re.test(it.patient_phone || '') ||
        re.test(it.reason || '')
      )
    } catch {
      return allItems
    }
  }, [data.data?.items, pq])

  // refresh every minute: other users book while the agenda is open
  useEffect(() => { const t = setInterval(() => data.reload(), 60_000); return () => clearInterval(t) }, [data.reload])

  const shift = (dir: number) => { const d = new Date(cursor); d.setDate(d.getDate() + dir * days); setCursor(d) }
  const label = view === 'week'
    ? `${weekStart.toLocaleDateString(getIntlLocale(), { day: 'numeric', month: 'short' })} – ${to.toLocaleDateString(getIntlLocale(), { day: 'numeric', month: 'short', year: 'numeric' })}`
    : weekStart.toLocaleDateString(getIntlLocale(), { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' })
  const isSpecialtyView = groupBySpecialty

  const patch = useCallback((id: number, body: any) => act.run(async () => {
    const r = await api<AgendaItem>(`/agenda/appointments/${id}`, { method: 'PATCH', json: body })
    data.reload()
    return r
  }), [act, data])

  const onMove = (item: AgendaItem, date: string, time: string) => {
    // Convert local date+time to UTC
    const localMs = new Date(`${date}T${time}:00`).getTime()
    const startUtc = new Date(localMs).toISOString().replace('.000Z', '+00:00')
    const body = { start: startUtc }
    act.run(async () => {
      try { await api(`/agenda/appointments/${item.id}`, { method: 'PATCH', json: body }) }
      catch (e: any) {
        if (!/ya tiene una cita/.test(e.message || '') || !(await confirmDialog(`${e.message}. ¿Encajar la cita encima de todos modos?`))) throw e
        await api(`/agenda/appointments/${item.id}`, { method: 'PATCH', json: { ...body, overlap: true } })
      }
      data.reload()
    })
  }

  return (
    <SidebarLayout title={title} subtitle={subtitle}
      rightActions={<div className="flex gap-2">
        {manage && data.data?.addons?.whatsapp && (
          <Link href={`/admin/whatsapp?day=${iso(view === 'day' ? weekStart : cursor)}${doctor ? '&doctor=' + doctor : ''}${specialty ? '&specialty=' + encodeURIComponent(specialty) : ''}`}>
            <Button size="sm" variant="secondary">💬 Recordar por WhatsApp</Button>
          </Link>
        )}
        <Button size="sm" variant="secondary" onClick={() => setBlocking({ date: iso(new Date()), time: '14:00' })}>Bloquear franja</Button>
        <Button size="sm" onClick={() => setCreate({ date: iso(new Date()), time: '09:00' })}><IconPlus className="w-4 h-4" />Nueva {clinicConfig.terminology.appointment.toLowerCase()}</Button>
      </div>}>
      <div className="flex flex-wrap items-center gap-3 mb-4">
        <div className="flex items-center gap-1">
          <Button size="sm" variant="secondary" onClick={() => shift(-1)}><IconChevronRight className="w-4 h-4 rotate-180" /></Button>
          <Button size="sm" variant="secondary" onClick={() => setCursor(new Date())}>Hoy</Button>
          <Button size="sm" variant="secondary" onClick={() => shift(1)}><IconChevronRight className="w-4 h-4" /></Button>
        </div>
        <div className="text-base font-semibold text-surface-900 capitalize">{label}</div>
        <div className="ml-auto flex items-center gap-3">
          {clinicConfig.isEnabled('agenda_by_chair') && (
            <div className="inline-flex rounded-lg border border-surface-300 overflow-hidden text-sm">
              {([['professional', 'Por profesional'], ['chair', 'Por gabinete']] as const).map(([value, label]) => (
                <button key={value} type="button" aria-pressed={resourceView === value} onClick={() => setResourceView(value)} className={`px-3 py-1.5 ${resourceView === value ? 'bg-brand-600 text-white' : 'bg-white text-surface-600 hover:bg-surface-50'}`}>{label}</button>
              ))}
            </div>
          )}
          <div className="inline-flex rounded-lg border border-surface-300 overflow-hidden text-sm">
            {([
              ['week', 'Semana'], ['day', 'Día']
            ] as const).map(([v, l]) => (
              <button key={v} onClick={() => setView(v)} className={`px-3 py-1.5 ${view === v ? 'bg-brand-600 text-white' : 'bg-white text-surface-600 hover:bg-surface-50'}`}>{l}</button>
            ))}
          </div>
          {manage && (
            <label className="flex items-center gap-2 text-sm text-surface-600 cursor-pointer select-none">
              <div className="relative">
                <input type="checkbox" checked={groupBySpecialty} onChange={(e) => setGroupBySpecialty(e.target.checked)} className="sr-only peer" />
                <div className="w-9 h-5 bg-surface-300 peer-checked:bg-brand-600 rounded-full transition-colors" />
                <div className="absolute left-0.5 top-0.5 w-4 h-4 bg-white rounded-full transition-transform peer-checked:translate-x-4" />
              </div>
              <span>Agrupar por especialidad</span>
            </label>
          )}
        </div>
      </div>
      {manage && (
        <div className="flex flex-wrap items-end gap-3 mb-4">
          <div className="relative w-full sm:w-72">
            <span className="block text-xs font-medium text-surface-500 mb-1 flex items-center justify-between">
              <span>Buscar paciente, teléfono o motivo</span>
              {pq.trim().length >= 2 && (
                <span className="text-xs text-brand-600 font-medium">{filteredItems.length} cita{filteredItems.length !== 1 ? 's' : ''}</span>
              )}
            </span>
            <input value={pq} onChange={(e) => setPq(e.target.value)} placeholder="Ej.: María, 655…, lunar" className="w-full px-3 py-2 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500" />
          </div>
          <div className="w-full sm:w-48">
            <Combobox label="Especialidad" options={specialties.map((s) => ({ value: s, label: s }))} value={specialty} emptyLabel="Todas"
              onChange={(v) => { setSpecialty(v); setDoctor('') }} placeholder="Todas" />
          </div>
          <div className="w-full sm:w-56">
            <Combobox label={clinicConfig.terminology.practitioner} options={doctors.map((d) => ({ value: String(d.id), label: d.name, sub: d.specialty || undefined }))} value={doctor} emptyLabel="Todos" onChange={setDoctor} placeholder="Todos" />
          </div>
          {(doctor || specialty || pq.trim().length >= 2) && <Button size="sm" variant="ghost" onClick={() => { setDoctor(''); setSpecialty(''); setPq('') }}>Quitar filtros</Button>}
        </div>
      )}
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {data.error && <Alert variant="error" className="mb-3">{data.error}</Alert>}
      {manage && !doctor && doctors.length > 1 && (
        <div className="flex flex-wrap gap-3 mb-3 text-xs text-surface-600">
          {doctors.map((d, i) => <span key={d.id} className="inline-flex items-center gap-1.5"><span className={`w-3 h-3 rounded-sm border-l-4 ${['bg-brand-100 border-brand-500','bg-success-100 border-success-500','bg-warning-100 border-warning-500','bg-danger-100 border-danger-400','bg-surface-200 border-surface-500'][i % 5]}`} />{d.name}</span>)}
        </div>
      )}

      {resourceView === 'chair' ? (
        <ChairView chairs={chairs} items={filteredItems} onSelect={setSel} />
      ) : isSpecialtyView ? (
        <SpecialtyView days={dayList} items={filteredItems} doctors={doctors} onSelect={setSel} />
      ) : (
        <>
          <WeekCalendar blocks={data.data?.blocks || []} onBlock={setBlock} weekStart={weekStart} days={days} items={filteredItems} startHour={cfg.start_hour} endHour={cfg.end_hour}
            slotMinutes={cfg.slot_minutes} colorByDoctor={manage && !doctor && doctors.length > 1} doctorIndex={doctorIndex}
            onSlot={(date, time) => setCreate({ date, time })} onSelect={setSel} onMove={onMove} />
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1 mt-3 text-xs text-surface-500">
            <span>Haz clic en un hueco para crear una cita · arrastra una cita para moverla · 💬 = recordatorio WhatsApp · € = facturada</span>
            <div className="flex flex-wrap items-center gap-2 ml-auto">
              <span className="font-medium text-surface-600">Estados:</span>
              <StatusBadge status="confirmed" />
              <StatusBadge status="waiting" />
              <StatusBadge status="in_progress" />
              <StatusBadge status="completed" />
              <StatusBadge status="cancelled" />
              <StatusBadge status="no_show" />
            </div>
          </div>
        </>
      )}

      {blocking && <BlockModal init={blocking} doctors={doctors} manage={manage} onClose={() => setBlocking(null)} onDone={() => { setBlocking(null); data.reload() }} />}
      <Modal open={!!block} onClose={() => setBlock(null)} title="Franja bloqueada">
        {block && (
          <div className="space-y-4 text-sm">
            <p><strong>{block.reason || 'Bloqueado'}</strong><br />{new Date(block.start).toLocaleString(getIntlLocale())} → {new Date(block.end).toLocaleString(getIntlLocale())}</p>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setBlock(null)}>Cerrar</Button>
              <Button variant="danger" onClick={() => act.run(async () => { await api(`/agenda/blocks/${block.id}`, { method: 'DELETE' }); setBlock(null); data.reload() })}>Quitar bloqueo</Button></div>
          </div>
        )}
      </Modal>
      {sel && <Details item={sel} doctors={doctors} addons={data.data?.addons || {}} locations={locations} chairs={chairs} agendaByChair={clinicConfig.isEnabled('agenda_by_chair')} multiSite={clinicConfig.isEnabled('multi_site')} practitionerLabel={clinicConfig.terminology.practitioner} workspaceLabel={clinicConfig.terminology.workspace} onClose={() => setSel(null)}
        onChanged={() => { setSel(null); data.reload() }} onReload={() => data.reload()} />}
      {create && <Create init={create} doctors={doctors} addons={data.data?.addons || {}} defaultDoctor={doctor} manage={manage} internalVideoAccess={internalVideoAccess} locations={locations} chairs={chairs} agendaByChair={clinicConfig.isEnabled('agenda_by_chair')} multiSite={clinicConfig.isEnabled('multi_site')} practitionerLabel={clinicConfig.terminology.practitioner} workspaceLabel={clinicConfig.terminology.workspace} appointmentLabel={clinicConfig.terminology.appointment}
        onClose={() => setCreate(null)} onDone={() => { setCreate(null); data.reload() }} />}
    </SidebarLayout>
  )
}

function Details({ item, doctors, addons, locations, chairs, agendaByChair, multiSite, practitionerLabel, workspaceLabel, onClose, onChanged, onReload }: { item: AgendaItem; doctors: any[]; addons: any; locations: any[]; chairs: any[]; agendaByChair: boolean; multiSite: boolean; practitionerLabel: string; workspaceLabel: string; onClose: () => void; onChanged: () => void; onReload: () => void }) {
  const { session } = useSession()
  const internalVideoAccess = !!session?.is_superuser || !!session?.support_access
  const act = useAction()
  const [msg, setMsg] = useState('')
  // Convert UTC start time to local for the datetime-local input
  const [when, setWhen] = useState(() => localDateTimeInput(item.start))
  const [doc, setDoc] = useState(String(item.doctor_id))
  const [wa, setWa] = useState(item.remind_whatsapp)
  const [dur, setDur] = useState(String(item.duration))
  const [locationId, setLocationId] = useState(item.location_id ? String(item.location_id) : '')
  const [chairId, setChairId] = useState(item.chair_id ? String(item.chair_id) : '')
  const [overlap, setOverlap] = useState(false)
  const manage = can(session, 'consultations.manage')
  const patch = (body: any) => act.run(async () => { await api(`/agenda/appointments/${item.id}`, { method: 'PATCH', json: body }); onChanged() })

  const appointmentChanged = when !== localDateTimeInput(item.start) || doc !== String(item.doctor_id) || dur !== String(item.duration) || chairId !== (item.chair_id ? String(item.chair_id) : '') || locationId !== (item.location_id ? String(item.location_id) : '')
  const hasChanges = appointmentChanged

  const saveChanges = () => act.run(async () => {
    if (appointmentChanged) {
      const localMs = new Date(when.replace('T', ' ')).getTime()
      const startUtc = new Date(localMs).toISOString().replace('.000Z', '+00:00')
      await api(`/agenda/appointments/${item.id}`, {
        method: 'PATCH',
        json: { start: startUtc, doctor_id: Number(doc), duration: Number(dur), overlap,
          ...(manage && (chairId !== (item.chair_id ? String(item.chair_id) : '') || locationId !== (item.location_id ? String(item.location_id) : ''))
            ? { location_id: locationId ? Number(locationId) : null, chair_id: agendaByChair ? (chairId ? Number(chairId) : null) : null }
            : {}) },
      })
    }
    onChanged()
  })

  return (
    <Modal open onClose={onClose} title={item.patient_name || 'Cita'}>
      <div className="space-y-4 text-sm">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        {msg && <Alert variant="success">{msg}</Alert>}

        {/* Header: doctor + status */}
        <div className="flex items-center justify-between">
          <div>
            <div className="font-medium text-surface-900">{item.doctor_name}</div>
            <div className="text-surface-500">{item.specialty}{item.reason ? ' · ' + item.reason : ''}</div>
          </div>
          <StatusBadge status={item.status} />
        </div>
        {(item.chair_id || item.location_id) && <div className="rounded-lg bg-surface-50 p-3 text-xs text-surface-600">{item.location_id ? `Sede ${locations.find((row) => row.id === item.location_id)?.name || item.location_id}` : ''}{item.chair_id ? ` · Sillón ${chairs.find((row) => row.id === item.chair_id)?.name || item.chair_id}` : ''}</div>}

        {/* Status flow buttons */}
        <div>
          <div className="font-medium text-surface-800 mb-2">Estado</div>
          <div className="flex flex-wrap gap-2">
            {STATUS_FLOW.filter(([s]) => s !== item.status).map(([s, l]) => (
              <Button key={s} size="sm" variant={s === 'cancelled' || s === 'no_show' ? 'ghost' : 'secondary'}
                disabled={act.busy} onClick={() => patch({ status: s })}>{l}</Button>
            ))}
          </div>
        </div>

        {/* Editable fields */}
        <div>
          <div className="font-medium text-surface-800 mb-2">Detalles</div>
          <div className="grid grid-cols-2 gap-3 items-end">
            <Input label="Fecha y hora" type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
            {manage ? <Select label={practitionerLabel} value={doc} onChange={(e) => setDoc(e.target.value)} options={doctors.map((d) => ({ value: String(d.id), label: d.name }))} /> : <div />}
          </div>
          <div className="grid grid-cols-2 gap-3 items-end mt-3">
            <Input label="Duración (min)" type="number" min={5} max={480} step={5} value={dur} onChange={(e) => setDur(e.target.value)} />
            <label className="flex items-center gap-2 text-xs pb-2"><input type="checkbox" checked={overlap} onChange={(e) => setOverlap(e.target.checked)} />Permitir solape</label>
          </div>
          {manage && (agendaByChair || multiSite) && <div className="grid grid-cols-2 gap-3 items-end mt-3">
            {(multiSite || agendaByChair) && <Select label="Sede" value={locationId} onChange={(e) => { setLocationId(e.target.value); setChairId('') }} options={[{ value: '', label: 'Sin asignar' }, ...locations.map((row) => ({ value: String(row.id), label: row.name }))]} />}
            {agendaByChair && <Select label={workspaceLabel} value={chairId} onChange={(e) => setChairId(e.target.value)} options={[{ value: '', label: 'Sin asignar' }, ...chairs.filter((row) => !locationId || String(row.location_id) === locationId).map((row) => ({ value: String(row.id), label: row.name }))]} />}
          </div>}
        </div>

        {/* WhatsApp reminder */}
        {item.type !== 'video' && addons.whatsapp && (
          <div className="flex items-center justify-between border-t border-surface-200 pt-3">
            <div>
              <div className="font-medium text-surface-800">Recordar por WhatsApp</div>
              <div className="text-xs text-surface-500">{item.patient_phone || 'Sin teléfono'}</div>
            </div>
            <div className="flex items-center gap-3">
              <Button size="sm" variant="ghost" disabled={!item.patient_phone || act.busy}
                onClick={() => act.run(async () => { await api(`/addons/whatsapp/send/${item.id}`, { method: 'POST' }); setMsg('WhatsApp añadido a la cola; se enviará desde el servidor.') })}>Enviar ahora</Button>
              <Toggle checked={wa} onChange={(v) => { setWa(v); patch({ remind_whatsapp: v }) }} label="WhatsApp" />
            </div>
          </div>
        )}

        {/* Payment status */}
        <div className="border-t border-surface-200 pt-3">
          <div className="font-medium text-surface-800 mb-2">Factura y cobro</div>
          {item.invoice_count ? (
            <div className="text-xs text-surface-600">
              Facturado: cobrado {money(item.invoice_collected_amount || 0)} · pendiente {money(item.invoice_balance_due || 0)}
            </div>
          ) : item.payment_method ? (
            <div className="text-xs text-surface-600">
              {item.payment_method === 'insurance' || item.payment_status !== 'completed'
                ? `Pendiente de cobro: ${PAYMENT_METHODS.find(([m]) => m === item.payment_method)?.[1] || item.payment_method}`
                : `Cobro registrado: ${PAYMENT_METHODS.find(([m]) => m === item.payment_method)?.[1] || item.payment_method}`}
              {item.payment_reference && ` · Ref. ${item.payment_reference}`}
            </div>
          ) : <div className="text-xs text-surface-500">Sin cobro registrado.</div>}
          {item.invoiced && can(session, 'billing.manage') && (
            <Link href="/admin/invoices"><Button size="sm" variant="secondary" className="mt-2">Ver facturas y registrar cobros</Button></Link>
          )}
        </div>

        {/* Invoicing */}
        {item.type !== 'video' && can(session, 'billing.manage') && !item.invoiced && item.price != null && (
          <div className="border-t border-surface-200 pt-3">
            <div className="font-medium text-surface-800 mb-2">Facturación</div>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" disabled={act.busy}
                onClick={() => act.run(async () => { const r = await api<any[]>(`/clinic/invoices/from-consultation/${item.id}`, { method: 'POST' }); setMsg(r.length ? 'Factura emitida: ' + r.map((i) => `${i.number} (${money(i.total)})${i.status === 'paid' && !i.total ? ' · bonificada' : ''}`).join(' + ') : 'Sesión descontada del bono del paciente.'); onReload() })}>
                Facturar {money(item.price)}</Button>
              {item.payment_method !== 'insurance' && <InvoiceAndPayModal consultationId={item.id} price={item.price} onMsg={setMsg} onReload={onReload} defaultMethod={item.payment_method || undefined} />}
            </div>
          </div>
        )}

        {/* Footer: actions */}
        <div className="border-t border-surface-200 pt-3 flex flex-col sm:flex-row gap-3 items-center justify-between">
          <div className="flex flex-wrap gap-2">
            {(can(session, 'clinical.read') || can(session, 'patients.read')) && (
              <Link href={`/doctor/patients/${item.patient_id}`}><Button size="sm" variant="secondary">Ficha del paciente</Button></Link>
            )}
            {internalVideoAccess && addons.video && item.type === 'video' && (
              <div className="flex flex-wrap gap-2">
                <Link href={`/video-room?consultation_id=${item.id}&participant=doctor`} target="_blank" rel="noreferrer"><Button size="sm" variant="secondary">Entrar como médico</Button></Link>
                <Link href={`/video-room?consultation_id=${item.id}&participant=patient`} target="_blank" rel="noreferrer"><Button size="sm" variant="secondary">Simular paciente</Button></Link>
              </div>
            )}
          </div>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose}>Cerrar</Button>
            <Button disabled={act.busy || !hasChanges} onClick={saveChanges}>Guardar cambios</Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}

function Create({ init, doctors, addons, defaultDoctor, manage, internalVideoAccess, locations, chairs, agendaByChair, multiSite, practitionerLabel, workspaceLabel, appointmentLabel, onClose, onDone }: { init: { date: string; time: string }; doctors: any[]; addons: any; defaultDoctor: string; manage: boolean; internalVideoAccess: boolean; locations: any[]; chairs: any[]; agendaByChair: boolean; multiSite: boolean; practitionerLabel: string; workspaceLabel: string; appointmentLabel: string; onClose: () => void; onDone: () => void }) {
  const patients = useLoad<any[]>('/admin/patients')
  const [f, setF] = useState({ patient_id: '', name: '', email: '', phone: '', phone_secondary: '', doctor_id: defaultDoctor || String(doctors[0]?.id || ''), date: init.date, time: init.time, duration: '', overlap: false, type: 'in_person', reason: '', wa: !!addons.whatsapp, location_id: '', chair_id: '' })
  const [newPatient, setNewPatient] = useState(false)
  const [spec, setSpec] = useState('')
  const specs = Array.from(new Set(doctors.map((d) => d.specialty).filter(Boolean))) as string[]
  const visibleDoctors = spec ? doctors.filter((d) => d.specialty === spec) : doctors
  const act = useAction()

  const submit = () => act.run(async () => {
    // Convert local date+time to UTC ISO string so the backend (PostgreSQL UTC) stores the correct moment
    const localMs = new Date(`${f.date}T${f.time}:00`).getTime()
    const startUtc = new Date(localMs).toISOString().replace('.000Z', '+00:00')
    await api('/agenda/appointments', { method: 'POST', json: {
      doctor_id: manage ? Number(f.doctor_id) : undefined, patient_id: newPatient ? undefined : Number(f.patient_id),
      patient_name: newPatient ? f.name : undefined, patient_email: newPatient ? f.email : undefined, patient_phone: newPatient ? f.phone || undefined : undefined,
      patient_phone_secondary: newPatient ? f.phone_secondary || undefined : undefined,
      start: startUtc, duration: f.duration ? Number(f.duration) : undefined, overlap: f.overlap, type: f.type, reason: f.reason || undefined, remind_whatsapp: f.type !== 'video' && addons.whatsapp && f.wa,
      location_id: f.location_id ? Number(f.location_id) : undefined, chair_id: f.chair_id ? Number(f.chair_id) : undefined,
    } })
    onDone()
  })

  return (
    <Modal open onClose={onClose} title={`Nueva ${appointmentLabel.toLowerCase()}`}>
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        <div>
          {!newPatient ? (
            <Combobox label="Paciente (escribe para buscar)" value={f.patient_id} onChange={(v) => setF({ ...f, patient_id: v })} placeholder="Nombre, email o teléfono"
              options={(patients.data || []).map((p: any) => ({ value: String(p.id), label: p.full_name || p.email, sub: [p.email, p.phone, p.phone_secondary && `Secundario: ${p.phone_secondary}`].filter(Boolean).join(' · ') }))} />
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <Input label="Nombre" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
              <Input label="Email" type="email" value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} />
              <Input label="Teléfono principal" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} />
              <Input label="Teléfono secundario (opcional)" value={f.phone_secondary} onChange={(e) => setF({ ...f, phone_secondary: e.target.value })} />
            </div>
          )}
          <button className="text-xs text-brand-600 mt-1" onClick={() => setNewPatient(!newPatient)}>{newPatient ? 'Elegir paciente existente' : '+ Paciente nuevo'}</button>
        </div>
        {manage && (
          <div className="grid grid-cols-3 gap-3">
            <Combobox label="Especialidad" options={specs.map((s) => ({ value: s, label: s }))} value={spec} emptyLabel="Todas" onChange={(v) => { setSpec(v); if (v && doctors.find((d) => String(d.id) === f.doctor_id)?.specialty !== v) setF({ ...f, doctor_id: '' }) }} placeholder="Todas" />
            <div className="col-span-2"><Combobox label={practitionerLabel} value={f.doctor_id} onChange={(v) => setF({ ...f, doctor_id: v })} placeholder={`Buscar ${practitionerLabel.toLowerCase()}`}
              options={visibleDoctors.map((d) => ({ value: String(d.id), label: d.name, sub: d.specialty || undefined }))} /></div>
          </div>
        )}
        <div className="grid grid-cols-3 gap-3">
          <Input label="Día" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
          <Input label="Hora" type="time" step={300} value={f.time} onChange={(e) => setF({ ...f, time: e.target.value })} />
          <Input label="Duración (min)" type="number" min={5} max={480} step={5} placeholder="30" value={f.duration} onChange={(e) => setF({ ...f, duration: e.target.value })} />
          <Select label="Tipo" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value, wa: e.target.value === 'video' ? false : f.wa })} options={[{ value: 'in_person', label: 'Presencial' }, { value: 'phone', label: 'Teléfono' }, ...(internalVideoAccess && addons.video ? [{ value: 'video', label: 'Cita interna (solo soporte)' }] : [])]} />
        </div>
        {(agendaByChair || multiSite) && f.type !== 'video' && manage && <div className="grid grid-cols-2 gap-3">
          {(multiSite || agendaByChair) && <Select label="Sede" value={f.location_id} onChange={(e) => setF({ ...f, location_id: e.target.value, chair_id: '' })} options={[{ value: '', label: 'Sin asignar' }, ...locations.map((row) => ({ value: String(row.id), label: row.name }))]} />}
          {agendaByChair && <Select label={workspaceLabel} value={f.chair_id} onChange={(e) => setF({ ...f, chair_id: e.target.value })} options={[{ value: '', label: 'Sin asignar' }, ...chairs.filter((row) => !f.location_id || String(row.location_id) === f.location_id).map((row) => ({ value: String(row.id), label: row.name }))]} />}
        </div>}
        <Input label="Motivo" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
        {f.type !== 'video' && <p className="text-xs text-surface-500">El cobro se registra cuando la cita tenga un importe configurado.</p>}
        <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.overlap} onChange={(e) => setF({ ...f, overlap: e.target.checked })} />Encajar aunque se solape con otra cita del médico</label>
        {f.type !== 'video' && addons.whatsapp && <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={f.wa} onChange={(e) => setF({ ...f, wa: e.target.checked })} />Recordar por WhatsApp</label>}
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancelar</Button>
          <Button onClick={submit} disabled={act.busy || (newPatient ? !f.name || !f.email || (Boolean(f.phone_secondary.trim()) && !f.phone.trim()) : !f.patient_id) || (manage && !f.doctor_id)}>Crear {appointmentLabel.toLowerCase()}</Button></div>
      </div>
    </Modal>
  )
}

/** Specialty view: for each day, show a table grouped by specialty with doctors and their appointments. */
function SpecialtyView({ days, items, doctors, onSelect }: { days: Date[]; items: AgendaItem[]; doctors: any[]; onSelect: (item: AgendaItem) => void }) {
  const todayIso = iso(new Date())
  const DAYS = ['Lunes', 'Martes', 'Miércoles', 'Jueves', 'Viernes', 'Sábado', 'Domingo']

  // group doctors by specialty
  const bySpecialty = useMemo(() => {
    const m: Record<string, any[]> = {}
    doctors.forEach((d) => {
      const spec = d.specialty || 'Sin especialidad'
      ;(m[spec] ||= []).push(d)
    })
    return m
  }, [doctors])

  // get all specialties (sorted), filtered by current filters
  const allSpecialties = Object.keys(bySpecialty).sort()

  // group items by local date (backend returns UTC timestamps)
  const byDay = useMemo(() => {
    const m: Record<string, AgendaItem[]> = {}
    items.forEach((it) => {
      const d = new Date(it.start)
      const dayKey = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
      ;(m[dayKey] ||= []).push(it)
    })
    return m
  }, [items])

  return (
    <div data-testid="agenda-specialty-view" className="bg-white rounded-xl border border-surface-200 overflow-hidden">
      <div>
        {days.map((d) => {
          const dayKey = iso(d)
          const isToday = dayKey === todayIso
          const dayItems = byDay[dayKey] || []
          const daySpecialties = new Set(dayItems.map((it) => it.specialty || 'Sin especialidad'))

          return (
            <div key={dayKey} className={`border-b border-surface-200 last:border-b-0 ${isToday ? 'bg-brand-50/30' : ''}`}>
              {/* Day header */}
              <div className="bg-surface-50 border-b border-surface-200 px-4 py-2 flex items-center gap-3">
                {isToday && <span className="w-2 h-2 rounded-full bg-brand-600" />}
                <span className="text-sm font-semibold text-surface-900 capitalize">{DAYS[(d.getDay() + 6) % 7]}</span>
                <span className="text-sm text-surface-500">{d.getDate()} {d.toLocaleDateString(getIntlLocale(), { month: 'long' })}</span>
                <span className="ml-auto text-xs text-surface-500 dark:text-surface-400">{dayItems.length} citas</span>
              </div>

              {/* Specialty table */}
              <div className="overflow-x-auto">
                <div className="inline-grid min-w-full" style={{ gridTemplateColumns: `repeat(${allSpecialties.length}, minmax(200px, 1fr))` }}>
                  {/* Specialty headers */}
                  {allSpecialties.map((spec) => {
                    const specDoctors = bySpecialty[spec]
                    const hasAppointments = daySpecialties.has(spec)
                    return (
                      <div key={spec} className={`border-b border-surface-200 px-3 py-2 ${hasAppointments ? 'bg-surface-50' : 'bg-surface-50/50'}`}>
                        <div className="text-xs font-semibold text-surface-700 truncate">{spec}</div>
                        <div className="text-[11px] text-surface-500 dark:text-surface-400">{specDoctors.length} médico{specDoctors.length > 1 ? 's' : ''}</div>
                      </div>
                    )
                  })}

                  {/* Doctor rows */}
                  {allSpecialties.map((spec) => {
                    const specDoctors = bySpecialty[spec]
                    return (
                      <div key={'doc-' + spec} className="border-b border-surface-100 py-1 px-3 min-h-[80px]">
                        {specDoctors.map((doc) => {
                          const docItems = dayItems.filter((it) => it.doctor_id === doc.id)
                          return (
                            <div key={doc.id} className="mb-2 last:mb-0">
                              <div className="flex items-center gap-1.5 mb-1">
                                <div className="w-5 h-5 rounded-full bg-brand-100 text-brand-700 flex items-center justify-center text-[10px] font-semibold flex-shrink-0">
                                  {doc.name?.charAt(0)?.toUpperCase() || '?'}
                                </div>
                                <span className="text-xs font-medium text-surface-700 truncate">{doc.name}</span>
                              </div>
                              {docItems.length > 0 && (
                                <div className="space-y-0.5">
                                  {docItems.map((item) => (
                                    <button
                                      key={item.id}
                                      onClick={(e) => { e.stopPropagation(); onSelect(item) }}
                                      className="w-full text-left px-2 py-1 rounded bg-surface-50 hover:bg-brand-50 border border-surface-200 hover:border-brand-300 text-[11px] transition-colors"
                                    >
                                      <div className="flex items-center gap-1.5">
                                        <span className="font-medium text-surface-900">{new Date(item.start).toTimeString().slice(0, 5)}</span>
                                        <StatusBadge status={item.status} />
                                      </div>
                                      <div className="text-surface-600 truncate">{item.patient_name}</div>
                                      {item.reason && <div className="text-surface-500 dark:text-surface-400 truncate">{item.reason}</div>}
                                    </button>
                                  ))}
                                </div>
                              )}
                            </div>
                          )
                        })}
                      </div>
                    )
                  })}
                </div>
              </div>
            </div>
          )
        })}
      </div>
    </div>
  )
}

function ChairView({ chairs, items, onSelect }: { chairs: any[]; items: AgendaItem[]; onSelect: (item: AgendaItem) => void }) {
  const grouped = chairs.map((chair) => ({
    ...chair,
    items: items.filter((item) => item.chair_id === chair.id),
  }))
  const unassigned = items.filter((item) => !item.chair_id)
  if (unassigned.length) grouped.push({ id: 0, name: 'Sin gabinete', location_name: '', items: unassigned })

  if (!grouped.length) {
    return <div className="rounded-xl border border-dashed border-surface-300 bg-white p-8 text-center text-sm text-surface-500">No hay gabinetes activos para esta sede. Un administrador puede añadirlos en Configuración.</div>
  }

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3" data-testid="agenda-by-chair">
      {grouped.map((chair) => (
        <section key={chair.id} className="min-h-64 rounded-xl border border-surface-200 bg-white p-4">
          <div className="mb-3 border-b border-surface-100 pb-3">
            <h3 className="font-semibold text-surface-900">{chair.name}</h3>
            {chair.location_name && <p className="text-xs text-surface-500">{chair.location_name}</p>}
          </div>
          {!chair.items.length ? <p className="text-sm text-surface-400">Sin citas en el periodo.</p> : (
            <div className="space-y-2">
              {[...chair.items].sort((a: AgendaItem, b: AgendaItem) => a.start.localeCompare(b.start)).map((item: AgendaItem) => (
                <button key={item.id} type="button" onClick={() => onSelect(item)} className="w-full rounded-lg border border-surface-200 bg-surface-50 p-3 text-left hover:border-brand-300 hover:bg-brand-50">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-surface-900">{new Date(item.start).toLocaleDateString(getIntlLocale(), { weekday: 'short', day: 'numeric', month: 'short' })} · {new Date(item.start).toLocaleTimeString(getIntlLocale(), { hour: '2-digit', minute: '2-digit' })}</span>
                    <StatusBadge status={item.status} />
                  </div>
                  <p className="mt-1 truncate text-sm text-surface-700">{item.patient_name || 'Paciente'} · {item.doctor_name || 'Profesional'}</p>
                  {item.reason && <p className="truncate text-xs text-surface-500">{item.reason}</p>}
                </button>
              ))}
            </div>
          )}
        </section>
      ))}
    </div>
  )
}

function InvoiceAndPayModal({ consultationId, price, onMsg, onReload, defaultMethod }: { consultationId: number; price: number; onMsg: (m: string) => void; onReload: () => void; defaultMethod?: string }) {
  const [open, setOpen] = useState(false)
  const [method, setMethod] = useState(defaultMethod && defaultMethod !== 'insurance' ? defaultMethod : 'cash')
  const [priceOverride, setPriceOverride] = useState('')
  const [notes, setNotes] = useState('')
  const [reference, setReference] = useState('')
  const act = useAction()

  const submit = () => act.run(async () => {
    const body: any = { method }
    if (priceOverride) body.price_override = parseFloat(priceOverride)
    if (notes) body.notes = notes
    if ((method === 'card' || method === 'transfer') && reference) body.reference = reference
    const r = await api(`/clinic/consultations/${consultationId}/invoice-and-pay`, { method: 'POST', json: body })
    onMsg(`${r.number} cobrada: ${money(r.total)} (${PAYMENT_METHODS.find(([m]) => m === method)?.[1] || method})`)
    onReload()
    // Redirect to the newly created invoice detail page
    window.location.href = `/admin/invoices/${r.id}`
  })

  return (
    <>
      <Button size="sm" variant="primary" onClick={() => setOpen(true)}>Facturar y cobrar</Button>
      <Modal open={open} onClose={() => setOpen(false)} title="Facturar y cobrar">
        <div className="space-y-4 text-sm">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <div className="font-medium text-surface-800">Importe: {money(price)}</div>
          <Input label="Importe personalizado (opcional)" type="number" step="0.01" min="0"
            value={priceOverride} onChange={(e) => setPriceOverride(e.target.value)}
            placeholder={money(price)} />
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">Método de cobro</label>
            <div className="flex flex-wrap gap-2">
              {PAYMENT_METHODS.filter(([m]) => m !== 'insurance').map(([m, label, emoji]) => (
                <Button key={m} size="sm" variant={method === m ? 'primary' : 'ghost'}
                  onClick={() => { setMethod(m); if (m === 'cash') setReference('') }}>{emoji} {label}</Button>
              ))}
            </div>
          </div>
          {(method === 'card' || method === 'transfer') && (
            <Input label="Referencia del terminal o banco *" value={reference} onChange={(e) => setReference(e.target.value)} placeholder="Nº de operación o referencia" />
          )}
          <Textarea label="Notas (opcional)" value={notes} onChange={(e) => setNotes(e.target.value)} rows={2} />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button>
            <Button onClick={submit} disabled={act.busy || ((method === 'card' || method === 'transfer') && !reference.trim())}>Confirmar cobro</Button>
          </div>
        </div>
      </Modal>
    </>
  )
}

function BlockModal({ init, doctors, manage, onClose, onDone }: { init: { date: string; time: string }; doctors: any[]; manage: boolean; onClose: () => void; onDone: () => void }) {
  const [f, setF] = useState({ doctor: manage ? 'all' : '', date: init.date, from: init.time, to: '15:00', reason: 'Comida' })
  const act = useAction()
  const submit = () => act.run(async () => {
    await api('/agenda/blocks', { method: 'POST', json: { doctor_id: manage && f.doctor !== 'all' ? Number(f.doctor) : manage ? null : undefined, start: `${f.date}T${f.from}:00`, end: `${f.date}T${f.to}:00`, reason: f.reason } })
    onDone()
  })
  return (
    <Modal open onClose={onClose} title="Bloquear franja">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        {manage && <Select label="Aplica a" value={f.doctor} onChange={(e) => setF({ ...f, doctor: e.target.value })} options={[{ value: 'all', label: 'Toda la clínica' }, ...doctors.map((d) => ({ value: String(d.id), label: d.name }))]} />}
        <div className="grid grid-cols-3 gap-3">
          <Input label="Día" type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} />
          <Input label="Desde" type="time" value={f.from} onChange={(e) => setF({ ...f, from: e.target.value })} />
          <Input label="Hasta" type="time" value={f.to} onChange={(e) => setF({ ...f, to: e.target.value })} />
        </div>
        <Input label="Motivo" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
        <p className="text-xs text-surface-500">Nadie podrá dar citas en esa franja ni se ofrecerá como hueco libre en la reserva online.</p>
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancelar</Button><Button onClick={submit} disabled={act.busy}>Bloquear</Button></div>
      </div>
    </Modal>
  )
}
