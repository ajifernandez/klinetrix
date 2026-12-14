'use client'

import { useParams } from 'next/navigation'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Modal, Spinner, StatusBadge } from '@/components/ui/components'
import { api, fmtDate, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useState } from 'react'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

function SendEmailModal({ invoiceId, patientEmail, onClose, onSuccess }: { invoiceId: string; patientEmail?: string; onClose: () => void; onSuccess: (emails: string[]) => void }) {
  const [emails, setEmails] = useState<string[]>(patientEmail ? [patientEmail] : [''])
  const [newEmail, setNewEmail] = useState('')
  const act = useAction()

  const addEmail = () => {
    if (newEmail && !emails.includes(newEmail)) {
      setEmails([...emails, newEmail])
      setNewEmail('')
    }
  }

  const removeEmail = (idx: number) => {
    setEmails(emails.filter((_, i) => i !== idx))
  }

  const send = () => act.run(async () => {
    const validEmails = emails.filter(e => e.trim())
    if (validEmails.length === 0) {
      act.setError('Añade al menos un email válido')
      return
    }
    const r = await api(`/clinic/invoices/${invoiceId}/send`, { method: 'POST', json: { emails: validEmails } })
    onSuccess(r.to || validEmails)
    onClose()
  })

  return (
    <Modal open={true} title="Enviar factura por email" onClose={onClose} size="sm">
      <div className="space-y-4">
        <p className="text-sm text-surface-600">Introduce los correos electrónicos a los que enviar la factura en PDF.</p>
        <div className="space-y-2">
          {emails.map((email, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <Input value={email} onChange={(e) => {
                const updated = [...emails]
                updated[idx] = e.target.value
                setEmails(updated)
              }} placeholder="correo@ejemplo.com" />
              {emails.length > 1 && (
                <Button size="sm" variant="ghost" onClick={() => removeEmail(idx)}>✕</Button>
              )}
            </div>
          ))}
        </div>
        <div className="flex gap-2">
          <Input value={newEmail} onChange={(e) => setNewEmail(e.target.value)} placeholder="Añadir otro correo..."
            onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), addEmail())} />
          <Button size="sm" variant="secondary" onClick={addEmail}>Añadir</Button>
        </div>
        <div className="flex justify-end gap-2 pt-2">
          <Button variant="secondary" onClick={onClose}>Cancelar</Button>
          <Button disabled={act.busy} onClick={send}>Enviar</Button>
        </div>
        {act.error && <Alert variant="error">{act.error}</Alert>}
      </div>
    </Modal>
  )
}

export default function InvoiceDetailPage() {
  const { id } = useParams() as { id: string }
  const { data: inv, loading, error, reload } = useLoad<any>(`/clinic/invoices/${id}`)
  const { session } = useSession()
  const act = useAction()
  const [sent, setSent] = useState('')
  const [showSendModal, setShowSendModal] = useState(false)
  const canManage = can(session, 'billing.manage')

  const cancelInvoice = async () => {
    if (!inv || !(await confirmDialog(`¿Anular la factura ${inv.number}?`))) return
    act.run(async () => {
      await api(`/clinic/invoices/${id}/cancel`, { method: 'POST' })
      reload()
    })
  }

  return (
    <SidebarLayout title={inv ? `Factura ${inv.number}` : 'Factura'}
      rightActions={<div className="flex gap-2"><Link href="/admin/invoices"><Button size="sm" variant="secondary">Volver a facturación</Button></Link>{canManage && inv?.status === 'issued' && Number(inv.collected_amount || 0) === 0 && <Button size="sm" variant="ghost" className="text-danger-600" disabled={act.busy} onClick={cancelInvoice}>Anular</Button>}{inv?.payer_type === 'patient' && <Button size="sm" variant="secondary" onClick={() => setShowSendModal(true)}>Enviar por email</Button>}<Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/invoices/${id}/pdf`)}>PDF</Button><Button size="sm" onClick={() => window.print()}>Imprimir</Button></div>}>
      {sent && <Alert variant="success" className="mb-4">{sent}</Alert>}
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {showSendModal && inv && (
        <SendEmailModal invoiceId={id} patientEmail={inv.patient?.email} onClose={() => setShowSendModal(false)}
          onSuccess={(emails) => setSent(`Factura enviada a: ${emails.join(', ')}`)} />
      )}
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
            <div className="flex justify-between"><span className="text-surface-500">Cobrado</span><span>{money(inv.collected_amount)}</span></div>
            <div className="flex justify-between font-semibold"><span className="text-surface-500">Pendiente</span><span>{money(inv.balance_due)}</span></div>
          </div>
          {inv.payer_type === 'insurer' && inv.insurance_collections?.length > 0 && (
            <section className="mt-6 border-t border-surface-200 pt-4">
              <h3 className="text-sm font-semibold text-surface-900 mb-2">Ingresos vinculados a esta factura</h3>
              <div className="space-y-2">
                {inv.insurance_collections.map((receipt: any) => (
                  <div key={receipt.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-50 px-3 py-2 text-sm dark:bg-surface-800">
                    <span>{receipt.collection_date ? fmtDate(receipt.collection_date) : '—'}</span>
                    <span className="font-medium">{money(receipt.amount)}</span>
                    <span className="text-surface-500">{receipt.reference || 'Sin referencia'}</span>
                  </div>
                ))}
              </div>
            </section>
          )}
          {inv.notes && <p className="mt-6 text-sm text-surface-600">{inv.notes}</p>}
          {inv.status === 'paid' && <p className="mt-4 text-sm text-success-700">Cobrada el {fmtDate(inv.paid_at)} ({inv.payment_method}){inv.payment_reference ? ` · Ref. ${inv.payment_reference}` : ''}</p>}
          <p className="mt-6 text-xs text-surface-500 dark:text-surface-400">Servicios sanitarios. Operación exenta de IVA según art. 20.Uno.3º LIVA cuando el IVA indicado es 0%.</p>
        </Card>
      )}
    </SidebarLayout>
  )
}
