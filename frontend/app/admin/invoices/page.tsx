'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Field, Input, Modal, Select, StatCard, StatusBadge, Spinner, Table, Td, Tr, EmptyState, inputCls } from '@/components/ui/components'
import { IconDollarSign, IconClock, IconCheck, IconPlus } from '@/components/ui/icons'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

type Inv = { id: number; number: string; issue_date: string; patient_name: string | null; insurer_name: string | null; payer_type: string; total: number; collected_amount: number; balance_due: number; status: string; payment_reference: string | null; consultation_id: number | null }
type Line = { description: string; quantity: number; unit_price: number; tax_pct: number }

export default function InvoicesPage() {
  const { session } = useSession()
  const [status, setStatus] = useState('')
  const [payer, setPayer] = useState('')
  const qs = new URLSearchParams({ ...(status && { status }), ...(payer && { payer_type: payer }) }).toString()
  const list = useLoad<Inv[]>('/clinic/invoices' + (qs ? '?' + qs : ''))
  const summary = useLoad<any>('/clinic/billing/summary')
  const [modal, setModal] = useState(false)
  const [chain, setChain] = useState<any>(null)
  const act = useAction()
  const manage = can(session, 'billing.manage')

  const reloadAll = () => { list.reload(); summary.reload() }
  const pay = (i: Inv, method: string) => act.run(async () => {
    let reference: string | null = null
    if (method !== 'cash') {
      reference = window.prompt(method === 'card' ? 'Referencia del terminal de tarjeta:' : 'Referencia de la transferencia:')
      if (reference === null) return
      if (!reference.trim()) {
        window.alert('Introduce la referencia para poder conciliar este cobro.')
        return
      }
    }
    await api(`/clinic/invoices/${i.id}/pay`, { method: 'POST', json: { method, reference } })
    reloadAll()
  })
  const cancel = async (i: Inv) => (await confirmDialog(`¿Anular la factura ${i.number}?`)) && act.run(async () => { await api(`/clinic/invoices/${i.id}/cancel`, { method: 'POST' }); reloadAll() })

  return (
    <SidebarLayout title="Facturas" subtitle="Facturación a aseguradoras por consultas cubiertas"
      rightActions={<div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => act.run(async () => setChain(await api<any>('/clinic/invoices/verify-chain')))}>Verificar integridad</Button>
        {manage && <Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva factura</Button>}</div>}>
      {chain && <Alert variant={chain.valid ? 'success' : 'error'} className="mb-4">{chain.valid ? `Cadena de facturas íntegra: ${chain.checked} registros verificados, ninguno alterado.` : `¡Atención! Registros alterados o eliminados: ${chain.broken.join(', ')}`}</Alert>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="Facturado" value={money(summary.data?.invoiced)} icon={<IconDollarSign className="w-5 h-5" />} />
        <StatCard label="Cobrado" value={money(summary.data?.collected)} color="success" icon={<IconCheck className="w-5 h-5" />} />
        <StatCard label="Pendiente de cobro" value={money(summary.data?.pending)} color="warning" icon={<IconClock className="w-5 h-5" />}
          trend={summary.data ? { value: 0, label: `${money(summary.data.pending_insurers)} aseguradoras · ${money(summary.data.pending_patients)} pacientes` } : undefined} />
      </div>

      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <div className="flex flex-wrap gap-3 mb-4">
        <div className="w-48"><Select value={status} onChange={(e) => setStatus(e.target.value)} options={[{ value: '', label: 'Todos los estados' }, { value: 'issued', label: 'Pendientes' }, { value: 'paid', label: 'Cobradas' }, { value: 'cancelled', label: 'Anuladas' }]} /></div>
        <div className="w-48"><Select value={payer} onChange={(e) => setPayer(e.target.value)} options={[{ value: '', label: 'Pacientes y aseguradoras' }, { value: 'patient', label: 'Pacientes' }, { value: 'insurer', label: 'Aseguradoras' }]} /></div>
      </div>

      <Card padding={false}>
        {list.loading ? <Spinner /> : (
          <Table head={['Nº', 'Fecha', 'Cliente', { label: 'Total', right: true }, { label: 'Cobrado', right: true }, { label: 'Pendiente', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin facturas" description="Crea una factura o factura una cita desde Citas de la clínica." />}>
            {(list.data || []).map((i) => (
              <Tr key={i.id}>
                <Td><Link href={`/admin/invoices/${i.id}`} className="font-medium text-brand-600 hover:underline">{i.number}</Link></Td>
                <Td>{fmtDate(i.issue_date)}</Td>
                <Td>{i.payer_type === 'insurer' ? <>🏥 {i.insurer_name}</> : i.patient_name}</Td>
                <Td right className="font-medium">{money(i.total)}</Td>
                <Td right>{money(i.collected_amount)}</Td>
                <Td right className={i.balance_due > 0 ? 'text-warning-700' : 'text-success-700'}>{money(i.balance_due)}</Td>
                <Td center><StatusBadge status={i.status} /></Td>
                <Td right>
                  {manage && i.status === 'issued' && (
                    <div className="flex gap-2 justify-end">
                      {i.payer_type === 'insurer'
                        ? <Link href="/admin/insurance-collections"><Button size="sm" variant="success">Registrar cobro recibido</Button></Link>
                        : <>
                            <Button size="sm" variant="success" disabled={act.busy} onClick={() => pay(i, 'cash')}>Efectivo</Button>
                            <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => pay(i, 'card')}>Tarjeta</Button>
                            <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => pay(i, 'transfer')}>Transferencia</Button>
                          </>}
                      <Button size="sm" variant="ghost" onClick={() => cancel(i)}>Anular</Button>
                    </div>
                  )}
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      {modal && <NewInvoice onClose={() => setModal(false)} onDone={() => { setModal(false); reloadAll() }} />}
    </SidebarLayout>
  )
}

function NewInvoice({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const patients = useLoad<any[]>('/admin/patients')
  const insurers = useLoad<any[]>('/clinic/insurers')
  const services = useLoad<any[]>('/clinic/services')
  const [payerType, setPayerType] = useState('patient')
  const [patientId, setPatientId] = useState('')
  const [insurerId, setInsurerId] = useState('')
  const [notes, setNotes] = useState('')
  const [lines, setLines] = useState<Line[]>([{ description: '', quantity: 1, unit_price: 0, tax_pct: 0 }])
  const act = useAction()

  const setLine = (i: number, patch: Partial<Line>) => setLines(lines.map((l, k) => (k === i ? { ...l, ...patch } : l)))
  const addService = (id: string) => {
    const s = services.data?.find((x) => String(x.id) === id)
    if (s) setLines([...lines.filter((l) => l.description), { description: s.name, quantity: 1, unit_price: s.price, tax_pct: s.tax_pct }])
  }
  const total = lines.reduce((t, l) => t + l.quantity * l.unit_price * (1 + l.tax_pct / 100), 0)

  const submit = () => act.run(async () => {
    await api('/clinic/invoices', { method: 'POST', json: {
      payer_type: payerType, patient_id: patientId ? Number(patientId) : null,
      insurer_id: payerType === 'insurer' && insurerId ? Number(insurerId) : null, notes: notes || null,
      lines: lines.filter((l) => l.description),
    } })
    onDone()
  })

  return (
    <Modal open onClose={onClose} title="Nueva factura">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        <Select label="Facturar a" value={payerType} onChange={(e) => setPayerType(e.target.value)} options={[{ value: 'patient', label: 'Paciente' }, { value: 'insurer', label: 'Aseguradora' }]} />
        <Select label="Paciente" value={patientId} onChange={(e) => setPatientId(e.target.value)}
          options={[{ value: '', label: 'Selecciona…' }, ...(patients.data || []).map((p) => ({ value: String(p.id), label: p.full_name || p.email }))]} />
        {payerType === 'insurer' && (
          <Select label="Aseguradora" value={insurerId} onChange={(e) => setInsurerId(e.target.value)}
            options={[{ value: '', label: 'Selecciona…' }, ...(insurers.data || []).map((p) => ({ value: String(p.id), label: p.name }))]} />
        )}
        <Select label="Añadir servicio de la tarifa" value="" onChange={(e) => addService(e.target.value)}
          options={[{ value: '', label: 'Selecciona…' }, ...(services.data || []).filter((s) => s.is_active).map((s) => ({ value: String(s.id), label: `${s.name} — ${money(s.price)}` }))]} />
        {lines.map((l, i) => (
          <div key={i} className="grid grid-cols-12 gap-2 items-end">
            <div className="col-span-6"><Input label={i === 0 ? 'Concepto' : undefined} value={l.description} onChange={(e) => setLine(i, { description: e.target.value })} /></div>
            <div className="col-span-2"><Input label={i === 0 ? 'Cant.' : undefined} type="number" min={1} value={l.quantity} onChange={(e) => setLine(i, { quantity: Number(e.target.value) })} /></div>
            <div className="col-span-2"><Input label={i === 0 ? 'Precio' : undefined} type="number" step="0.01" value={l.unit_price} onChange={(e) => setLine(i, { unit_price: Number(e.target.value) })} /></div>
            <div className="col-span-2"><Input label={i === 0 ? 'IVA %' : undefined} type="number" value={l.tax_pct} onChange={(e) => setLine(i, { tax_pct: Number(e.target.value) })} /></div>
          </div>
        ))}
        <Button variant="ghost" size="sm" onClick={() => setLines([...lines, { description: '', quantity: 1, unit_price: 0, tax_pct: 0 }])}>+ Añadir línea</Button>
        <Field label="Notas"><textarea className={inputCls} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
        <div className="flex items-center justify-between pt-2 border-t border-surface-200">
          <span className="text-sm text-surface-500">Total: <strong className="text-surface-900 text-base">{money(total)}</strong></span>
          <div className="flex gap-2">
            <Button variant="secondary" onClick={onClose}>Cancelar</Button>
            <Button onClick={submit} disabled={act.busy || (payerType === 'patient' ? !patientId : !insurerId) || !lines.some((l) => l.description)}>Emitir factura</Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}
