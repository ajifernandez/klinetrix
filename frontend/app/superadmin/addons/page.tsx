'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Field, Input, Modal, Select, Spinner, Table, Td, Tr, Toggle, inputCls } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

type Addon = { included_units?: number; unit_price?: number; unit_label?: string | null; released?: boolean; code: string; name: string; description: string | null; monthly_price: number; pricing_model: string; is_active: boolean; clinics_enabled: number }
const NEW: Partial<Addon> = { code: '', name: '', description: '', monthly_price: 0, pricing_model: 'flat', is_active: true, released: true }

export default function AddonsPage() {
  const { data, loading, reload } = useLoad<Addon[]>('/platform/addons')
  const [edit, setEdit] = useState<Partial<Addon> & { isNew?: boolean } | null>(null)
  const act = useAction()

  const save = () => act.run(async () => {
    const { code, name, description, monthly_price, pricing_model, is_active, released, included_units, unit_price, unit_label, isNew } = edit!
    const metered = { included_units: included_units || 0, unit_price: unit_price || 0, unit_label: unit_label || null }
    if (isNew) await api('/platform/addons', { method: 'POST', json: { code, name, description, monthly_price, pricing_model, is_active, released, ...metered } })
    else await api(`/platform/addons/${code}`, { method: 'PATCH', json: { name, description, monthly_price, pricing_model, is_active, released, ...metered } })
    setEdit(null)
    reload()
  })

  return (
    <SidebarLayout title="Catálogo de add-ons" subtitle="Funciones extra que activas por clínica"
      rightActions={<Button size="sm" onClick={() => setEdit({ ...NEW, isNew: true })}><IconPlus className="w-4 h-4" />Nuevo add-on</Button>}>
      <Alert variant="info" className="mb-4">Un add-on solo se muestra y funciona en las clínicas donde lo actives (ficha de la clínica → Add-ons). Se suma automáticamente a su factura mensual.</Alert>
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Add-on', 'Código', { label: 'Precio', right: true }, 'Modelo', { label: 'Clínicas', right: true }, { label: 'Estado', center: true }, '']}>
            {(data || []).map((a) => (
              <Tr key={a.code}>
                <Td><div className="font-medium text-surface-900">{a.name}</div><div className="text-xs text-surface-500 max-w-md">{a.description}</div></Td>
                <Td><code className="text-xs">{a.code}</code></Td>
                <Td right className="font-medium">{money(a.monthly_price)}/mes</Td>
                <Td>{({ per_user: 'Por usuario administrativo', per_unit: 'Por unidad (licencias)', metered: `Bono ${a.included_units} ${a.unit_label || ''} + ${money(a.unit_price || 0)}/u` } as Record<string, string>)[a.pricing_model] || 'Fijo por clínica'}</Td>
                <Td right>{a.clinics_enabled}</Td>
                <Td center>{!a.is_active ? <Badge>Retirado</Badge> : a.released === false ? <Badge variant="warning">Próximamente</Badge> : <Badge variant="success">En venta</Badge>}</Td>
                <Td right><Button size="sm" variant="secondary" onClick={() => setEdit(a)}>Editar</Button></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.isNew ? 'Nuevo add-on' : 'Editar add-on'}>
        {edit && (
          <div className="space-y-4">
            {act.error && <Alert variant="error">{act.error}</Alert>}
            <Input label="Código (único, minúsculas y _)" disabled={!edit.isNew} value={edit.code || ''} onChange={(e) => setEdit({ ...edit, code: e.target.value })} />
            <Input label="Nombre" value={edit.name || ''} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
            <Field label="Descripción"><textarea className={inputCls} rows={2} value={edit.description || ''} onChange={(e) => setEdit({ ...edit, description: e.target.value })} /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Input label="Precio mensual (€)" type="number" step="0.01" value={edit.monthly_price ?? 0} onChange={(e) => setEdit({ ...edit, monthly_price: Number(e.target.value) })} />
              <Select label="Modelo de precio" value={edit.pricing_model} onChange={(e) => setEdit({ ...edit, pricing_model: e.target.value })} options={[{ value: 'flat', label: 'Fijo por clínica' }, { value: 'per_user', label: 'Por usuario administrativo' }, { value: 'per_unit', label: 'Por unidad (p. ej. tabletas)' }, { value: 'metered', label: 'Por consumo (bono + exceso)' }]} />
            </div>
            {edit.pricing_model === 'metered' && (
              <div className="grid grid-cols-3 gap-3">
                <Input label="Unidades incluidas" type="number" value={edit.included_units ?? 0} onChange={(e) => setEdit({ ...edit, included_units: Number(e.target.value) })} />
                <Input label="Precio unidad extra (€)" type="number" step="0.001" value={edit.unit_price ?? 0} onChange={(e) => setEdit({ ...edit, unit_price: Number(e.target.value) })} />
                <Input label="Unidad (mensajes, minutos…)" value={edit.unit_label || ''} onChange={(e) => setEdit({ ...edit, unit_label: e.target.value })} />
              </div>
            )}
            <div className="flex items-center gap-3 text-sm"><Toggle checked={!!edit.is_active} onChange={(v) => setEdit({ ...edit, is_active: v })} />Visible en el catálogo</div>
            <div className="flex items-center gap-3 text-sm"><Toggle checked={edit.released !== false} onChange={(v) => setEdit({ ...edit, released: v })} />Funcionalidad ya disponible (desmárcalo si está en desarrollo → “Próximamente”)</div>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.code || !edit.name}>Guardar</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
