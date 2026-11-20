'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Spinner, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

export default function SelfInvoicesPage() {
  const { session } = useSession()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const list = useLoad<any[]>(`/clinic/self-invoices?month=${month}`)
  const act = useAction()
  const [msg, setMsg] = useState('')
  const staff = can(session, 'settlements.view')

  const generate = () => act.run(async () => {
    const r = await api<any>(`/clinic/self-invoices/generate?month=${month}`, { method: 'POST' })
    setMsg(r.created ? `${r.created} autofactura(s) generadas.` : 'No hay autofacturas nuevas que generar (ya existen o no hay importes).')
    list.reload()
  })
  const action = (id: number, a: string) => act.run(async () => { await api(`/clinic/self-invoices/${id}/${a}`, { method: 'POST' }); list.reload() })

  return (
    <SidebarLayout title="Autofacturas" subtitle="Facturas que la clínica emite en nombre de cada profesional por lo cobrado en el mes"
      rightActions={staff && <Button size="sm" onClick={generate} disabled={act.busy}>Generar autofacturas del mes</Button>}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-4">{msg}</Alert>}
      <div className="w-48 mb-4"><Input label="Mes" type="month" value={month} onChange={(e) => { setMonth(e.target.value); setMsg('') }} /></div>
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
                <Td center><StatusBadge status={s.status} /></Td>
                <Td right>
                  <div className="flex gap-2 justify-end">
                    <Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/self-invoices/${s.id}/pdf`)}>PDF</Button>
                    {staff && s.status === 'issued' && <Button size="sm" variant="success" onClick={() => action(s.id, 'pay')}>Marcar pagada</Button>}
                    {staff && s.status !== 'cancelled' && <Button size="sm" variant="ghost" onClick={() => confirm('¿Anular esta autofactura?') && action(s.id, 'cancel')}>Anular</Button>}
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
