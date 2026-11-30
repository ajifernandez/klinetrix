'use client'

import { useEffect, useState } from 'react'
import { api, fmtDate, fmtDateTime, money, openFile } from '@/lib/api'
import { Alert, Badge, Button, Card, EmptyState, Spinner, StatusBadge } from '@/components/ui/components'
import { confirmDialog } from '@/components/ui/confirm'

type ClinicInvoice = {
  id: number
  name: string | null
  number: string | null
  month: string
  total_amount: number
  net_total: number
  vat_total: number
  status: string
  kind: string
  currency: string
  due_date: string | null
  paid_at: string | null
  payment_attempts: number
  gateway_status: string | null
}

type PaymentAttempt = {
  id: number
  manual: boolean
  success: boolean
  amount: number
  status: string | null
  card_last4: string | null
  at: string
}

export default function ClinicInvoicesPanel({ clinicId }: { clinicId: number }) {
  const [invoices, setInvoices] = useState<ClinicInvoice[]>([])
  const [attempts, setAttempts] = useState<Record<number, PaymentAttempt[]>>({})
  const [expanded, setExpanded] = useState<number[]>([])
  const [loadingAttempts, setLoadingAttempts] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      setInvoices(await api<ClinicInvoice[]>(`/billing/clinics/${clinicId}/invoices`))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudieron cargar las facturas.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [clinicId])

  const toggleAttempts = async (invoice: ClinicInvoice) => {
    if (expanded.includes(invoice.id)) {
      setExpanded(expanded.filter((id) => id !== invoice.id))
      return
    }
    setExpanded([...expanded, invoice.id])
    if (attempts[invoice.id]) return
    setLoadingAttempts(invoice.id)
    setError('')
    try {
      const rows = await api<PaymentAttempt[]>(`/platform/invoices/${invoice.id}/attempts`)
      setAttempts((current) => ({ ...current, [invoice.id]: rows }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudieron cargar los intentos de cobro.')
      setExpanded((current) => current.filter((id) => id !== invoice.id))
    } finally {
      setLoadingAttempts(null)
    }
  }

  const charge = async (invoice: ClinicInvoice) => {
    if (!await confirmDialog(`¿Reintentar el cobro de ${invoice.name || `factura #${invoice.id}`} por ${money(invoice.total_amount, invoice.currency)}?`)) return
    setBusy(true)
    setError('')
    setMessage('')
    try {
      const result = await api<{ success: boolean; message: string | null }>(`/platform/invoices/${invoice.id}/charge`, { method: 'POST' })
      setMessage(result.success ? 'Cobro realizado correctamente.' : `El cobro no se completó: ${result.message || 'sin motivo informado'}`)
      setAttempts((current) => { const next = { ...current }; delete next[invoice.id]; return next })
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo reintentar el cobro.')
    } finally {
      setBusy(false)
    }
  }

  const register = async (invoice: ClinicInvoice) => {
    setBusy(true)
    setError('')
    try {
      await api(`/platform/invoices/${invoice.id}/register`, { method: 'POST' })
      setMessage('Factura registrada correctamente.')
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo registrar la factura.')
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <Card><Spinner /></Card>

  const totalPaid = invoices.filter((invoice) => invoice.status === 'paid').reduce((total, invoice) => total + invoice.total_amount, 0)
  const outstanding = invoices.filter((invoice) => !['paid', 'credit_note'].includes(invoice.status) && invoice.kind !== 'credit_note').reduce((total, invoice) => total + invoice.total_amount, 0)

  return (
    <div className="space-y-4">
      {error && <Alert variant="error">{error}</Alert>}
      {message && <Alert variant="success">{message}</Alert>}
      <div className="grid gap-4 sm:grid-cols-3">
        <Card><div className="text-xs text-surface-500">Facturas emitidas</div><div className="mt-1 text-2xl font-semibold">{invoices.length}</div></Card>
        <Card><div className="text-xs text-surface-500">Total cobrado</div><div className="mt-1 text-2xl font-semibold text-success-700">{money(totalPaid)}</div></Card>
        <Card><div className="text-xs text-surface-500">Pendiente de cobro</div><div className="mt-1 text-2xl font-semibold text-warning-700">{money(outstanding)}</div></Card>
      </div>

      <Card padding={false}>
        <div className="border-b border-surface-200 px-6 py-4">
          <h2 className="font-semibold text-surface-900">Facturas y cobros</h2>
          <p className="mt-1 text-xs text-surface-500">Historial de facturas SaaS, estado de pago e intentos automáticos o manuales.</p>
        </div>
        {invoices.length === 0 ? <EmptyState title="Sin facturas" description="Esta clínica todavía no tiene facturas SaaS." /> : (
          <div className="divide-y divide-surface-100">
            {invoices.map((invoice) => (
              <div key={invoice.id} className="px-6 py-4">
                <div className="grid gap-3 lg:grid-cols-[minmax(160px,1fr)_110px_120px_130px_minmax(180px,auto)] lg:items-center">
                  <div>
                    <div className="font-medium text-surface-900">{invoice.name || `Borrador #${invoice.id}`}</div>
                    <div className="text-xs text-surface-500">Periodo {invoice.month}{invoice.paid_at ? ` · Pagada ${fmtDate(invoice.paid_at)}` : ''}</div>
                  </div>
                  <div className="text-sm">{money(invoice.total_amount, invoice.currency)}</div>
                  <div><StatusBadge status={invoice.status} />{invoice.kind === 'credit_note' && <Badge className="ml-1" variant="info">Abono</Badge>}</div>
                  <div className="text-xs text-surface-500">Vence {invoice.due_date ? fmtDate(invoice.due_date) : '—'}</div>
                  <div className="flex flex-wrap gap-2 lg:justify-end">
                    <Button size="sm" variant="secondary" onClick={() => void toggleAttempts(invoice)} disabled={loadingAttempts === invoice.id}>
                      {loadingAttempts === invoice.id ? 'Cargando…' : `${invoice.payment_attempts || 0} intento(s)`}
                    </Button>
                    {invoice.number && <Button size="sm" variant="ghost" onClick={() => openFile(`/platform/invoices/${invoice.id}/pdf`)}>PDF</Button>}
                    {!invoice.number && <Button size="sm" variant="secondary" onClick={() => void register(invoice)} disabled={busy}>Registrar</Button>}
                    {invoice.number && invoice.status !== 'paid' && invoice.kind !== 'credit_note' && <Button size="sm" onClick={() => void charge(invoice)} disabled={busy}>Reintentar cobro</Button>}
                  </div>
                </div>
                {expanded.includes(invoice.id) && (
                  <div className="mt-4 rounded-lg bg-surface-50 p-4">
                    <h3 className="mb-3 text-sm font-medium text-surface-800">Intentos de cobro</h3>
                    {!attempts[invoice.id]?.length ? <p className="text-sm text-surface-500">No hay intentos registrados.</p> : (
                      <div className="space-y-2">
                        {attempts[invoice.id].map((attempt) => (
                          <div key={attempt.id} className="grid gap-2 text-sm sm:grid-cols-[1fr_120px_100px_minmax(100px,1fr)] sm:items-center">
                            <span>{fmtDateTime(attempt.at)}</span>
                            <span>{attempt.manual ? 'Manual' : 'Automático'}</span>
                            <span>{attempt.card_last4 ? `•••• ${attempt.card_last4}` : 'Sin tarjeta'}</span>
                            <span className={attempt.success ? 'text-success-700' : 'text-danger-700'}>{attempt.success ? `Cobrado ${money(attempt.amount)}` : attempt.status || 'Fallido sin detalle'}</span>
                          </div>
                        ))}
                      </div>
                    )}
                    {invoice.gateway_status && <p className="mt-3 border-t border-surface-200 pt-2 text-xs text-surface-500">Último estado de pasarela: {invoice.gateway_status}</p>}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}