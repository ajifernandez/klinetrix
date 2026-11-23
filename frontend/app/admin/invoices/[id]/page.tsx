'use client'

import { useParams } from 'next/navigation'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Spinner, StatusBadge } from '@/components/ui/components'
import { api, fmtDate, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useState } from 'react'

export default function InvoiceDetailPage() {
  const { id } = useParams() as { id: string }
  const { data: inv, loading, error } = useLoad<any>(`/clinic/invoices/${id}`)
  const act = useAction()
  const [sent, setSent] = useState('')

  return (
    <SidebarLayout title={inv ? `Factura ${inv.number}` : 'Factura'}
      rightActions={<div className="flex gap-2"><Link href="/admin/invoices"><Button size="sm" variant="secondary">Volver</Button></Link>{inv?.payer_type === 'patient' && <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => act.run(async () => { const r = await api<any>(`/clinic/invoices/${id}/send`, { method: 'POST' }); setSent(`Enviada a ${r.to}`) })}>Enviar por email</Button>}<Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/invoices/${id}/pdf`)}>PDF</Button><Button size="sm" onClick={() => window.print()}>Imprimir</Button></div>}>
      {sent && <Alert variant="success" className="mb-4">{sent}</Alert>}
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {loading && <Spinner />}
      {error && <Alert variant="error">{error}</Alert>}
      {inv && (
        <Card className="max-w-3xl mx-auto print:shadow-none print:border-0">
          <div className="flex justify-between gap-6">
            <div>
              <div className="flex items-center gap-3 mb-1">
                {inv.clinic.logo_url ? (
                  <img src={inv.clinic.logo_url} alt="Logo" className="w-12 h-12 rounded-lg object-contain bg-surface-100" />
                ) : (
                  <div className="w-12 h-12 rounded-lg bg-brand-600 flex items-center justify-center text-white font-bold text-lg">T</div>
                )}
                <h2 className="text-lg font-bold text-surface-900">{inv.clinic.legal_name || inv.clinic.name}</h2>
              </div>
              <p className="text-sm text-surface-500">{inv.clinic.tax_id && <>CIF/NIF: {inv.clinic.tax_id}<br /></>}{inv.clinic.address}{inv.clinic.phone && <><br />Tel. {inv.clinic.phone}</>}{inv.clinic.email && <><br />{inv.clinic.email}</>}</p>
            </div>
            <div className="text-right">
              <div className="text-2xl font-bold text-surface-900">FACTURA</div>
              <div className="text-sm text-surface-600">Nº {inv.number}</div>
              <div className="text-sm text-surface-600">Fecha: {fmtDate(inv.issue_date)}</div>
              {inv.due_date && <div className="text-sm text-surface-600">Vence: {fmtDate(inv.due_date)}</div>}
              <div className="mt-1"><StatusBadge status={inv.status} /></div>
            </div>
          </div>

          <div className="mt-6 p-4 bg-surface-50 rounded-lg text-sm">
            <div className="text-xs uppercase text-surface-500 mb-1">Facturado a</div>
            {inv.payer_type === 'insurer'
              ? <><strong>{inv.insurer?.name}</strong>{inv.insurer?.tax_id && <> · CIF {inv.insurer.tax_id}</>}<br />{inv.insurer?.address}<br />Paciente asegurado: {inv.patient?.full_name}</>
              : <><strong>{inv.patient?.full_name}</strong>{inv.patient?.tax_id && <> · NIF {inv.patient.tax_id}</>}<br />{inv.patient?.address}</>}
          </div>

          <table className="w-full text-sm mt-6">
            <thead><tr className="border-b border-surface-200 text-surface-500"><th className="text-left py-2">Concepto</th><th className="text-right">Cant.</th><th className="text-right">Precio</th><th className="text-right">IVA</th><th className="text-right">Importe</th></tr></thead>
            <tbody>
              {inv.lines.map((l: any, i: number) => (
                <tr key={i} className="border-b border-surface-100"><td className="py-2">{l.description}</td><td className="text-right">{l.quantity}</td><td className="text-right">{money(l.unit_price)}</td><td className="text-right">{l.tax_pct}%</td><td className="text-right">{money(l.total)}</td></tr>
              ))}
            </tbody>
          </table>
          <div className="mt-4 ml-auto w-56 text-sm space-y-1">
            <div className="flex justify-between"><span className="text-surface-500">Base imponible</span><span>{money(inv.subtotal)}</span></div>
            <div className="flex justify-between"><span className="text-surface-500">IVA</span><span>{money(inv.tax_total)}</span></div>
            <div className="flex justify-between text-base font-bold pt-1 border-t border-surface-200"><span>Total</span><span>{money(inv.total)}</span></div>
          </div>
          {inv.notes && <p className="mt-6 text-sm text-surface-600">{inv.notes}</p>}
          {inv.status === 'paid' && <p className="mt-4 text-sm text-success-700">Cobrada el {fmtDate(inv.paid_at)} ({inv.payment_method})</p>}
          <p className="mt-6 text-xs text-surface-400">Servicios sanitarios. Operación exenta de IVA según art. 20.Uno.3º LIVA cuando el IVA indicado es 0%.</p>
        </Card>
      )}
    </SidebarLayout>
  )
}
