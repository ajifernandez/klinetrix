'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, Modal, Spinner, Table, Td, Toggle, Tr } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

const NEW = { name: '', description: '', monthly_price: 0, doctors_limit: 1, included_workstations: 1, included_users: 2, excess_doctor_price: 0, excess_workstation_price: 0, excess_user_price: 0, is_free: false, is_active: true }

export default function PlansPage() {
  const { data, loading, reload } = useLoad<any[]>('/billing/plans')
  const [edit, setEdit] = useState<any>(null)
  const act = useAction()
  const save = () => act.run(async () => {
    const { id, name, description, monthly_price, doctors_limit, included_workstations, included_users, excess_doctor_price, excess_workstation_price, excess_user_price, is_free, is_active } = edit
    const body = { name, description, monthly_price, doctors_limit, included_workstations, included_users, excess_doctor_price, excess_workstation_price, excess_user_price, is_free, is_active, consultations_limit: 0, rooms_limit: 0 }
    await api(id ? `/billing/plans/${id}` : '/billing/plans', { method: id ? 'PATCH' : 'POST', json: body })
    setEdit(null)
    reload()
  })
  const num = (k: string, label: string, step = '0.01') => <Input label={label} type="number" step={step} value={edit[k] ?? 0} onChange={(e) => setEdit({ ...edit, [k]: Number(e.target.value) })} />

  return (
    <SidebarLayout title="Planes" subtitle="Precios base. Las ofertas a medida de cada clínica se configuran en su ficha"
      rightActions={<Button size="sm" onClick={() => setEdit({ ...NEW })}><IconPlus className="w-4 h-4" />Nuevo plan</Button>}>
      <Alert variant="info" className="mb-4">Tarifa híbrida: cada plan incluye puestos de acceso simultáneo y cuentas médicas nominativas. Las cuentas conservan la trazabilidad individual; los puestos adicionales y profesionales nominativos se cobran por separado. El propietario y 2 administrativos están incluidos.</Alert>
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Plan', { label: 'Precio/mes', right: true }, { label: 'Puestos incl.', right: true }, { label: 'Profesionales incl.', right: true }, { label: 'Puesto extra', right: true }, { label: 'Profesional extra', right: true }, '']}>
            {(data || []).map((p) => (
              <Tr key={p.id}>
                <Td className="font-medium text-surface-900">{p.name} {p.is_free && <Badge variant="info">Gratuito</Badge>}<div className="text-xs font-normal text-surface-500 max-w-xs">{p.description}</div></Td>
                <Td right>{p.is_free ? 'Gratis' : money(p.monthly_price)}</Td>
                <Td right>{p.included_workstations}</Td><Td right>{p.doctors_limit}</Td>
                <Td right>{p.is_free ? '—' : money(p.excess_workstation_price)}</Td><Td right>{p.is_free ? '—' : money(p.excess_doctor_price)}</Td>
                <Td right><Button size="sm" variant="secondary" onClick={() => setEdit(p)}>Editar</Button></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'Editar plan' : 'Nuevo plan'}>
        {edit && (
          <div className="space-y-4">
            {act.error && <Alert variant="error">{act.error}</Alert>}
            <Input label="Nombre" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
            <Input label="Descripción" value={edit.description || ''} onChange={(e) => setEdit({ ...edit, description: e.target.value })} />
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">{num('monthly_price', 'Precio mensual (€)')}{num('included_workstations', 'Puestos simultáneos', '1')}{num('doctors_limit', 'Profesionales nominativos', '1')}{num('included_users', 'Administrativos incluidos', '1')}</div>
            <div className="grid grid-cols-2 md:grid-cols-3 gap-3">{num('excess_workstation_price', 'Puesto extra/mes (€)')}{num('excess_doctor_price', 'Profesional extra/mes (€)')}{num('excess_user_price', 'Admin extra/mes (€)')}</div>
            <div className="flex items-center gap-3 text-sm"><Toggle checked={edit.is_active !== false} onChange={(v) => setEdit({ ...edit, is_active: v })} />Disponible para elegir</div>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.name}>Guardar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
