'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Select, Spinner, StatusBadge, inputCls } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDate, fmtDateTime, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import SignaturePad from '@/components/ui/SignaturePad'
import { confirmDialog } from '@/components/ui/confirm'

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
  const cancel = async (id: number) => (await confirmDialog('¿Anular este documento?')) && act.run(async () => { await api(`/documents/${id}/cancel`, { method: 'POST' }); docs.reload() })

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
