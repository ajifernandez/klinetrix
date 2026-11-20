'use client'

import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, ProgressBar, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconLock } from '@/components/ui/icons'
import { fmtDate, money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'

export default function SubscriptionPage() {
  const { data: s, loading } = useLoad<any>('/clinic/subscription')

  return (
    <SidebarLayout title="Suscripción y add-ons" subtitle="Lo que tu clínica paga por usar Telemed">
      {loading || !s ? <Spinner /> : (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <StatCard label="Plan contratado" value={s.plan?.name || 'Sin plan'} />
            <StatCard label={`Estimación ${s.estimate.month}`} value={money(s.estimate.total_amount)} color="warning" />
            <StatCard label="Usuarios activos (asientos)" value={`${s.seats} / ${s.plan?.included_users ?? '—'} incluidos`} />
          </div>

          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-4">Desglose del mes</h2>
            <Table head={['Concepto', { label: 'Cant.', right: true }, { label: 'Precio', right: true }, { label: 'Importe', right: true }]}>
              {s.estimate.lines.map((l: any, i: number) => (
                <Tr key={i}><Td>{l.concept}</Td><Td right>{l.qty}</Td><Td right>{money(l.unit)}</Td><Td right className="font-medium">{money(l.amount)}</Td></Tr>
              ))}
              <Tr><Td className="font-bold">Total</Td><Td /><Td /><Td right className="font-bold">{money(s.estimate.total_amount)}</Td></Tr>
            </Table>
            {s.plan && <div className="mt-4 max-w-md"><p className="text-xs text-surface-500 mb-1">Médicos (límite del plan: {s.plan.doctors_limit}) · Consultas/mes: {s.plan.consultations_limit}</p><ProgressBar value={s.seats} max={Math.max(s.plan.included_users, s.seats)} color={s.seats > s.plan.included_users ? 'warning' : 'success'} /></div>}
          </Card>

          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-1">Add-ons</h2>
            <p className="text-sm text-surface-500 mb-4">Funciones extra que activa nuestro equipo para tu clínica. Para contratar uno nuevo, contacta con nosotros.</p>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {s.addons.map((a: any) => (
                <div key={a.code} className={`border rounded-lg p-4 ${a.enabled ? 'border-success-200 bg-success-50' : 'border-surface-200'}`}>
                  <div className="flex items-center justify-between">
                    <div className="font-medium text-surface-900">{a.name}</div>
                    {a.enabled ? <Badge variant="success">Activo</Badge> : <Badge><IconLock className="w-3 h-3 mr-1" />No contratado</Badge>}
                  </div>
                  <p className="text-sm text-surface-600 mt-1">{a.description}</p>
                  <p className="text-sm font-medium text-surface-800 mt-2">{money(a.price)} / mes{a.pricing_model === 'per_user' ? ' por usuario' : ''}</p>
                </div>
              ))}
            </div>
          </Card>

          <Card padding={false}>
            <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Facturas de Telemed</h2></div>
            <Table head={['Mes', 'Vencimiento', { label: 'Importe', right: true }, { label: 'Estado', center: true }]}
              empty={<p className="text-sm text-surface-500 p-6">Aún no hay facturas emitidas.</p>}>
              {s.invoices.map((i: any) => <Tr key={i.id}><Td>{i.month}</Td><Td>{fmtDate(i.due_date)}</Td><Td right>{money(i.total_amount)}</Td><Td center><StatusBadge status={i.status} /></Td></Tr>)}
            </Table>
          </Card>
        </div>
      )}
    </SidebarLayout>
  )
}
