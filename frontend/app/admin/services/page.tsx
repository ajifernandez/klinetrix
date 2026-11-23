'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, Modal, Spinner, Table, Td, Tr, EmptyState } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

type Svc = { id?: number; name: string; specialty: string | null; price: number; tax_pct: number; duration_minutes: number; is_active: boolean }
const EMPTY: Svc = { name: '', specialty: '', price: 0, tax_pct: 0, duration_minutes: 30, is_active: true }

type PrivateRate = { id?: number; month: string; specialty: string | null; price: number; is_active: boolean }
const EMPTY_RATE: PrivateRate = { month: new Date().toISOString().slice(0, 7), specialty: '', price: 0, is_active: true }

export default function ServicesPage() {
  const { data, loading, reload } = useLoad<Svc[]>('/clinic/services')
  const [edit, setEdit] = useState<Svc | null>(null)
  const act = useAction()

  const rates = useLoad<PrivateRate[]>('/clinic/private-rates')
  const [rateEdit, setRateEdit] = useState<PrivateRate | null>(null)
  const rateAct = useAction()

  const save = () => act.run(async () => {
    const body = { ...edit, specialty: edit!.specialty || null }
    await api(edit!.id ? `/clinic/services/${edit!.id}` : '/clinic/services', { method: edit!.id ? 'PATCH' : 'POST', json: body })
    setEdit(null)
    reload()
  })
  const toggle = (s: Svc) => act.run(async () => { await api(`/clinic/services/${s.id}`, { method: 'PATCH', json: { is_active: !s.is_active } }); reload() })

  const saveRate = () => rateAct.run(async () => {
    const body = { ...rateEdit, specialty: rateEdit!.specialty || null }
    await api(rateEdit!.id ? `/clinic/private-rates/${rateEdit!.id}` : '/clinic/private-rates', { method: rateEdit!.id ? 'PATCH' : 'POST', json: body })
    setRateEdit(null)
    rates.reload()
  })

  return (
    <SidebarLayout title="Tarifas y servicios" subtitle="Precios de servicios y consultas privadas"
      rightActions={<div className="flex gap-2">
        <Button size="sm" variant="secondary" onClick={() => setEdit({ ...EMPTY })}><IconPlus className="w-4 h-4" />Nuevo servicio</Button>
        <Button size="sm" onClick={() => setRateEdit({ ...EMPTY_RATE })}><IconPlus className="w-4 h-4" />Nueva tarifa privada</Button>
      </div>}>
      {act.error && !edit && <Alert variant="error" className="mb-4">{act.error}</Alert>}

      <h3 className="text-lg font-semibold text-surface-900 mb-3">Servicios</h3>
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Servicio', 'Especialidad', { label: 'Duración', right: true }, { label: 'Precio', right: true }, { label: 'IVA', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin tarifas" description="Crea tus servicios (consulta, revisión, etc.) con su precio." />}>
            {(data || []).map((s) => (
              <Tr key={s.id}>
                <Td className="font-medium text-surface-900">{s.name}</Td>
                <Td>{s.specialty || 'Todas'}</Td>
                <Td right>{s.duration_minutes} min</Td>
                <Td right className="font-medium">{money(s.price)}</Td>
                <Td right>{s.tax_pct}%</Td>
                <Td center>{s.is_active ? <Badge variant="success">Activo</Badge> : <Badge>Inactivo</Badge>}</Td>
                <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => setEdit(s)}>Editar</Button><Button size="sm" variant="ghost" onClick={() => toggle(s)}>{s.is_active ? 'Desactivar' : 'Activar'}</Button></div></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <h3 className="text-lg font-semibold text-surface-900 mb-3 mt-8">Tarifas consulta privada</h3>
      <p className="text-sm text-surface-500 mb-3">Precio de consulta privada por mes. Cada compañía o especialidad puede tener un precio diferente según el mes y el año.</p>
      <Card padding={false}>
        {rates.loading ? <Spinner /> : (
          <Table head={['Mes', 'Especialidad', { label: 'Precio', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin tarifas privadas" description="Define el precio de consulta privada por mes. Si no hay tarifa, se usa el precio del servicio." />}>
            {(rates.data || []).map((r) => (
              <Tr key={r.id}>
                <Td className="font-medium text-surface-900">{r.month}</Td>
                <Td>{r.specialty || 'Todas'}</Td>
                <Td right className="font-medium">{money(r.price)}</Td>
                <Td center>{r.is_active ? <Badge variant="success">Activo</Badge> : <Badge>Inactivo</Badge>}</Td>
                <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => setRateEdit(r)}>Editar</Button></div></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'Editar servicio' : 'Nuevo servicio'}>
        {edit && (
          <div className="space-y-4">
            {act.error && <Alert variant="error">{act.error}</Alert>}
            <Input label="Nombre" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
            <Input label="Especialidad (vacío = todas)" value={edit.specialty || ''} onChange={(e) => setEdit({ ...edit, specialty: e.target.value })} />
            <div className="grid grid-cols-3 gap-3">
              <Input label="Precio (€)" type="number" step="0.01" value={edit.price} onChange={(e) => setEdit({ ...edit, price: Number(e.target.value) })} />
              <Input label="IVA %" type="number" value={edit.tax_pct} onChange={(e) => setEdit({ ...edit, tax_pct: Number(e.target.value) })} />
              <Input label="Minutos" type="number" value={edit.duration_minutes} onChange={(e) => setEdit({ ...edit, duration_minutes: Number(e.target.value) })} />
            </div>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.name}>Guardar</Button></div>
          </div>
        )}
      </Modal>

      <Modal open={!!rateEdit} onClose={() => setRateEdit(null)} title={rateEdit?.id ? 'Editar tarifa privada' : 'Nueva tarifa privada'}>
        {rateEdit && (
          <div className="space-y-4">
            {rateAct.error && <Alert variant="error">{rateAct.error}</Alert>}
            <Input label="Mes (YYYY-MM)" type="month" value={rateEdit.month} onChange={(e) => setRateEdit({ ...rateEdit, month: e.target.value })} />
            <Input label="Especialidad (vacío = todas)" value={rateEdit.specialty || ''} onChange={(e) => setRateEdit({ ...rateEdit, specialty: e.target.value })} />
            <Input label="Precio consulta (€)" type="number" step="0.01" value={rateEdit.price} onChange={(e) => setRateEdit({ ...rateEdit, price: Number(e.target.value) })} />
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setRateEdit(null)}>Cancelar</Button><Button onClick={saveRate} disabled={rateAct.busy || !rateEdit.month || !rateEdit.price}>Guardar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
