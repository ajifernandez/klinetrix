'use client'

import { useMemo, useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Spinner, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus, IconSearch } from '@/components/ui/icons'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

const EMPTY = { full_name: '', email: '', phone: '', phone_secondary: '', tax_id: '', address: '' }

export default function AdminPatientsPage() {
  const { session } = useSession()
  const { data, loading, reload } = useLoad<any[]>('/admin/patients')
  const [q, setQ] = useState('')
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState(EMPTY)
  const act = useAction()

  const rows = useMemo(() => {
    const t = q.trim().toLowerCase()
    return (data || []).filter((p) => !t || `${p.full_name} ${p.email} ${p.phone} ${p.phone_secondary}`.toLowerCase().includes(t))
  }, [data, q])

  const create = () => act.run(async () => {
    await api('/admin/patients', { method: 'POST', json: Object.fromEntries(Object.entries(form).map(([k, v]) => [k, v || null])) })
    setCreating(false)
    setForm(EMPTY)
    reload()
  })

  return (
    <SidebarLayout title="Pacientes" subtitle="Alta, datos de contacto y consentimientos"
      rightActions={can(session, 'patients.write') && <Button size="sm" onClick={() => setCreating(true)}><IconPlus className="w-4 h-4" />Nuevo paciente</Button>}>
      <div className="relative mb-4 max-w-md">
        <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-500 dark:text-surface-400" />
        <Input data-testid="admin-patient-search" className="pl-10" placeholder="Buscar por nombre, email o teléfono…" value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Paciente', 'Email', 'Teléfono', '']}
            empty={<EmptyState title="Sin pacientes" description="Da de alta al primer paciente o comparte el enlace de reservas." />}>
            {rows.map((p) => (
              <Tr key={p.id}>
                <Td>
                  <Link href={`/admin/patients/${p.id}`} className="font-medium text-brand-600 hover:underline">{p.full_name || '—'}</Link>
                  {p.email_is_suppressed && <Badge variant="warning" className="ml-2">Email no entregable</Badge>}
                </Td>
                <Td>{p.email}</Td>
                <Td>{p.phone || '—'}{p.phone_secondary && <div className="text-xs text-surface-500">Secundario: {p.phone_secondary}</div>}</Td>
                <Td right><Link href={`/admin/patients/${p.id}`}><Button size="sm" variant="secondary">Ficha</Button></Link></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <Modal open={creating} onClose={() => setCreating(false)} title="Nuevo paciente">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Nombre completo" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Teléfono principal" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            <Input label="NIF (para facturar)" value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} />
          </div>
          <Input label="Teléfono secundario (opcional)" value={form.phone_secondary} onChange={(e) => setForm({ ...form, phone_secondary: e.target.value })} />
          <Input label="Dirección" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCreating(false)}>Cancelar</Button><Button onClick={create} disabled={act.busy || !form.full_name || !form.email || (Boolean(form.phone_secondary.trim()) && !form.phone.trim())}>Crear</Button></div>
        </div>
      </Modal>
    </SidebarLayout>
  )
}
