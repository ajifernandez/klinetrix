'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Modal, Select, Spinner, StatCard, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

export default function InsuranceCollectionsPage() {
  const { session } = useSession()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [insurerFilter, setInsurerFilter] = useState('')
  const [showRegister, setShowRegister] = useState(false)
  const [message, setMessage] = useState('')
  const [form, setForm] = useState({
    invoice_id: '',
    insurer_name: '',
    collection_date: new Date().toISOString().slice(0, 10),
    amount: '',
    reference: '',
    notes: '',
  })
  const act = useAction()
  const canViewLegacyInvoices = can(session, 'billing.view')
  const query = new URLSearchParams()
  if (month) query.set('month', month)
  if (insurerFilter.trim()) query.set('insurer_name', insurerFilter.trim())
  const collections = useLoad<any[]>(`/clinic/insurance-collections?${query.toString()}`)
  const legacyInvoices = useLoad<any[]>(canViewLegacyInvoices ? '/clinic/invoices?payer_type=insurer&status=issued' : null)
  const rows = collections.data || []
  const totalCollected = rows.reduce((total, row) => total + Number(row.amount || 0), 0)
  const canRegister = can(session, 'settlements.view')

  useEffect(() => {
    const requestedInvoiceId = new URLSearchParams(window.location.search).get('invoice_id')
    if (!requestedInvoiceId) return
    setForm((current) => ({ ...current, invoice_id: requestedInvoiceId }))
    setShowRegister(true)
  }, [])

  const resetForm = () => setForm({
    invoice_id: '',
    insurer_name: '',
    collection_date: new Date().toISOString().slice(0, 10),
    amount: '',
    reference: '',
    notes: '',
  })

  const register = () => act.run(async () => {
    await api('/clinic/insurance-collections', {
      method: 'POST',
      json: {
        insurer_name: form.insurer_name.trim(),
        ...(form.invoice_id && { invoice_id: Number(form.invoice_id) }),
        collection_date: form.collection_date,
        amount: Number(form.amount),
        reference: form.reference.trim() || null,
        notes: form.notes.trim() || null,
      },
    })
    setMessage('Ingreso registrado correctamente. El asiento queda conservado en el historial.')
    setShowRegister(false)
    resetForm()
    collections.reload()
  })

  return (
    <SidebarLayout
      title="Ingresos recibidos de aseguradoras"
      subtitle="Registra manualmente los importes efectivamente recibidos, sin pólizas ni repartos automáticos."
      rightActions={canRegister && <Button size="sm" onClick={() => setShowRegister(true)}>Registrar ingreso</Button>}
    >
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {message && <Alert variant="success" className="mb-4">{message}</Alert>}

      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="w-48">
          <Input label="Mes de ingreso" type="month" value={month} onChange={(event) => { setMonth(event.target.value); setMessage('') }} />
        </div>
        <div className="w-full sm:max-w-sm">
          <Input label="Buscar aseguradora" value={insurerFilter} onChange={(event) => { setInsurerFilter(event.target.value); setMessage('') }} />
        </div>
      </div>

      {rows.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 mb-6">
          <StatCard label="Ingresos registrados en el mes" value={money(totalCollected)} color="success" />
          <StatCard label="Asientos" value={rows.length} />
        </div>
      )}

      <Card padding={false}>
        {collections.loading ? <Spinner /> : (
          <Table
            head={['Fecha', 'Aseguradora', 'Factura histórica', 'Paciente / consulta', { label: 'Importe', right: true }, 'Referencia', 'Notas']}
            empty={<EmptyState title="Sin ingresos registrados" description="Añade aquí los pagos que la clínica ya haya recibido de una aseguradora." />}
          >
            {rows.map((row: any) => (
              <Tr key={row.id}>
                <Td className="font-medium">{row.collection_date ? fmtDate(row.collection_date) : '—'}</Td>
                <Td>{row.insurer_name || '—'}</Td>
                <Td>{row.invoice_number || '—'}</Td>
                <Td>{row.patient_name || (row.consultation_id ? `Consulta #${row.consultation_id}` : '—')}</Td>
                <Td right className="font-semibold text-success-700">{money(row.amount)}</Td>
                <Td className="max-w-[160px] truncate">{row.reference || '—'}</Td>
                <Td className="max-w-[220px] truncate">{row.notes || '—'}</Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <p className="text-xs text-surface-500 mt-3">
        Los registros no emiten facturas ni modifican facturas históricas. Para corregir un error, conserva el asiento y contacta con soporte para mantener la trazabilidad.
      </p>

      <Modal open={showRegister} onClose={() => setShowRegister(false)} title="Registrar ingreso recibido" size="md">
        <div className="space-y-4">
          {canViewLegacyInvoices && (
            <Select label="Factura histórica (opcional)" value={form.invoice_id}
              onChange={(event) => {
                const invoice = legacyInvoices.data?.find((item) => String(item.id) === event.target.value)
                setForm({ ...form, invoice_id: event.target.value, insurer_name: invoice?.insurer_name || form.insurer_name })
              }}
              options={[
                { value: '', label: 'Ingreso independiente, sin factura' },
                ...(legacyInvoices.data || []).map((invoice) => ({
                  value: String(invoice.id),
                  label: `${invoice.number} · ${invoice.insurer_name || 'Aseguradora'} · saldo ${money(invoice.balance_due)}`,
                })),
              ]} />
          )}
          <Input label="Aseguradora *" value={form.insurer_name} onChange={(event) => setForm({ ...form, insurer_name: event.target.value })} />
          <div className="grid grid-cols-2 gap-4">
            <Input label="Fecha de ingreso *" type="date" value={form.collection_date} onChange={(event) => setForm({ ...form, collection_date: event.target.value })} />
            <Input label="Importe recibido (€) *" type="number" min="0.01" step="0.01" value={form.amount} onChange={(event) => setForm({ ...form, amount: event.target.value })} />
          </div>
          <Input label="Referencia del pago" value={form.reference} onChange={(event) => setForm({ ...form, reference: event.target.value })} placeholder="Transferencia, lote, justificante…" />
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">Notas</label>
            <textarea className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" rows={3}
              value={form.notes} onChange={(event) => setForm({ ...form, notes: event.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowRegister(false)}>Cancelar</Button>
            <Button onClick={register} disabled={!canRegister || act.busy || (!form.insurer_name.trim() && !form.invoice_id) || !form.collection_date || Number(form.amount) <= 0}>
              {act.busy ? 'Guardando…' : 'Registrar ingreso'}
            </Button>
          </div>
        </div>
      </Modal>
    </SidebarLayout>
  )
}
