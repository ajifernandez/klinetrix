'use client'

import Link from 'next/link'
import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Select, Spinner, Table, Td, Tr, inputCls } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDate, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { confirmDialog } from '@/components/ui/confirm'

const TYPES: [string, string][] = [['sick_leave', 'Parte de baja'], ['attendance', 'Certificado de asistencia'], ['report', 'Informe médico'], ['other', 'Otro documento']]

export default function DocumentsPage() {
  const [tab, setTab] = useState<'docs' | 'templates'>('docs')
  const docs = useLoad<any[]>('/documents?limit=300')
  const tpls = useLoad<any[]>('/documents/templates')
  const [q, setQ] = useState('')
  const [edit, setEdit] = useState<any>(null)
  const act = useAction()
  const rows = (docs.data || []).filter((d) => `${d.patient_name} ${d.title} ${d.number}`.toLowerCase().includes(q.toLowerCase()))

  const save = () => act.run(async () => {
    const body = { doc_type: edit.doc_type, name: edit.name, body: edit.body }
    await api(edit.id ? `/documents/templates/${edit.id}` : '/documents/templates', { method: edit.id ? 'PUT' : 'POST', json: body })
    setEdit(null)
    tpls.reload()
  })
  const del = async (t: any) => (await confirmDialog(`¿Borrar la plantilla «${t.name}»?`)) && act.run(async () => { await api(`/documents/templates/${t.id}`, { method: 'DELETE' }); tpls.reload() })

  return (
    <SidebarLayout title="Documentos clínicos" subtitle="Partes de baja, certificados e informes con el logo de la clínica"
      rightActions={tab === 'templates' && <Button size="sm" onClick={() => setEdit({ doc_type: 'report', name: '', body: '' })}><IconPlus className="w-4 h-4" />Nueva plantilla</Button>}>
      <div className="flex gap-1 border-b border-surface-200 mb-5">
        {([['docs', 'Emitidos'], ['templates', 'Plantillas']] as const).map(([k, l]) => (
          <button key={k} onClick={() => setTab(k)} className={`px-4 py-2 text-sm border-b-2 -mb-px ${tab === k ? 'border-brand-600 text-brand-700 font-medium' : 'border-transparent text-surface-500'}`}>{l}</button>
        ))}
      </div>
      {act.error && !edit && <Alert variant="error" className="mb-4">{act.error}</Alert>}

      {tab === 'docs' && (
        <>
          <div className="max-w-md mb-4"><Input placeholder="Buscar paciente, título o número…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
          <Card padding={false}>
            {docs.loading ? <Spinner /> : (
              <Table head={['Nº', 'Fecha', 'Paciente', 'Documento', 'Médico', '']}
                empty={<EmptyState title="Sin documentos" description="Crea un documento desde la ficha del paciente (pestaña Documentos) o desde la consulta." />}>
                {rows.map((d) => (
                  <Tr key={d.id}>
                    <Td className="font-medium">{d.number} {d.status === 'cancelled' && <Badge>Anulado</Badge>}</Td>
                    <Td>{fmtDate(d.created_at)}</Td>
                    <Td><Link href={`/doctor/patients/${d.patient_id}?tab=documents`} className="text-brand-600 hover:underline">{d.patient_name}</Link></Td>
                    <Td>{d.title}<div className="text-xs text-surface-500">{d.type_label}</div></Td>
                    <Td>{d.doctor_name}</Td>
                    <Td right><Button size="sm" variant="secondary" onClick={() => openFile(`/documents/${d.id}/pdf`)}>PDF</Button></Td>
                  </Tr>
                ))}
              </Table>
            )}
          </Card>
        </>
      )}

      {tab === 'templates' && (
        <Card padding={false}>
          {tpls.loading ? <Spinner /> : (
            <Table head={['Plantilla', 'Tipo', '']} empty={<EmptyState title="Sin plantillas" />}>
              {(tpls.data || []).map((t) => (
                <Tr key={t.id}><Td className="font-medium">{t.name}</Td><Td>{TYPES.find(([v]) => v === t.doc_type)?.[1]}</Td>
                  <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => setEdit(t)}>Editar</Button><Button size="sm" variant="ghost" onClick={() => del(t)}>Borrar</Button></div></Td></Tr>
              ))}
            </Table>
          )}
        </Card>
      )}

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'Editar plantilla' : 'Nueva plantilla'}>
        {edit && (
          <div className="space-y-4">
            {act.error && <Alert variant="error">{act.error}</Alert>}
            <Input label="Nombre" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
            <Select label="Tipo" value={edit.doc_type} onChange={(e) => setEdit({ ...edit, doc_type: e.target.value })} options={TYPES.map(([value, label]) => ({ value, label }))} />
            <Field label="Texto" hint="Variables: {paciente} {nif} {medico} {colegiado} {clinica} {fecha} {desde} {hasta}">
              <textarea className={inputCls} rows={10} value={edit.body} onChange={(e) => setEdit({ ...edit, body: e.target.value })} />
            </Field>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.name || !edit.body}>Guardar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
