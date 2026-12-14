'use client'

import { useState } from 'react'
import Link from 'next/link'
import { Alert, Badge, Button, Card, Input, Modal, Select, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import SignaturePad from '@/components/ui/SignaturePad'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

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
  const del = async (id: number) => (await confirmDialog('¿Quitar esta póliza?')) && act.run(async () => { await api(`/clinic/insurances/${id}`, { method: 'DELETE' }); pol.reload() })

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

const CONSENTS: [string, string][] = [['data_processing', 'Tratamiento de datos (RGPD)'], ['marketing', 'Comunicaciones comerciales']]

/** RGPD consents: record / revoke with timestamp + version. */
export function ConsentCard({
  patientId,
  onDataProcessingConsentChange,
}: {
  patientId: number
  onDataProcessingConsentChange?: (consented: boolean) => void
}) {
  const { session } = useSession()
  const list = useLoad<any[]>(`/rgpd/consent/${patientId}`)
  const act = useAction()
  const active = (t: string) => (list.data || []).find((c) => c.consent_type === t && c.is_active)
  const write = can(session, ['patients.write', 'clinical.write'])
  const [signing, setSigning] = useState<string | null>(null)
  const [sig, setSig] = useState<string | null>(null)
  const grant = (t: string) => act.run(async () => {
    await api(`/rgpd/consent/${patientId}?consent_type=${t}`, { method: 'POST', json: { signature: sig } })
    setSigning(null)
    setSig(null)
    if (t === 'data_processing') onDataProcessingConsentChange?.(true)
    list.reload()
  })
  const revoke = (t: string) => act.run(async () => {
    await api(`/rgpd/consent/${patientId}/revoke?consent_type=${t}`, { method: 'POST' })
    if (t === 'data_processing') onDataProcessingConsentChange?.(false)
    list.reload()
  })

  return (
    <Card>
      <h2 className="text-base font-semibold text-surface-900 mb-3">Consentimientos</h2>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      <ul className="divide-y divide-surface-100">
        {CONSENTS.map(([t, label]) => {
          const c = active(t)
          return (
            <li key={t} className="flex items-center justify-between py-2 text-sm">
              <div><div className="font-medium text-surface-800">{label}</div><div className="text-xs text-surface-500">{c ? `Otorgado el ${fmtDate(c.consented_at)} (v${c.version})${c.signed ? ' · firmado' : ''}` : 'Sin consentimiento'}</div></div>
              {write && (c ? <Button size="sm" variant="ghost" onClick={() => revoke(t)}>Revocar</Button> : <Button size="sm" variant="secondary" onClick={() => setSigning(t)}>Registrar</Button>)}
            </li>
          )
        })}
      </ul>
      <Modal open={!!signing} onClose={() => setSigning(null)} title="Registrar consentimiento">
        <div className="space-y-4">
          <p className="text-sm text-surface-600">{CONSENTS.find(([t]) => t === signing)?.[1]}. El paciente puede firmar en pantalla; la firma es opcional.</p>
          <SignaturePad onChange={setSig} />
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setSigning(null)}>Cancelar</Button><Button disabled={act.busy} onClick={() => signing && grant(signing)}>Registrar</Button></div>
        </div>
      </Modal>
    </Card>
  )
}

/** RGPD: data portability (export) and right to be forgotten (anonymisation). */
export function PrivacyCard({ patientId, patientName }: { patientId: number; patientName: string }) {
  const { session } = useSession()
  const act = useAction()
  const [confirmText, setConfirmText] = useState('')
  const [open, setOpen] = useState(false)
  const [done, setDone] = useState(false)
  const canForget = can(session, 'settings.manage') || session?.role === 'medical_admin'
  if (!can(session, 'clinical.read')) return null

  const exportData = () => act.run(async () => {
    const data = await api<any>(`/rgpd/export/${patientId}`)
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `paciente_${patientId}_datos.json`
    a.click()
    URL.revokeObjectURL(url)
  })
  const fhir = () => act.run(async () => {
    const data = await api<any>(`/fhir-export/export/${patientId}/fhir`)
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: 'application/fhir+json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = `paciente_${patientId}_fhir.json`
    a.click()
    URL.revokeObjectURL(url)
  })
  const forget = () => act.run(async () => { await api(`/rgpd/forget/${patientId}`, { method: 'DELETE' }); setDone(true); setOpen(false) })

  return (
    <Card>
      <h2 className="text-base font-semibold text-surface-900 mb-1">Protección de datos (RGPD)</h2>
      <p className="text-sm text-surface-500 mb-3">Derecho de acceso y portabilidad, y derecho de supresión.</p>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {done && <Alert variant="success" className="mb-3">Datos anonimizados. Las historias y consultas se conservan sin datos identificativos.</Alert>}
      <div className="flex flex-wrap gap-2">
        <Button size="sm" variant="secondary" onClick={exportData} disabled={act.busy}>Descargar todos sus datos (JSON)</Button>
        {session?.addons.includes('fhir_export') && <Button size="sm" variant="secondary" onClick={fhir} disabled={act.busy}>Exportar FHIR</Button>}
        {canForget && <Button size="sm" variant="danger" onClick={() => setOpen(true)}>Derecho al olvido…</Button>}
      </div>
      <Modal open={open} onClose={() => setOpen(false)} title="Anonimizar paciente">
        <div className="space-y-4 text-sm">
          <Alert variant="warning">Se borrarán nombre, email, teléfono, NIF y dirección, y se anonimizará su historia clínica. <strong>No se puede deshacer.</strong> Sus facturas se conservan por obligación fiscal.</Alert>
          <Input label={`Escribe «${patientName || 'ANONIMIZAR'}» para confirmar`} value={confirmText} onChange={(e) => setConfirmText(e.target.value)} />
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button><Button variant="danger" disabled={act.busy || confirmText !== (patientName || 'ANONIMIZAR')} onClick={forget}>Anonimizar definitivamente</Button></div>
        </div>
      </Modal>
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

/** Prepaid bundles (bonos): sell once, sessions are consumed when consultations are invoiced. */
export function PackagesCard({ patientId }: { patientId: number }) {
  const { session } = useSession()
  const list = useLoad<any[]>(`/clinic/patients/${patientId}/packages`)
  const services = useLoad<any[]>('/clinic/services')
  const [open, setOpen] = useState(false)
  const [f, setF] = useState({ name: '', sessions: '5', price: '', service_id: '' })
  const act = useAction()
  const sell = () => act.run(async () => {
    await api('/clinic/packages', { method: 'POST', json: { patient_id: patientId, name: f.name, sessions: Number(f.sessions), price: Number(f.price), service_id: f.service_id ? Number(f.service_id) : null } })
    setOpen(false); setF({ name: '', sessions: '5', price: '', service_id: '' }); list.reload()
  })
  const cancel = async (id: number) => (await confirmDialog('¿Anular este bono?')) && act.run(async () => { await api(`/clinic/packages/${id}/cancel`, { method: 'POST' }); list.reload() })
  const manage = can(session, 'billing.manage')
  return (
    <Card>
      <div className="flex items-center justify-between mb-3"><h2 className="text-base font-semibold text-surface-900">Bonos de sesiones</h2>
        {manage && <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>Vender bono</Button>}</div>
      {act.error && !open && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {(list.data || []).length === 0 ? <p className="text-sm text-surface-500">Sin bonos. Un bono se factura una vez y cada sesión se descuenta al facturar la consulta.</p> : (
        <ul className="space-y-2">{list.data!.map((p) => (
          <li key={p.id} className="border border-surface-200 rounded-lg px-3 py-2 text-sm flex items-center justify-between">
            <div><div className="font-medium">{p.name}</div><div className="text-xs text-surface-500">{p.remaining} de {p.total_sessions} sesiones · {money(p.price)}{p.valid_until ? ` · caduca ${fmtDate(p.valid_until)}` : ''}</div></div>
            <div className="flex items-center gap-2">{p.status === 'active' ? <Badge variant="success">Activo</Badge> : <Badge>{p.status}</Badge>}{manage && p.status === 'active' && <Button size="sm" variant="ghost" onClick={() => cancel(p.id)}>Anular</Button>}</div>
          </li>))}</ul>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Vender bono">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Nombre" placeholder="Bono 5 sesiones de fisioterapia" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <div className="grid grid-cols-2 gap-3"><Input label="Sesiones" type="number" min={2} value={f.sessions} onChange={(e) => setF({ ...f, sessions: e.target.value })} /><Input label="Precio total (€)" type="number" step="0.01" value={f.price} onChange={(e) => setF({ ...f, price: e.target.value })} /></div>
          <Select label="Válido para" value={f.service_id} onChange={(e) => setF({ ...f, service_id: e.target.value })} options={[{ value: '', label: 'Cualquier servicio' }, ...(services.data || []).filter((s) => s.is_active).map((s) => ({ value: String(s.id), label: s.name }))]} />
          <p className="text-xs text-surface-500">Se emite la factura del bono (pendiente de cobro) y caduca a los 12 meses.</p>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button><Button onClick={sell} disabled={act.busy || !f.name || !f.price}>Vender</Button></div>
        </div>
      </Modal>
    </Card>
  )
}
