'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, fmtDateTime, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { confirmDialog } from '@/components/ui/confirm'
import { APP_BRAND_NAME } from '@/lib/brand'

export default function PlatformBillingPage() {
  const invoices = useLoad<any[]>('/billing/invoices')
  const clinics = useLoad<any[]>('/billing/clinics')
  const ov = useLoad<any>('/platform/overview')
  const [month, setMonth] = useState(() => { const d = new Date(); d.setMonth(d.getMonth() - 1); return d.toISOString().slice(0, 7) })
  const [msg, setMsg] = useState('')
  const [credit, setCredit] = useState<any>(null)
  const [attempts, setAttempts] = useState<{ inv: any; rows: any[] } | null>(null)
  const act = useAction()
  const names = Object.fromEntries((clinics.data || []).map((c) => [c.clinic_id, c.name]))

  const refresh = () => { invoices.reload(); ov.reload() }
  const run = () => act.run(async () => { const r = await api<any>(`/platform/billing/run?month=${month}`, { method: 'POST' }); setMsg(`Facturas generadas: ${r.generated} · cobradas con tarjeta: ${r.paid} · fallidas: ${r.failed} · vencidas: ${r.overdue}`); refresh() })
  const charge = (i: any) => act.run(async () => { const r = await api<any>(`/platform/invoices/${i.id}/charge`, { method: 'POST' }); setMsg(r.success ? `${i.name}: cobrada.` : `${i.name}: no cobrada — ${r.message}`); refresh() })
  const register = (i: any) => act.run(async () => { await api(`/platform/invoices/${i.id}/register`, { method: 'POST' }); refresh() })
  const paid = (id: number) => act.run(async () => { await api(`/billing/invoices/${id}/mark-paid`, { method: 'POST' }); refresh() })
  const overdue = () => act.run(async () => { const r = await api<any>('/billing/invoices/check-overdue', { method: 'POST' }); setMsg(r.detail); refresh() })
  const doCredit = () => act.run(async () => { const r = await api<any>(`/platform/invoices/${credit.inv.id}/credit-note`, { method: 'POST', json: { amount: credit.amount ? Number(credit.amount) : null, reason: credit.reason } }); setMsg(`Abono ${r.name} emitido y reembolsado.`); setCredit(null); refresh() })
  const showAttempts = (inv: any) => act.run(async () => setAttempts({ inv, rows: await api<any[]>(`/platform/invoices/${inv.id}/attempts`) }))

  const hist: any[] = ov.data?.history || []
  const max = Math.max(1, ...hist.map((h) => h.invoiced))

  return (
    <SidebarLayout title="Facturación de la plataforma" subtitle={`Facturas que ${APP_BRAND_NAME} emite a las clínicas (plan + asientos + add-ons) · cobro solo con tarjeta`}
      rightActions={<Link href="/superadmin/issuer"><Button size="sm" variant="secondary">Datos fiscales del emisor</Button></Link>}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-4">{msg}</Alert>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="MRR esperado (sin IVA)" value={money(ov.data?.mrr)} color="success" />
        <StatCard label="Pendiente de cobro" value={money(ov.data?.unpaid)} color="warning" />
        <StatCard label="Facturado (últimos 12 m)" value={money(hist.reduce((t, h) => t + h.invoiced, 0))} />
      </div>

      {hist.length > 0 && (
        <Card className="mb-6">
          <h2 className="text-base font-semibold text-surface-900 mb-4">Facturado y cobrado por mes</h2>
          <div className="flex items-end gap-3 h-40">
            {hist.map((h) => (
              <div key={h.month} className="flex-1 flex flex-col items-center gap-1" title={`${h.month}: facturado ${money(h.invoiced)}, cobrado ${money(h.paid)}`}>
                <div className="w-full flex items-end gap-0.5 h-32">
                  <div className="flex-1 bg-brand-200 rounded-t" style={{ height: `${(h.invoiced / max) * 100}%` }} />
                  <div className="flex-1 bg-success-500 rounded-t" style={{ height: `${(h.paid / max) * 100}%` }} />
                </div>
                <span className="text-[10px] text-surface-500">{h.month.slice(2)}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card className="mb-4">
        <div className="flex flex-wrap items-end gap-3">
          <div className="w-44"><Input label="Periodo a facturar" type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></div>
          <Button onClick={run} disabled={act.busy}>Facturar y cobrar con tarjeta</Button>
          <Button variant="secondary" onClick={overdue} disabled={act.busy}>Revisar facturas vencidas</Button>
        </div>
        <p className="text-xs text-surface-500 mt-2">Genera facturas y procesa cobros off-session con Stripe. {APP_BRAND_NAME} reintenta cada día hasta 3 veces; tras el tercer fallo hay 48 horas de solo lectura y después se suspende el acceso si la deuda sigue pendiente.</p>
      </Card>

      <Card padding={false}>
        {invoices.loading ? <Spinner /> : (
          <Table head={['Factura', 'Clínica', 'Periodo', { label: 'Neto', right: true }, { label: 'IVA', right: true }, { label: 'Total', right: true }, 'Vence', { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin facturas" description="Ejecuta la facturación del periodo." />}>
            {(invoices.data || []).map((i) => (
              <Tr key={i.id}>
                <Td className="font-medium">{i.name || <span className="text-surface-500 dark:text-surface-400">Borrador</span>}{i.kind === 'credit_note' && <Badge className="ml-2" variant="info">Abono</Badge>}
                  {i.payment_attempts > 0 && <button className="block text-xs text-brand-600" onClick={() => showAttempts(i)}>{i.payment_attempts} intento(s)</button>}</Td>
                <Td><Link href={`/superadmin/clinics/${i.clinic_id}`} className="text-brand-600 hover:underline">{names[i.clinic_id] || `#${i.clinic_id}`}</Link></Td>
                <Td>{i.month}</Td>
                <Td right>{money(i.net_total || i.total_amount)}</Td>
                <Td right>{money(i.vat_total)}</Td>
                <Td right className="font-semibold">{money(i.total_amount, i.currency)}</Td>
                <Td>{fmtDate(i.due_date)}</Td>
                <Td center><StatusBadge status={i.status} />{i.gateway_status && i.status !== 'paid' && <div className="text-[10px] text-danger-600 max-w-[140px] truncate" title={i.gateway_status}>{i.gateway_status}</div>}</Td>
                <Td right>
                  <div className="flex gap-1 justify-end flex-wrap">
                    {i.number && <Button size="sm" variant="ghost" onClick={() => openFile(`/platform/invoices/${i.id}/pdf`)}>PDF</Button>}
                    {!i.number && <Button size="sm" variant="secondary" onClick={() => register(i)}>Registrar</Button>}
                    {i.number && i.status !== 'paid' && i.kind !== 'credit_note' && <Button size="sm" disabled={act.busy} onClick={() => charge(i)}>Cobrar</Button>}
                    {i.status !== 'paid' && i.kind !== 'credit_note' && <Button size="sm" variant="ghost" onClick={async () => (await confirmDialog('¿Marcar como cobrada manualmente (fuera de Stripe)?')) && paid(i.id)}>Marcar cobrada</Button>}
                    {['paid', 'sent', 'overdue', 'lost'].includes(i.status) && i.kind !== 'credit_note' && i.refunded < i.total_amount && <Button size="sm" variant="ghost" onClick={() => setCredit({ inv: i, amount: '', reason: '' })}>{i.status === 'paid' ? 'Abonar' : 'Descontar'}</Button>}
                  </div>
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal open={!!credit} onClose={() => setCredit(null)} title={`Abono de ${credit?.inv?.name || ''}`}>
        {credit && (
          <div className="space-y-4">
            <p className="text-sm text-surface-600">{credit.inv.status === 'paid' ? 'Se reembolsa a la tarjeta del cliente y se emite una nota de crédito correlativa.' : 'La factura aún no está cobrada: no se mueve dinero, se emite una nota de crédito y baja el importe pendiente (si queda a 0, la factura se da por saldada y se desbloquea la clínica).'} Total factura {money(credit.inv.total_amount)}, ya abonado {money(credit.inv.refunded)}.</p>
            <Input label="Importe (vacío = todo lo restante)" type="number" step="0.01" value={credit.amount} onChange={(e) => setCredit({ ...credit, amount: e.target.value })} />
            <Input label="Motivo" value={credit.reason} onChange={(e) => setCredit({ ...credit, reason: e.target.value })} />
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCredit(null)}>Cancelar</Button><Button onClick={doCredit} disabled={act.busy}>Emitir abono</Button></div>
          </div>
        )}
      </Modal>

      <Modal open={!!attempts} onClose={() => setAttempts(null)} title={`Intentos de cobro — ${attempts?.inv?.name || ''}`}>
        {attempts && <Table head={['Fecha', 'Tipo', 'Tarjeta', 'Resultado']} empty={<p className="text-sm text-surface-500">Sin intentos.</p>}>
          {attempts.rows.map((r) => <Tr key={r.id}><Td>{fmtDateTime(r.at)}</Td><Td>{r.manual ? 'Manual' : 'Automático'}</Td><Td>{r.card_last4 ? '•••• ' + r.card_last4 : '—'}</Td><Td>{r.success ? <Badge variant="success">Cobrado</Badge> : <span className="text-danger-600 text-xs">{r.status}</span>}</Td></Tr>)}
        </Table>}
      </Modal>
    </SidebarLayout>
  )
}
