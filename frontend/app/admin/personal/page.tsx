'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, Modal, Select, Spinner, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus, IconEye } from '@/components/ui/icons'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

const ROLES = [
  { value: 'owner', label: 'Propietario' }, { value: 'medical_admin', label: 'Admin médico' },
  { value: 'administration', label: 'Administración' }, { value: 'reception', label: 'Recepción' },
  { value: 'specialist', label: 'Médico' },
]
const ROLE_HELP: Record<string, string> = {
  owner: 'Acceso total: facturación, liquidaciones, ajustes y suscripción.',
  medical_admin: 'Gestiona personal, pacientes, historias y auditoría.',
  administration: 'Facturación, cobros, aseguradoras y tarifas.',
  reception: 'Citas, pacientes y cobros en mostrador.',
  specialist: 'Su agenda e historias clínicas.',
}

export default function StaffPage() {
  const { session } = useSession()
  const { data, loading, reload } = useLoad<any[]>('/clinic/staff')
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ email: '', full_name: '', role: 'specialist', specialty: '', license_number: '' })
  const [temp, setTemp] = useState<{ email: string; password: string } | null>(null)
  const [fiscal, setFiscal] = useState<any>(null)
  const act = useAction()
  const isOwner = session?.role === 'owner' || session?.is_superuser

  const patch = (u: any, body: any) => act.run(async () => { await api(`/clinic/staff/${u.id}`, { method: 'PATCH', json: body }); reload() })
  const create = () => act.run(async () => {
    const r = await api<any>('/auth/register-medical-professional', { method: 'POST', json: { ...form, specialty: form.specialty || null, license_number: form.license_number || null } })
    setTemp({ email: form.email, password: r.temporary_password })
    setCreating(false)
    setForm({ email: '', full_name: '', role: 'specialist', specialty: '', license_number: '' })
    reload()
  })
  const reset = (u: any) => confirm(`¿Generar nueva contraseña temporal para ${u.email}?`) && act.run(async () => {
    const r = await api<any>(`/clinic/staff/${u.id}/reset-password`, { method: 'POST' })
    setTemp({ email: u.email, password: r.temporary_password })
  })

  return (
    <SidebarLayout title="Equipo" subtitle="Usuarios, roles y comisiones de tu clínica"
      rightActions={can(session, 'staff.manage') && <Button size="sm" onClick={() => setCreating(true)}><IconPlus className="w-4 h-4" />Nuevo usuario</Button>}>
      {act.error && !creating && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Usuario', 'Rol', 'Especialidad', { label: '% comisión', right: true }, 'Último acceso', { label: 'Estado', center: true }, '']}>
            {(data || []).map((u) => {
              const me = u.id === session?.id
              return (
                <Tr key={u.id}>
                  <Td>
                    <div className="flex items-center gap-2">
                      <div>
                        <div className="font-medium text-surface-900">{u.full_name || u.email}</div>
                        <div className="text-xs text-surface-500">{u.email}</div>
                      </div>
                      {u.is_demo && (
                        <div className="relative group">
                          <Badge variant="neutral" className="cursor-help">Demo</Badge>
                          <div className="absolute bottom-full left-1/2 -translate-x-1/2 mb-2 px-3 py-2 bg-surface-900 text-white text-xs rounded-lg opacity-0 group-hover:opacity-100 pointer-events-none whitespace-nowrap z-50 shadow-lg">
                            Contraseña: <span className="font-mono font-bold">{u.demo_password}</span>
                            <div className="absolute top-full left-1/2 -translate-x-1/2 -mt-1 w-2 h-2 bg-surface-900 rotate-45"></div>
                          </div>
                        </div>
                      )}
                    </div>
                  </Td>
                  <Td>
                    <div className="w-40"><Select value={u.role || ''} disabled={me || (u.role === 'owner' && !isOwner) || u.is_demo} onChange={(e) => patch(u, { role: e.target.value })}
                      options={ROLES.filter((r) => r.value !== 'owner' || isOwner)} /></div>
                  </Td>
                  <Td>{u.is_medical_professional ? u.specialty || <span className="text-surface-400">Sin especialidad</span> : '—'}</Td>
                  <Td right>
                    {u.is_medical_professional
                      ? <input type="number" min={0} max={100} defaultValue={u.commission_pct} className="w-20 px-2 py-1 border border-surface-300 rounded-md text-sm text-right"
                          onBlur={(e) => Number(e.target.value) !== u.commission_pct && patch(u, { commission_pct: Number(e.target.value) })} />
                      : '—'}
                  </Td>
                  <Td>{fmtDateTime(u.last_login)}</Td>
                  <Td center>{u.is_active ? <Badge variant="success">Activo</Badge> : <Badge variant="danger">Inactivo</Badge>}</Td>
                  <Td right>
                    <div className="flex gap-2 justify-end">
                      {u.is_medical_professional && <Button size="sm" variant="ghost" onClick={() => setFiscal({ ...u })}>Datos fiscales</Button>}
                      {!u.is_demo && <Button size="sm" variant="ghost" onClick={() => reset(u)}>Nueva contraseña</Button>}
                      {!me && !u.is_demo && <Button size="sm" variant={u.is_active ? 'ghost' : 'secondary'} onClick={() => patch(u, { is_active: !u.is_active })}>{u.is_active ? 'Desactivar' : 'Activar'}</Button>}
                    </div>
                  </Td>
                </Tr>
              )
            })}
          </Table>
        )}
      </Card>
      <p className="text-xs text-surface-500 mt-3">Cada usuario activo cuenta como un asiento en tu suscripción. Desactiva a quien ya no use la plataforma.</p>

      <Modal open={creating} onClose={() => setCreating(false)} title="Nuevo usuario">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Nombre completo" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
          <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <div>
            <Select label="Rol" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} options={ROLES.filter((r) => r.value !== 'owner' || isOwner)} />
            <p className="text-xs text-surface-500 mt-1">{ROLE_HELP[form.role]}</p>
          </div>
          {form.role === 'specialist' && (
            <div className="grid grid-cols-2 gap-3">
              <Input label="Especialidad" value={form.specialty} onChange={(e) => setForm({ ...form, specialty: e.target.value })} />
              <Input label="Nº colegiado" value={form.license_number} onChange={(e) => setForm({ ...form, license_number: e.target.value })} />
            </div>
          )}
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCreating(false)}>Cancelar</Button><Button onClick={create} disabled={act.busy || !form.email || !form.full_name}>Crear usuario</Button></div>
        </div>
      </Modal>

      <Modal open={!!fiscal} onClose={() => setFiscal(null)} title={`Datos fiscales — ${fiscal?.full_name || ''}`}>
        {fiscal && (
          <div className="space-y-4">
            <p className="text-xs text-surface-500">Se usan en las autofacturas que la clínica emite en nombre del profesional.</p>
            <Input label="NIF" value={fiscal.tax_id || ''} onChange={(e) => setFiscal({ ...fiscal, tax_id: e.target.value })} />
            <Input label="Dirección fiscal" value={fiscal.address || ''} onChange={(e) => setFiscal({ ...fiscal, address: e.target.value })} />
            <Input label="Nº colegiado" value={fiscal.license_number || ''} onChange={(e) => setFiscal({ ...fiscal, license_number: e.target.value })} />
            <Input label="Retención IRPF %" type="number" value={fiscal.irpf_pct ?? ''} onChange={(e) => setFiscal({ ...fiscal, irpf_pct: e.target.value === '' ? null : Number(e.target.value) })} />
            <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setFiscal(null)}>Cancelar</Button>
              <Button disabled={act.busy} onClick={() => act.run(async () => { await api(`/clinic/staff/${fiscal.id}`, { method: 'PATCH', json: { tax_id: fiscal.tax_id || null, address: fiscal.address || null, license_number: fiscal.license_number || null, irpf_pct: fiscal.irpf_pct } }); setFiscal(null); reload() })}>Guardar</Button></div>
          </div>
        )}
      </Modal>

      <Modal open={!!temp} onClose={() => setTemp(null)} title="Contraseña temporal">
        {temp && (
          <div className="space-y-3 text-sm">
            <p>Entrega estas credenciales a <strong>{temp.email}</strong>. Deberá cambiar la contraseña en su primer acceso (caduca en 24 h). No se volverá a mostrar.</p>
            <div className="p-3 bg-surface-100 rounded-lg font-mono text-base select-all">{temp.password}</div>
            <div className="flex justify-end"><Button onClick={() => setTemp(null)}>Entendido</Button></div>
          </div>
        )}
      </Modal>
    </SidebarLayout>
  )
}
