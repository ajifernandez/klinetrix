'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Alert, Badge, Button, Card, Input, Select, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

/** Insurance policies of a patient (reception/administration/doctors). */
export function InsuranceCard({ patientId }: { patientId: number }) {
  const { session } = useSession()
  const pol = useLoad<any[]>(`/clinic/patients/${patientId}/insurances`)
  const insurers = useLoad<any[]>('/clinic/insurers')
  const [f, setF] = useState({ provider_id: '', policy_number: '', coverage_percentage: 100, copay_amount: '' })
  const act = useAction()
  const write = can(session, ['patients.write', 'insurance.manage'])

  const add = () => act.run(async () => {
    await api(`/clinic/patients/${patientId}/insurances`, { method: 'POST', json: {
      provider_id: Number(f.provider_id), policy_number: f.policy_number || null,
      coverage_percentage: Number(f.coverage_percentage), copay_amount: f.copay_amount === '' ? null : Number(f.copay_amount),
    } })
    setF({ provider_id: '', policy_number: '', coverage_percentage: 100, copay_amount: '' })
    pol.reload()
  })
  const del = (id: number) => confirm('¿Quitar esta póliza?') && act.run(async () => { await api(`/clinic/insurances/${id}`, { method: 'DELETE' }); pol.reload() })

  return (
    <Card>
      <h2 className="text-base font-semibold text-surface-900 mb-3">Seguro médico</h2>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {(pol.data || []).length === 0 && <p className="text-sm text-surface-500 mb-3">Paciente privado (sin póliza activa).</p>}
      <ul className="space-y-2 mb-4">
        {(pol.data || []).map((p) => (
          <li key={p.id} className="flex items-center justify-between border border-surface-200 rounded-lg px-3 py-2 text-sm">
            <div><span className="font-medium">{p.provider_name}</span> <span className="text-surface-500">· póliza {p.policy_number || '—'}</span>
              <div className="text-xs text-surface-500">Cobertura {p.coverage_percentage}%{p.copay_amount != null && ` · copago fijo ${money(p.copay_amount)}`}</div></div>
            <div className="flex items-center gap-2">{p.is_active ? <Badge variant="success">Activa</Badge> : <Badge>Inactiva</Badge>}{write && <Button size="sm" variant="ghost" onClick={() => del(p.id)}>Quitar</Button>}</div>
          </li>
        ))}
      </ul>
      {write && (
        <div className="grid grid-cols-2 md:grid-cols-5 gap-2 items-end">
          <div className="col-span-2"><Select label="Aseguradora" value={f.provider_id} onChange={(e) => setF({ ...f, provider_id: e.target.value })}
            options={[{ value: '', label: 'Selecciona…' }, ...(insurers.data || []).filter((i) => i.is_active).map((i) => ({ value: String(i.id), label: i.name }))]} /></div>
          <Input label="Nº póliza" value={f.policy_number} onChange={(e) => setF({ ...f, policy_number: e.target.value })} />
          <Input label="Cobertura %" type="number" value={f.coverage_percentage} onChange={(e) => setF({ ...f, coverage_percentage: Number(e.target.value) })} />
          <Button onClick={add} disabled={act.busy || !f.provider_id}>Añadir</Button>
        </div>
      )}
    </Card>
  )
}

const CONSENTS: [string, string][] = [['data_processing', 'Tratamiento de datos (RGPD)'], ['video_consultation', 'Videoconsulta'], ['marketing', 'Comunicaciones comerciales']]

/** RGPD consents: record / revoke with timestamp + version. */
export function ConsentCard({ patientId }: { patientId: number }) {
  const { session } = useSession()
  const list = useLoad<any[]>(`/rgpd/consent/${patientId}`)
  const act = useAction()
  const active = (t: string) => (list.data || []).find((c) => c.consent_type === t && c.is_active)
  const write = can(session, ['patients.write', 'clinical.write'])
  const grant = (t: string) => act.run(async () => { await api(`/rgpd/consent/${patientId}?consent_type=${t}`, { method: 'POST' }); list.reload() })
  const revoke = (t: string) => act.run(async () => { await api(`/rgpd/consent/${patientId}/revoke?consent_type=${t}`, { method: 'POST' }); list.reload() })

  return (
    <Card>
      <h2 className="text-base font-semibold text-surface-900 mb-3">Consentimientos</h2>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      <ul className="divide-y divide-surface-100">
        {CONSENTS.map(([t, label]) => {
          const c = active(t)
          return (
            <li key={t} className="flex items-center justify-between py-2 text-sm">
              <div><div className="font-medium text-surface-800">{label}</div><div className="text-xs text-surface-500">{c ? `Otorgado el ${fmtDate(c.consented_at)} (v${c.version})` : 'Sin consentimiento'}</div></div>
              {write && (c ? <Button size="sm" variant="ghost" onClick={() => revoke(t)}>Revocar</Button> : <Button size="sm" variant="secondary" onClick={() => grant(t)}>Registrar</Button>)}
            </li>
          )
        })}
      </ul>
    </Card>
  )
}

export function PatientInvoices({ patientId }: { patientId: number }) {
  const { session } = useSession()
  const inv = useLoad<any[]>(can(session, 'billing.view') ? '/clinic/invoices' : null)
  const mine = (inv.data || []).filter((i) => i.patient_id === patientId)
  if (!can(session, 'billing.view')) return null
  return (
    <Card padding={false}>
      <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Facturas</h2></div>
      <Table head={['Nº', 'Fecha', 'Pagador', { label: 'Total', right: true }, { label: 'Estado', center: true }]}
        empty={<p className="text-sm text-surface-500 p-6">Sin facturas.</p>}>
        {mine.map((i) => <Tr key={i.id}><Td><Link className="text-brand-600 hover:underline" href={`/admin/invoices/${i.id}`}>{i.number}</Link></Td><Td>{fmtDate(i.issue_date)}</Td><Td>{i.payer_type === 'insurer' ? i.insurer_name : 'Paciente'}</Td><Td right>{money(i.total)}</Td><Td center><StatusBadge status={i.status} /></Td></Tr>)}
      </Table>
    </Card>
  )
}
