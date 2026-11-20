'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Modal, Select, Spinner, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDateTime, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

const STATUSES = [
  ['pending', 'Pendiente'], ['confirmed', 'Confirmada'], ['waiting', 'En espera'], ['in_progress', 'En curso'],
  ['completed', 'Completada'], ['cancelled', 'Cancelada'], ['no_show', 'No asistió'],
]
const TYPES = [['video', 'Videoconsulta'], ['in_person', 'Presencial'], ['phone', 'Teléfono']]
const today = () => new Date().toISOString().slice(0, 10)

export default function AdminConsultationsPage() {
  const { session } = useSession()
  const [day, setDay] = useState(today())
  const [doctor, setDoctor] = useState('')
  const [status, setStatus] = useState('')
  const qs = new URLSearchParams({ ...(day && { day }), ...(doctor && { doctor_id: doctor }), ...(status && { status_filter: status }) }).toString()
  const list = useLoad<any[]>(`/admin/consultations?${qs}`)
  const doctors = useLoad<any[]>('/admin/medical-professionals')
  const [modal, setModal] = useState(false)
  const act = useAction()
  const [notice, setNotice] = useState('')

  const setSt = (c: any, st: string) => act.run(async () => { await api(`/admin/consultations/${c.id}`, { method: 'PATCH', json: { status: st } }); list.reload() })
  const invoice = (c: any) => act.run(async () => {
    const r = await api<any[]>(`/clinic/invoices/from-consultation/${c.id}`, { method: 'POST' })
    setNotice(`Factura emitida: ${r.map((i) => `${i.number} (${money(i.total)})`).join(' + ')}`)
  })

  return (
    <SidebarLayout title="Citas de la clínica" subtitle="Agenda de todos los profesionales"
      rightActions={<Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva cita</Button>}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {notice && <Alert variant="success" className="mb-4">{notice} · <Link href="/admin/invoices" className="underline">ver facturas</Link></Alert>}
      <div className="flex flex-wrap gap-3 items-end mb-4">
        <div className="w-44"><Input label="Día" type="date" value={day} onChange={(e) => setDay(e.target.value)} /></div>
        <div className="w-56"><Select label="Médico" value={doctor} onChange={(e) => setDoctor(e.target.value)} options={[{ value: '', label: 'Todos' }, ...(doctors.data || []).map((d) => ({ value: String(d.id), label: d.full_name || d.email }))]} /></div>
        <div className="w-44"><Select label="Estado" value={status} onChange={(e) => setStatus(e.target.value)} options={[{ value: '', label: 'Todos' }, ...STATUSES.map(([v, l]) => ({ value: v, label: l }))]} /></div>
        <Button variant="ghost" size="sm" onClick={() => setDay('')}>Ver todos los días</Button>
      </div>
      <Card padding={false}>
        {list.loading ? <Spinner /> : (
          <Table head={['Hora', 'Paciente', 'Médico', 'Tipo', { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin citas" description="No hay citas con estos filtros." />}>
            {(list.data || []).map((c) => (
              <Tr key={c.id}>
                <Td className="whitespace-nowrap">{fmtDateTime(c.scheduled_at)}</Td>
                <Td><Link href={`/admin/patients/${c.patient_id}`} className="font-medium text-brand-600 hover:underline">{c.patient?.full_name || c.patient?.email}</Link><div className="text-xs text-surface-500">{c.reason_for_visit}</div></Td>
                <Td>{c.doctor?.full_name}<div className="text-xs text-surface-500">{c.specialty}</div></Td>
                <Td>{TYPES.find(([v]) => v === c.consultation_type)?.[1] || c.consultation_type}</Td>
                <Td center>
                  <select value={c.status} onChange={(e) => setSt(c, e.target.value)} className="text-xs border border-surface-200 rounded-md px-2 py-1 bg-white">
                    {STATUSES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
                  </select>
                </Td>
                <Td right>
                  <div className="flex gap-2 justify-end">
                    {c.jitsi_room_url && c.consultation_type === 'video' && <a href={c.jitsi_room_url} target="_blank" rel="noreferrer"><Button size="sm" variant="ghost">Sala</Button></a>}
                    {can(session, 'billing.manage') && <Button size="sm" variant="secondary" onClick={() => invoice(c)} disabled={act.busy}>Facturar</Button>}
                  </div>
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      {modal && <NewAppointment doctors={doctors.data || []} onClose={() => setModal(false)} onDone={() => { setModal(false); list.reload() }} />}
    </SidebarLayout>
  )
}

function NewAppointment({ doctors, onClose, onDone }: { doctors: any[]; onClose: () => void; onDone: () => void }) {
  const patients = useLoad<any[]>('/admin/patients')
  const services = useLoad<any[]>('/clinic/services')
  const [f, setF] = useState({ patient_id: '', doctor_id: '', service_id: '', type: 'video', when: '', reason: '' })
  const act = useAction()
  const doc = doctors.find((d) => String(d.id) === f.doctor_id)

  const submit = () => act.run(async () => {
    const svc = services.data?.find((s) => String(s.id) === f.service_id)
    await api('/consultations', { method: 'POST', json: {
      patient_id: Number(f.patient_id), doctor_id: Number(f.doctor_id), consultation_type: f.type,
      specialty: doc?.specialty || 'Medicina general', reason_for_visit: f.reason || null,
      scheduled_at: new Date(f.when).toISOString().slice(0, 19), duration_minutes: svc?.duration_minutes || 30,
      service_id: svc ? svc.id : null,
    } })
    onDone()
  })

  return (
    <Modal open onClose={onClose} title="Nueva cita">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        <Select label="Paciente" value={f.patient_id} onChange={(e) => setF({ ...f, patient_id: e.target.value })} options={[{ value: '', label: 'Selecciona…' }, ...(patients.data || []).map((p) => ({ value: String(p.id), label: p.full_name || p.email }))]} />
        <Select label="Médico" value={f.doctor_id} onChange={(e) => setF({ ...f, doctor_id: e.target.value })} options={[{ value: '', label: 'Selecciona…' }, ...doctors.filter((d) => d.is_active).map((d) => ({ value: String(d.id), label: `${d.full_name} — ${d.specialty || ''}` }))]} />
        <Select label="Servicio / tarifa" value={f.service_id} onChange={(e) => setF({ ...f, service_id: e.target.value })} options={[{ value: '', label: 'Sin tarifa' }, ...(services.data || []).filter((s) => s.is_active).map((s) => ({ value: String(s.id), label: `${s.name} — ${money(s.price)}` }))]} />
        <div className="grid grid-cols-2 gap-3">
          <Input label="Fecha y hora" type="datetime-local" value={f.when} onChange={(e) => setF({ ...f, when: e.target.value })} />
          <Select label="Tipo" value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })} options={TYPES.map(([value, label]) => ({ value, label }))} />
        </div>
        <Input label="Motivo" value={f.reason} onChange={(e) => setF({ ...f, reason: e.target.value })} />
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancelar</Button><Button onClick={submit} disabled={act.busy || !f.patient_id || !f.doctor_id || !f.when}>Crear cita</Button></div>
      </div>
    </Modal>
  )
}
