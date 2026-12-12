'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Select, Spinner, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

export default function SelfInvoicesPage() {
  const { session } = useSession()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const list = useLoad<any[]>(`/clinic/self-invoices?month=${month}`)
  const act = useAction()
  const [msg, setMsg] = useState('')
  const [selectedDoctor, setSelectedDoctor] = useState('')
  const staff = can(session, 'settlements.view')
  const specialists = useLoad<any[]>(`/clinic/staff`)

  const medicalStaff = (specialists.data || []).filter(
    (u) => u.is_medical_professional && u.is_active && u.role === 'specialist'
  )

  const generate = () => act.run(async () => {
    const params = new URLSearchParams({ month })
    if (selectedDoctor) params.set('doctor_id', selectedDoctor)
    const r = await api<any>(`/clinic/self-invoices/generate?${params}`, { method: 'POST' })
    const who = selectedDoctor
      ? ` para ${medicalStaff.find(s => s.id === parseInt(selectedDoctor))?.full_name || 'ese especialista'}`
      : ''
    setMsg(r.created ? `${r.created} autofactura(s) generada${r.created > 1 ? 's' : ''}${who}.` : `No hay autofacturas nuevas que generar${who} (ya existen o no hay importes).`)
    list.reload()
  })
  const action = (id: number, a: string) => act.run(async () => {
    let options: RequestInit = { method: 'POST' }
    if (a === 'pay') {
      if (!(await confirmDialog('Confirma que la transferencia al profesional ya se ha realizado.'))) return
      const reference = window.prompt('Referencia de la transferencia (opcional):')
      if (reference === null) return
      options = {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ method: 'transfer', reference: reference || null }),
      }
    }
    await api(`/clinic/self-invoices/${id}/${a}`, options)
    list.reload()
  })

  return (
    <SidebarLayout title="Autofacturas" subtitle="Facturas que la clínica emite en nombre de cada profesional por lo cobrado en el mes"
      rightActions={staff && <Button size="sm" onClick={generate} disabled={act.busy}>Generar autofactura</Button>}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-4">{msg}</Alert>}
      <div className="flex flex-col sm:flex-row gap-4 mb-4">
        <div className="w-48"><Input label="Mes" type="month" value={month} onChange={(e) => { setMonth(e.target.value); setMsg('') }} /></div>
        {staff && specialists.data && (
          <div className="w-64">
            <Select label="Especialista (opcional)" value={selectedDoctor}
              onChange={(e) => { setSelectedDoctor(e.target.value); setMsg('') }}
              options={[
                { value: '', label: 'Todos los especialistas' },
                ...medicalStaff.map((s) => ({ value: String(s.id), label: `${s.full_name}${s.specialty ? ` (${s.specialty})` : ''}` })),
              ]} />
          </div>
        )}
      </div>
      <Card padding={false}>
        {list.loading ? <Spinner /> : (
          <Table head={['Nº', 'Profesional', 'Concepto', { label: 'Base', right: true }, { label: 'IRPF', right: true }, { label: 'A pagar', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin autofacturas" description={staff ? 'Genera las autofacturas del mes: se calculan con la liquidación a profesionales.' : 'Tu clínica aún no ha emitido autofacturas para este mes.'} />}>
            {(list.data || []).map((s) => (
              <Tr key={s.id}>
                <Td className="font-medium">{s.number}<div className="text-xs font-normal text-surface-500">{fmtDate(s.issue_date)}</div></Td>
                <Td>{s.doctor_name}</Td>
                <Td className="max-w-xs text-xs">{s.concept}</Td>
                <Td right>{money(s.base)}</Td>
                <Td right>-{money(s.irpf_total)} <span className="text-xs text-surface-500">({s.irpf_pct}%)</span></Td>
                <Td right className="font-semibold">{money(s.total)}</Td>
                <Td center>
                  <StatusBadge status={s.status} />
                  {s.status === 'paid' && <div className="text-xs text-surface-500 mt-1">{s.payment_method === 'transfer' ? 'Transferencia' : s.payment_method === 'cash' ? 'Efectivo' : s.payment_method === 'other' ? 'Otro método' : 'Pago registrado'}{s.payment_reference ? ` · ${s.payment_reference}` : ''}</div>}
                </Td>
                <Td right>
                  <div className="flex gap-2 justify-end">
                    <Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/self-invoices/${s.id}/pdf`)}>PDF</Button>
                    {staff && s.status === 'issued' && <Button size="sm" variant="success" onClick={() => action(s.id, 'pay')}>Registrar transferencia</Button>}
                    {staff && s.status !== 'cancelled' && <Button size="sm" variant="ghost" onClick={async () => (await confirmDialog('¿Anular esta autofactura?')) && action(s.id, 'cancel')}>Anular</Button>}
                  </div>
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
    </SidebarLayout>
  )
}
