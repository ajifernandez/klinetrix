'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Field, Input, Modal, Select, Spinner, StatCard, StatusBadge, Table, Td, Tr, inputCls } from '@/components/ui/components'
import { IconDollarSign, IconClock, IconCheck, IconPlus } from '@/components/ui/icons'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

type Inv = { id: number; number: string; issue_date: string; patient_name: string | null; insurer_name: string | null; payer_type: string; total: number; collected_amount: number; balance_due: number; status: string; payment_reference: string | null; consultation_id: number | null }
type Line = { description: string; quantity: number; unit_price: number; tax_pct: number }

export default function InvoicesPage() {
  const { session } = useSession()
  const [status, setStatus] = useState('')
  const [payer, setPayer] = useState('')
  const [search, setSearch] = useState('')
  const list = useLoad<Inv[]>('/clinic/invoices')
  const summary = useLoad<any>('/clinic/billing/summary')
  const [modal, setModal] = useState(false)
  const [payingInvoice, setPayingInvoice] = useState<Inv | null>(null)
  const [chain, setChain] = useState<any>(null)
  const act = useAction()
  const manage = can(session, 'billing.manage')
  const invoices = list.data || []
  const statusOptions = [
    { value: '', label: 'Todas', count: invoices.length },
    { value: 'issued', label: 'Pendientes', count: invoices.filter((invoice) => invoice.status === 'issued').length },
    { value: 'paid', label: 'Cobradas', count: invoices.filter((invoice) => invoice.status === 'paid').length },
    { value: 'cancelled', label: 'Anuladas', count: invoices.filter((invoice) => invoice.status === 'cancelled').length },
  ]
  const filteredInvoices = useMemo(() => {
    const term = search.trim().toLocaleLowerCase()
    return invoices.filter((invoice) => {
      const matchesStatus = !status || invoice.status === status
      const matchesPayer = !payer || invoice.payer_type === payer
      const searchable = `${invoice.number} ${invoice.patient_name || ''} ${invoice.insurer_name || ''} ${invoice.payment_reference || ''}`.toLocaleLowerCase()
      return matchesStatus && matchesPayer && (!term || searchable.includes(term))
    })
  }, [invoices, payer, search, status])

  const reloadAll = () => { list.reload(); summary.reload() }

  return (
    <SidebarLayout title="Facturación" subtitle="Consulta estados, saldos y actividad de facturas en un solo lugar"
      rightActions={<div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => act.run(async () => setChain(await api<any>('/clinic/invoices/verify-chain')))}>Verificar integridad</Button>
        {manage && <Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva factura</Button>}</div>}>
      {chain && <Alert variant={chain.valid ? 'success' : 'error'} className="mb-4">{chain.valid ? `Cadena de facturas íntegra: ${chain.checked} registros verificados, ninguno alterado.` : `¡Atención! Registros alterados o eliminados: ${chain.broken.join(', ')}`}</Alert>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="Pendiente de cobro" value={money(summary.data?.pending)} color="warning" icon={<IconClock className="w-5 h-5" />}
          trend={summary.data ? { value: 0, label: `${money(summary.data.pending_insurers)} históricas de aseguradoras · ${money(summary.data.pending_patients)} pacientes` } : undefined} />
        <StatCard label="Cobrado" value={money(summary.data?.collected)} color="success" icon={<IconCheck className="w-5 h-5" />} />
        <StatCard label="Facturado" value={money(summary.data?.invoiced)} icon={<IconDollarSign className="w-5 h-5" />} />
      </div>

      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <div className="mb-4 flex flex-wrap gap-2" role="group" aria-label="Filtrar facturas por estado">
        {statusOptions.map((option) => (
          <button key={option.value} type="button" aria-pressed={status === option.value}
            onClick={() => setStatus(option.value)}
            className={`rounded-full border px-3 py-1.5 text-sm font-medium transition-colors ${status === option.value ? 'border-brand-600 bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-200' : 'border-surface-200 bg-white text-surface-600 hover:bg-surface-50 dark:border-surface-700 dark:bg-surface-900 dark:text-surface-300'}`}>
            {option.label} <span className="ml-1 text-xs opacity-70">{option.count}</span>
          </button>
        ))}
      </div>
      <div className="mb-4 grid grid-cols-1 gap-3 sm:grid-cols-[minmax(240px,1fr)_240px]">
        <Input aria-label="Buscar facturas" placeholder="Buscar por número, paciente, aseguradora o referencia…" value={search} onChange={(event) => setSearch(event.target.value)} />
        <Select aria-label="Filtrar por pagador" value={payer} onChange={(event) => setPayer(event.target.value)} options={[{ value: '', label: 'Todos los pagadores' }, { value: 'patient', label: 'Pacientes' }, { value: 'insurer', label: 'Aseguradoras (histórico)' }]} />
      </div>

      <Card padding={false}>
        {list.loading ? <Spinner /> : (
          <Table head={['Nº', 'Fecha', 'Cliente', { label: 'Total', right: true }, { label: 'Cobrado', right: true }, { label: 'Pendiente', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title={search || status || payer ? 'No hay resultados' : 'Sin facturas'} description={search || status || payer ? 'Prueba a cambiar la búsqueda o los filtros.' : 'Crea una factura o factura una cita desde Citas de la clínica.'} action={!search && !status && !payer && manage ? <Button size="sm" onClick={() => setModal(true)}>Nueva factura</Button> : undefined} />}>
            {filteredInvoices.map((i) => (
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
                    <div className="flex justify-end">
                      {i.payer_type === 'insurer'
                        ? <Link href={`/admin/insurance-collections?invoice_id=${i.id}`}><Button size="sm" variant="success">Registrar ingreso recibido</Button></Link>
                        : <Button size="sm" variant="success" onClick={() => setPayingInvoice(i)}>Registrar pago</Button>}
                    </div>
                  )}
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      {modal && <NewInvoice onClose={() => setModal(false)} onDone={() => { setModal(false); reloadAll() }} />}
      {payingInvoice && <RegisterInvoicePayment invoice={payingInvoice} onClose={() => setPayingInvoice(null)} onPaid={() => { setPayingInvoice(null); reloadAll() }} />}
    </SidebarLayout>
  )
}

function RegisterInvoicePayment({ invoice, onClose, onPaid }: { invoice: Inv; onClose: () => void; onPaid: () => void }) {
  const [method, setMethod] = useState('cash')
  const [reference, setReference] = useState('')
  const act = useAction()
  const requiresReference = method !== 'cash'
  const submit = () => act.run(async () => {
    await api(`/clinic/invoices/${invoice.id}/pay`, {
      method: 'POST',
      json: { method, reference: reference.trim() || null },
    })
    onPaid()
  })

  return (
    <Modal open title={`Registrar pago · ${invoice.number}`} onClose={onClose} size="sm">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        <div className="rounded-lg bg-surface-50 p-3 text-sm dark:bg-surface-800">
          <div className="text-surface-500">Paciente</div>
          <div className="font-medium text-surface-900 dark:text-white">{invoice.patient_name || '—'}</div>
          <div className="mt-2 text-surface-500">Saldo de la factura</div>
          <div className="text-lg font-semibold text-surface-900 dark:text-white">{money(invoice.balance_due)}</div>
        </div>
        <Select label="Método de pago" value={method} onChange={(event) => setMethod(event.target.value)}
          options={[{ value: 'cash', label: 'Efectivo' }, { value: 'card', label: 'Tarjeta' }, { value: 'transfer', label: 'Transferencia' }]} />
        {requiresReference && <Input label="Referencia del pago *" value={reference} onChange={(event) => setReference(event.target.value)} placeholder={method === 'card' ? 'Referencia del terminal' : 'Referencia de la transferencia'} />}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={onClose}>Cancelar</Button>
          <Button variant="success" disabled={act.busy || (requiresReference && !reference.trim())} onClick={submit}>
            {act.busy ? 'Guardando…' : 'Confirmar pago'}
          </Button>
        </div>
      </div>
    </Modal>
  )
}

function NewInvoice({ onClose, onDone }: { onClose: () => void; onDone: () => void }) {
  const patients = useLoad<any[]>('/admin/patients')
  const services = useLoad<any[]>('/clinic/services')
  const [patientId, setPatientId] = useState('')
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
      payer_type: 'patient', patient_id: Number(patientId), notes: notes || null,
      lines: lines.filter((l) => l.description),
    } })
    onDone()
  })

  return (
    <Modal open onClose={onClose} title="Nueva factura">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        <Select label="Paciente" value={patientId} onChange={(e) => setPatientId(e.target.value)}
          options={[{ value: '', label: 'Selecciona…' }, ...(patients.data || []).map((p) => ({ value: String(p.id), label: p.full_name || p.email }))]} />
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
            <Button onClick={submit} disabled={act.busy || !patientId || !lines.some((l) => l.description)}>Emitir factura</Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}
