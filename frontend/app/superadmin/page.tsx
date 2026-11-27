'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Select, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconBuilding, IconDollarSign, IconPlus, IconSettings, IconUsers } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

export default function SuperadminPage() {
  const ov = useLoad<any>('/platform/overview')
  const plans = useLoad<any[]>('/billing/plans')
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState<any>(null)
  const [f, setF] = useState({ name: '', owner_name: '', owner_email: '', plan_id: '', trial_days: 14 })
  const act = useAction()

  const create = () => act.run(async () => {
    const r = await api<any>('/platform/clinics', { method: 'POST', json: { ...f, plan_id: f.plan_id ? Number(f.plan_id) : null } })
    setCreated({ ...r, name: f.name })
    setCreating(false)
    setF({ name: '', owner_name: '', owner_email: '', plan_id: '', trial_days: 14 })
    ov.reload()
  })
  const d = ov.data

  return (
    <SidebarLayout title="Resumen de la plataforma" subtitle="Ingresos recurrentes y clientes"
      rightActions={<Button size="sm" onClick={() => setCreating(true)}><IconPlus className="w-4 h-4" />Nueva clínica</Button>}>
      {ov.error && <Alert variant="error" className="mb-4">{ov.error}</Alert>}
      {ov.loading && !d ? <Spinner /> : d && (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-5 gap-4 mb-6">
            <StatCard label={`MRR ${d.month}`} value={money(d.mrr)} color="success" icon={<IconDollarSign className="w-5 h-5" />} />
            <StatCard label="Clínicas activas" value={`${d.active_clinics} / ${d.clinics}`} icon={<IconBuilding className="w-5 h-5" />} />
            <StatCard label="Usuarios facturables" value={d.seats} icon={<IconUsers className="w-5 h-5" />} />
            <StatCard label="MRR de add-ons" value={money(d.addons_mrr)} color="brand" icon={<IconSettings className="w-5 h-5" />} />
            <StatCard label="Pendiente de cobro" value={money(d.unpaid)} color={d.unpaid ? 'warning' : 'success'} />
          </div>

          <Card padding={false} className="mb-6">
            <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Lo que factura cada clínica este mes</h2></div>
            <Table head={['Clínica', 'Plan', { label: 'Profes. / Admin', right: true }, { label: 'Puestos contratados', right: true }, { label: 'Plan', right: true }, { label: 'Extras', right: true }, { label: 'Add-ons', right: true }, { label: 'Total mes', right: true }, { label: 'Estado', center: true }]}
              empty={<EmptyState title="Sin clínicas" description="Crea la primera clínica cliente." />}>
              {d.rows.map((r: any) => (
                <Tr key={r.clinic_id}>
                  <Td><Link href={`/superadmin/clinics/${r.clinic_id}`} className="font-medium text-brand-600 hover:underline">{r.name}</Link>
                    {r.addon_list.length > 0 && <div className="flex gap-1 mt-1 flex-wrap">{r.addon_list.map((a: string) => <Badge key={a} variant="info">{a}</Badge>)}</div>}</Td>
                  <Td>{r.plan || <span className="text-warning-700">Sin plan</span>}</Td>
                  <Td right>{r.doctors} / {r.admins}</Td>
                  <Td right>{r.workstations}{r.excess_workstations > 0 ? <span className="text-xs text-warning-700"> (+{r.excess_workstations})</span> : null}</Td>
                  <Td right>{money(r.plan_price)}</Td>
                  <Td right>{money(r.excess)}</Td>
                  <Td right>{money(r.addons)}</Td>
                  <Td right className="font-semibold text-surface-900">{money(r.total)}</Td>
                  <Td center>{r.access_mode === 'read_only' ? <Badge variant="warning">Solo lectura</Badge> : <StatusBadge status={r.access_mode || r.status} />}</Td>
                </Tr>
              ))}
            </Table>
          </Card>

          {d.addon_revenue.length > 0 && (
            <Card className="mb-6">
              <h2 className="text-base font-semibold text-surface-900 mb-3">Ingresos por add-on</h2>
              <div className="flex flex-wrap gap-6">{d.addon_revenue.map((a: any) => <div key={a.addon}><div className="text-xs text-surface-500">{a.addon}</div><div className="text-lg font-semibold">{money(a.amount)}</div></div>)}</div>
            </Card>
          )}
        </>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="Nueva clínica">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Nombre de la clínica" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Propietario/a" value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} />
            <Input label="Email del propietario" type="email" value={f.owner_email} onChange={(e) => setF({ ...f, owner_email: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Select label="Plan" value={f.plan_id} onChange={(e) => setF({ ...f, plan_id: e.target.value })} options={[{ value: '', label: 'Sin plan' }, ...(plans.data || []).map((p) => ({ value: String(p.id), label: `${p.name} — ${money(p.monthly_price)}` }))]} />
            <Input label="Días de prueba" type="number" value={f.trial_days} onChange={(e) => setF({ ...f, trial_days: Number(e.target.value) })} />
          </div>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCreating(false)}>Cancelar</Button><Button onClick={create} disabled={act.busy || !f.name || !f.owner_email || !f.owner_name}>Crear clínica</Button></div>
        </div>
      </Modal>

      <Modal open={!!created} onClose={() => setCreated(null)} title="Clínica creada">
        {created && (
          <div className="space-y-3 text-sm">
            <p>Entrega al propietario sus credenciales de acceso a <strong>{created.name}</strong>. Deberá cambiar la contraseña al entrar.</p>
            <div className="p-3 bg-surface-100 rounded-lg space-y-1 select-all"><div>Email: <strong>{created.owner_email}</strong></div><div>Contraseña temporal: <strong className="font-mono">{created.temporary_password}</strong></div><div>Reservas: <code>/booking?clinic={created.slug}</code></div></div>
            <div className="flex justify-end gap-2"><Link href={`/superadmin/clinics/${created.clinic_id}`}><Button variant="secondary">Configurar add-ons</Button></Link><Button onClick={() => setCreated(null)}>Cerrar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
