'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

type Ins = { id?: number; name: string; tax_id: string | null; email: string | null; phone: string | null; address: string | null; payment_days: number; default_coverage_pct: number; is_active: boolean }
const EMPTY: Ins = { name: '', tax_id: '', email: '', phone: '', address: '', payment_days: 30, default_coverage_pct: 100, is_active: true }

export default function InsurersPage() {
  const { session } = useSession()
  const { data, loading, reload } = useLoad<Ins[]>('/clinic/insurers')
  const [edit, setEdit] = useState<Ins | null>(null)
  const [statement, setStatement] = useState<any>(null)
  const act = useAction()
  const manage = can(session, 'insurance.manage')

  const save = () => act.run(async () => {
    await api(edit!.id ? `/clinic/insurers/${edit!.id}` : '/clinic/insurers', { method: edit!.id ? 'PATCH' : 'POST', json: edit })
    setEdit(null)
    reload()
  })
  const openStatement = (i: Ins) => act.run(async () => setStatement(await api(`/clinic/insurers/${i.id}/statement`)))

  return (
    <SidebarLayout title="Aseguradoras" subtitle="Convenios, pólizas y liquidación de cobros a mutuas"
      rightActions={manage && <Button size="sm" onClick={() => setEdit({ ...EMPTY })}><IconPlus className="w-4 h-4" />Nueva aseguradora</Button>}>
      {act.error && !edit && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Aseguradora', 'CIF', 'Contacto', { label: 'Cobertura típica', right: true }, { label: 'Plazo pago', right: true }, { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin aseguradoras" description="Da de alta Adeslas, Sanitas, DKV… para asociar pólizas a pacientes y facturarles." />}>
            {(data || []).map((i) => (
              <Tr key={i.id}>
                <Td className="font-medium text-surface-900">{i.name}</Td>
                <Td>{i.tax_id || '—'}</Td>
                <Td>{i.email || i.phone || '—'}</Td>
                <Td right>{i.default_coverage_pct}%</Td>
                <Td right>{i.payment_days} días</Td>
                <Td center>{i.is_active ? <Badge variant="success">Activa</Badge> : <Badge>Inactiva</Badge>}</Td>
                <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => openStatement(i)}>Liquidación</Button>{manage && <Button size="sm" variant="ghost" onClick={() => setEdit(i)}>Editar</Button>}</div></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <Modal open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? 'Editar aseguradora' : 'Nueva aseguradora'}>
        {edit && (
          <div className="space-y-4">
            {act.error && <Alert variant="error">{act.error}</Alert>}
            <Input label="Nombre" value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} />
            <div className="grid grid-cols-2 gap-3">
              <Input label="CIF" value={edit.tax_id || ''} onChange={(e) => setEdit({ ...edit, tax_id: e.target.value })} />
              <Input label="Teléfono" value={edit.phone || ''} onChange={(e) => setEdit({ ...edit, phone: e.target.value })} />
            </div>
            <Input label="Email de facturación" value={edit.email || ''} onChange={(e) => setEdit({ ...edit, email: e.target.value })} />
            <Input label="Dirección" value={edit.address || ''} onChange={(e) => setEdit({ ...edit, address: e.target.value })} />
            <div className="grid grid-cols-2 gap-3">
              <Input label="Cobertura habitual %" type="number" value={edit.default_coverage_pct} onChange={(e) => setEdit({ ...edit, default_coverage_pct: Number(e.target.value) })} />
              <Input label="Plazo de pago (días)" type="number" value={edit.payment_days} onChange={(e) => setEdit({ ...edit, payment_days: Number(e.target.value) })} />
            </div>
            <label className="flex items-center gap-2 text-sm"><input type="checkbox" checked={edit.is_active} onChange={(e) => setEdit({ ...edit, is_active: e.target.checked })} />Convenio activo</label>
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setEdit(null)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !edit.name}>Guardar</Button></div>
          </div>
        )}
      </Modal>

      <Modal open={!!statement} onClose={() => setStatement(null)} title={`Liquidación — ${statement?.insurer?.name || ''}`}>
        {statement && (
          <div className="space-y-4">
            <div className="grid grid-cols-3 gap-3">
              <StatCard label="Facturado" value={money(statement.invoiced)} />
              <StatCard label="Cobrado" value={money(statement.collected)} color="success" />
              <StatCard label="Pendiente" value={money(statement.pending)} color="warning" />
            </div>
            <Table head={['Factura', 'Fecha', 'Paciente', { label: 'Importe', right: true }, { label: 'Estado', center: true }]}
              empty={<p className="text-sm text-surface-500 py-4">Sin facturas a esta aseguradora todavía.</p>}>
              {statement.invoices.map((v: any) => (
                <Tr key={v.id}><Td>{v.number}</Td><Td>{fmtDate(v.issue_date)}</Td><Td>{v.patient_name}</Td><Td right>{money(v.total)}</Td><Td center><StatusBadge status={v.status} /></Td></Tr>
              ))}
            </Table>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
