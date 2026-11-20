'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Select, Spinner, StatusBadge, inputCls } from '@/components/ui/components'
import { IconAlertTriangle, IconPlus } from '@/components/ui/icons'
import { api, fmtDate, fmtDateTime, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { NewPrescription } from './NewPrescription'
import SignaturePad from '@/components/ui/SignaturePad'

/** First thing the doctor sees: allergies, current medication, recent visits, insurance, active prescriptions. */
export function SummaryAlerts({ patientId }: { patientId: number }) {
  const { data: s, loading } = useLoad<any>(`/doctor/patients/${patientId}/summary`)
  if (loading) return <Spinner />
  if (!s) return null
  const noAllergy = !s.allergies || /sin alergias|ninguna|no conocidas/i.test(s.allergies)
  return (
    <div className="space-y-4 mb-6">
      <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 ${noAllergy ? 'bg-success-50 border-success-200' : 'bg-danger-50 border-danger-200'}`}>
        <IconAlertTriangle className={`w-5 h-5 mt-0.5 ${noAllergy ? 'text-success-600' : 'text-danger-600'}`} />
        <div className="text-sm">
          <div className={`font-semibold ${noAllergy ? 'text-success-800' : 'text-danger-800'}`}>Alergias</div>
          <div className={noAllergy ? 'text-success-700' : 'text-danger-700'}>{s.allergies || 'Sin alergias registradas'}</div>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Medicación actual</h3><p className="text-sm text-surface-600 whitespace-pre-wrap">{s.medications || 'Ninguna registrada'}</p></Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Seguro</h3>
          {s.insurances.length ? s.insurances.map((i: any) => <div key={i.id} className="text-sm text-surface-600">{i.provider_name} · {i.coverage_percentage}%</div>) : <p className="text-sm text-surface-500">Paciente privado</p>}</Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Recetas activas</h3>
          {s.active_prescriptions.length ? s.active_prescriptions.map((p: any) => <div key={p.id} className="text-sm text-surface-600">{fmtDate(p.date)}: {p.items.join(', ')}</div>) : <p className="text-sm text-surface-500">Ninguna</p>}</Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Últimas visitas</h3>
          {s.recent_visits.length ? s.recent_visits.map((v: any) => <div key={v.id} className="text-sm text-surface-600 flex justify-between gap-2"><span>{fmtDateTime(v.scheduled_at)}</span><StatusBadge status={v.status} /></div>) : <p className="text-sm text-surface-500">Sin visitas</p>}</Card>
      </div>
      {!s.consents.includes('data_processing') && <Alert variant="warning">Este paciente no tiene registrado el consentimiento de tratamiento de datos (RGPD). Regístralo en la pestaña “Seguro y consentimientos”.</Alert>}
    </div>
  )
}

export function PatientPrescriptions({ patientId }: { patientId: number }) {
  const list = useLoad<any[]>(`/prescriptions/patient/${patientId}`)
  const [modal, setModal] = useState(false)
  const act = useAction()
  const cancel = (id: number) => confirm('¿Anular esta receta?') && act.run(async () => { await api(`/prescriptions/${id}/cancel`, { method: 'POST' }); list.reload() })
  return (
    <Card>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-surface-900">Recetas</h3>
        <Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva receta</Button>
      </div>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {list.loading ? <Spinner /> : (list.data || []).length === 0 ? <EmptyState title="Sin recetas" description="Las recetas emitidas a este paciente aparecerán aquí." /> : (
        <ul className="space-y-3">
          {list.data!.map((p) => (
            <li key={p.id} className="border border-surface-200 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <div className="text-sm font-medium text-surface-800">{fmtDate(p.prescription_date)} · {p.doctor_name} {p.status === 'cancelled' && <Badge variant="neutral">Anulada</Badge>}</div>
                <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => openFile(`/prescriptions/${p.id}/pdf`)}>PDF</Button>{p.status === 'active' && <Button size="sm" variant="ghost" onClick={() => cancel(p.id)}>Anular</Button>}</div>
              </div>
              {p.diagnosis && <div className="text-xs text-surface-500 mt-1">{p.diagnosis}</div>}
              <ul className="mt-2 text-sm text-surface-600 list-disc pl-5">{p.items.map((i: any, k: number) => <li key={k}>{i.medication_name} {i.dosage} — {i.frequency}{i.duration && ` (${i.duration})`}</li>)}</ul>
            </li>
          ))}
        </ul>
      )}
      {modal && <NewPrescription patientId={patientId} onClose={() => setModal(false)} onDone={() => { setModal(false); list.reload() }} />}
    </Card>
  )
}

const DOC_TYPES: [string, string][] = [['sick_leave', 'Parte de baja'], ['attendance', 'Certificado de asistencia'], ['report', 'Informe médico'], ['other', 'Otro documento']]

/** Clinical documents: sick leave, attendance certificate, medical report (PDF with clinic logo + signature). */
export function PatientDocuments({ patientId }: { patientId: number }) {
  const docs = useLoad<any[]>(`/documents/patient/${patientId}`)
  const templates = useLoad<any[]>('/documents/templates')
  const [open, setOpen] = useState(false)
  const [f, setF] = useState({ doc_type: 'attendance', template_id: '', title: '', body: '', valid_from: new Date().toISOString().slice(0, 10), valid_to: '' })
  const [sig, setSig] = useState<string | null>(null)
  const act = useAction()

  const pick = (type: string, tid?: string) => {
    const t = (templates.data || []).find((x) => (tid ? String(x.id) === tid : x.doc_type === type))
    setF((p) => ({ ...p, doc_type: type, template_id: t ? String(t.id) : '', title: t?.name || '', body: t?.body || '' }))
  }
  const start = () => { pick('attendance'); setOpen(true) }
  const submit = () => act.run(async () => {
    const d = await api<any>('/documents', { method: 'POST', json: {
      patient_id: patientId, doc_type: f.doc_type, title: f.title || null, body: f.body, valid_from: f.valid_from || null, valid_to: f.valid_to || null, patient_signature: sig } })
    setOpen(false)
    setSig(null)
    docs.reload()
    openFile(`/documents/${d.id}/pdf`)
  })
  const cancel = (id: number) => confirm('¿Anular este documento?') && act.run(async () => { await api(`/documents/${id}/cancel`, { method: 'POST' }); docs.reload() })

  return (
    <Card>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-surface-900">Documentos clínicos</h3>
        <Button size="sm" onClick={start}><IconPlus className="w-4 h-4" />Nuevo documento</Button>
      </div>
      {act.error && !open && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {docs.loading ? <Spinner /> : (docs.data || []).length === 0 ? <EmptyState title="Sin documentos" description="Partes de baja, certificados de asistencia e informes médicos aparecerán aquí." /> : (
        <ul className="divide-y divide-surface-100">
          {docs.data!.map((d) => (
            <li key={d.id} className="py-3 flex items-center justify-between text-sm">
              <div><div className="font-medium text-surface-900">{d.title} {d.status === 'cancelled' && <Badge>Anulado</Badge>}</div>
                <div className="text-xs text-surface-500">{d.number} · {d.type_label} · {fmtDate(d.created_at)} · {d.doctor_name}</div></div>
              <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => openFile(`/documents/${d.id}/pdf`)}>PDF</Button>{d.status === 'issued' && <Button size="sm" variant="ghost" onClick={() => cancel(d.id)}>Anular</Button>}</div>
            </li>
          ))}
        </ul>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Nuevo documento">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Select label="Tipo" value={f.doc_type} onChange={(e) => pick(e.target.value)} options={DOC_TYPES.map(([value, label]) => ({ value, label }))} />
          <Input label="Título" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label={f.doc_type === 'sick_leave' ? 'Baja desde' : 'Fecha'} type="date" value={f.valid_from} onChange={(e) => setF({ ...f, valid_from: e.target.value })} />
            {f.doc_type === 'sick_leave' && <Input label="Revisión / hasta" type="date" value={f.valid_to} onChange={(e) => setF({ ...f, valid_to: e.target.value })} />}
          </div>
          <Field label="Texto" hint="Variables: {paciente} {nif} {medico} {colegiado} {clinica} {fecha} {desde} {hasta}">
            <textarea className={inputCls} rows={9} value={f.body} onChange={(e) => setF({ ...f, body: e.target.value })} />
          </Field>
          <SignaturePad onChange={setSig} height={110} />
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button><Button onClick={submit} disabled={act.busy || !f.body}>Emitir y abrir PDF</Button></div>
        </div>
      </Modal>
    </Card>
  )
}
