'use client'

import { useEffect, useState } from 'react'
import { useParams } from 'next/navigation'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Spinner, Table, Td, Tr, StatusBadge } from '@/components/ui/components'
import { ConsentCard, PackagesCard, PatientInvoices, PrivacyCard } from '@/components/patient/PatientAdmin'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

export default function AdminPatientPage() {
  const { id } = useParams() as { id: string }
  const pid = Number(id)
  const { session } = useSession()
  const { data: p, loading, reload } = useLoad<any>(`/admin/patients/${id}`)
  const visits = useLoad<any[]>(`/admin/consultations?patient_id=${id}`)
  const [f, setF] = useState<any>({})
  const [ok, setOk] = useState(false)
  const act = useAction()
  useEffect(() => { if (p) setF({ full_name: p.full_name || '', email: p.email || '', phone: p.phone || '', phone_secondary: p.phone_secondary || '', tax_id: p.tax_id || '', address: p.address || '' }) }, [p])

  const save = () => act.run(async () => { await api(`/admin/patients/${id}`, { method: 'PATCH', json: f }); setOk(true); reload() })
  const canWrite = can(session, 'patients.write')

  return (
    <SidebarLayout title={p?.full_name || 'Paciente'} subtitle={p?.email}
      rightActions={<div className="flex gap-2">
        <Link href="/admin/patients"><Button size="sm" variant="secondary">Volver</Button></Link>
        {can(session, 'clinical.read') && <Link href={`/doctor/patients/${id}`}><Button size="sm">Historia clínica</Button></Link>}
      </div>}>
      {loading ? <Spinner /> : p && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          {p.email_is_suppressed && (
            <div className="xl:col-span-2">
              <Alert variant="error">
                {p.email_suppression_reason === 'spam_complaint'
                  ? 'El paciente marcó este correo como no deseado. No vuelvas a enviar a esa dirección sin consentimiento renovado.'
                  : 'El email actual rebotó permanentemente. Confirma o corrige la dirección con el paciente antes de solicitar otro envío.'}
              </Alert>
            </div>
          )}
          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-3">Datos del paciente</h2>
            {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
            {ok && <Alert variant="success" className="mb-3">Guardado.</Alert>}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input label="Nombre" disabled={!canWrite} value={f.full_name || ''} onChange={(e) => { setOk(false); setF({ ...f, full_name: e.target.value }) }} />
              <Input data-testid="patient-email-input" label="Email" type="email" disabled={!canWrite} value={f.email || ''} onChange={(e) => { setOk(false); setF({ ...f, email: e.target.value }) }} />
              <Input label="Teléfono principal" disabled={!canWrite} value={f.phone || ''} onChange={(e) => setF({ ...f, phone: e.target.value })} />
              <Input label="Teléfono secundario (opcional)" disabled={!canWrite} value={f.phone_secondary || ''} onChange={(e) => setF({ ...f, phone_secondary: e.target.value })} />
              <Input label="NIF" disabled={!canWrite} value={f.tax_id || ''} onChange={(e) => setF({ ...f, tax_id: e.target.value })} />
              <Input label="Dirección" disabled={!canWrite} value={f.address || ''} onChange={(e) => setF({ ...f, address: e.target.value })} />
            </div>
            {canWrite && <div className="mt-4"><Button onClick={save} disabled={act.busy}>Guardar</Button></div>}
          </Card>
          {can(session, 'billing.view') && <PackagesCard patientId={pid} />}
          <ConsentCard patientId={pid} />
          <PrivacyCard patientId={pid} patientName={p.full_name || ''} />
          <Card padding={false}>
            <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Citas</h2></div>
            <Table head={['Fecha', 'Especialidad', 'Médico', { label: 'Estado', center: true }]} empty={<p className="text-sm text-surface-500 p-6">Sin citas.</p>}>
              {(visits.data || []).map((c) => <Tr key={c.id}><Td>{fmtDateTime(c.scheduled_at)}</Td><Td>{c.specialty}</Td><Td>{c.doctor?.full_name}</Td><Td center><StatusBadge status={c.status} /></Td></Tr>)}
            </Table>
          </Card>
          <div className="xl:col-span-2"><PatientInvoices patientId={pid} /></div>
        </div>
      )}
    </SidebarLayout>
  )
}
