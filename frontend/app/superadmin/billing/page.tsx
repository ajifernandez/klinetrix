'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

export default function PlatformBillingPage() {
  const invoices = useLoad<any[]>('/billing/invoices')
  const clinics = useLoad<any[]>('/billing/clinics')
  const ov = useLoad<any>('/platform/overview')
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [msg, setMsg] = useState('')
  const act = useAction()
  const names = Object.fromEntries((clinics.data || []).map((c) => [c.clinic_id, c.name]))

  const refresh = () => { invoices.reload(); ov.reload() }
  const generate = () => act.run(async () => { const r = await api<any>(`/billing/invoices/generate/${month}`, { method: 'POST' }); setMsg(r.detail); refresh() })
  const paid = (id: number) => act.run(async () => { await api(`/billing/invoices/${id}/mark-paid`, { method: 'POST' }); refresh() })
  const overdue = () => act.run(async () => { const r = await api<any>('/billing/invoices/check-overdue', { method: 'POST' }); setMsg(`Vencidas revisadas. Clínicas suspendidas: ${r.suspended_clinics.length}`); refresh() })

  const hist: any[] = ov.data?.history || []
  const max = Math.max(1, ...hist.map((h) => h.invoiced))

  return (
    <SidebarLayout title="Facturación de la plataforma" subtitle="Facturas que Telemed emite a las clínicas (plan + asientos + add-ons)">
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-4">{msg}</Alert>}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="MRR esperado" value={money(ov.data?.mrr)} color="success" />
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
          <div className="flex gap-4 mt-2 text-xs text-surface-500"><span><span className="inline-block w-2 h-2 bg-brand-200 mr-1" />Facturado</span><span><span className="inline-block w-2 h-2 bg-success-500 mr-1" />Cobrado</span></div>
        </Card>
      )}

      <div className="flex flex-wrap items-end gap-3 mb-4">
        <div className="w-44"><Input label="Mes a facturar" type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></div>
        <Button onClick={generate} disabled={act.busy}>Generar y enviar facturas</Button>
        <Button variant="secondary" onClick={overdue} disabled={act.busy}>Revisar vencidas / suspender morosas</Button>
      </div>

      <Card padding={false}>
        {invoices.loading ? <Spinner /> : (
          <Table head={['Mes', 'Clínica', { label: 'Plan', right: true }, { label: 'Extras', right: true }, { label: 'Add-ons', right: true }, { label: 'Total', right: true }, 'Vence', { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin facturas" description="Genera las facturas del mes para todas las clínicas activas." />}>
            {(invoices.data || []).map((i) => (
              <Tr key={i.id}>
                <Td>{i.month}</Td>
                <Td><Link href={`/superadmin/clinics/${i.clinic_id}`} className="text-brand-600 hover:underline">{names[i.clinic_id] || `#${i.clinic_id}`}</Link></Td>
                <Td right>{money(i.plan_base_price)}</Td>
                <Td right>{money(i.excess_charges)}</Td>
                <Td right>{money(i.addons_charges)}</Td>
                <Td right className="font-semibold">{money(i.total_amount, i.currency)}</Td>
                <Td>{fmtDate(i.due_date)}</Td>
                <Td center><StatusBadge status={i.status} /></Td>
                <Td right>{i.status !== 'paid' && <Button size="sm" variant="success" disabled={act.busy} onClick={() => paid(i.id)}>Marcar cobrada</Button>}</Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
    </SidebarLayout>
  )
}
