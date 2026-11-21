'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, Modal, Spinner, Table, Td, Tr, EmptyState } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

type Svc = { first_visit_discount_pct?: number; id?: number; name: string; specialty: string | null; price: number; tax_pct: number; duration_minutes: number; is_active: boolean }
const EMPTY: Svc = { name: '', specialty: '', price: 0, tax_pct: 0, duration_minutes: 30, first_visit_discount_pct: 0, is_active: true }

export default function ServicesPage() {
  const { data, loading, reload } = useLoad<Svc[]>('/clinic/services')
  const [edit, setEdit] = useState<Svc | null>(null)
  const act = useAction()

  const save = () => act.run(async () => {
    const body = { ...edit, specialty: edit!.specialty || null }
    await api(edit!.id ? `/clinic/services/${edit!.id}` : '/clinic/services', { method: edit!.id ? 'PATCH' : 'POST', json: body })
    setEdit(null)
    reload()
  })
  const toggle = (s: Svc) => act.run(async () => { await api(`/clinic/services/${s.id}`, { method: 'PATCH', json: { is_active: !s.is_active } }); reload() })

  return (
    <SidebarLayout title="Tarifas y servicios" subtitle="Precios que se aplican al facturar consultas"
      rightActions={<Button size="sm" onClick={() => setEdit({ ...EMPTY })}><IconPlus className="w-4 h-4" />Nuevo servicio</Button>}>
      {act.error && !edit && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Servicio', 'Especialidad', { label: 'Duración', right: true }, { label: 'Precio', right: true }, { label: '1.ª visita', right: true }, { label: 'IVA', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin tarifas" description="Crea tus servicios (primera consulta, revisión, videoconsulta…) con su precio." />}>
            {(data || []).map((s) => (
              <Tr key={s.id}>
                <Td className="font-medium text-surface-900">{s.name}</Td>
                <Td>{s.specialty || 'Todas'}</Td>
                <Td right>{s.duration_minutes} min</Td>
                <Td right className="font-medium">{money(s.price)}</Td>
                <Td right>{s.first_visit_discount_pct ? <Badge variant="success">{s.first_visit_discount_pct === 100 ? 'Gratis' : `-${s.first_visit_discount_pct}%`}</Badge> : '—'}</Td>
                <Td right>{s.tax_pct}%</Td>
                <Td center>{s.is_active ? <Badge variant="success">Activo</Badge> : <Badge>Inactivo</Badge>}</Td>
                <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => setEdit(s)}>Editar</Button><Button size="sm" variant="ghost" onClick={() => toggle(s)}>{s.is_active ? 'Desactivar' : 'Activar'}</Button></div></Td>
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
            <Input label="Descuento en la primera consulta del paciente (%) — 100 = primera gratis" type="number" min={0} max={100} value={edit.first_visit_discount_pct ?? 0} onChange={(e) => setEdit({ ...edit, first_visit_discount_pct: Number(e.target.value) })} />
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.name}>Guardar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
