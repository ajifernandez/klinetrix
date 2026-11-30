'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, Modal, Select, Spinner, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus, IconEye } from '@/components/ui/icons'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

const ROLES = [
  { value: 'owner', label: 'Propietario' },
  { value: 'medical_admin', label: 'Admin médico' },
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
  const { data: membershipData, reload: reloadMemberships } = useLoad<any>('/clinic/memberships')
  const [creating, setCreating] = useState(false)
  const [form, setForm] = useState({ email: '', role: 'specialist' })
  const [temp, setTemp] = useState<{ email: string; password: string } | null>(null)
  const [fiscal, setFiscal] = useState<any>(null)
  const [invitationNotice, setInvitationNotice] = useState<{
    id: number
    email: string
    inviteUrl: string
    emailSent: boolean | null
    source: 'created' | 'resent' | 'link'
    copied: boolean
    copyFailed: boolean
  } | null>(null)
  const act = useAction()
  const isOwner = session?.role === 'owner' || session?.is_superuser

  const patch = (u: any, body: any) => act.run(async () => { await api(`/clinic/staff/${u.id}`, { method: 'PATCH', json: body }); reload() })
  const create = () => act.run(async () => {
    const result = await api<any>('/clinic/memberships/invitations', { method: 'POST', json: form })
    setInvitationNotice({
      id: result.id,
      email: result.email,
      inviteUrl: result.invite_url,
      emailSent: result.email_sent,
      source: 'created',
      copied: false,
      copyFailed: false,
    })
    setCreating(false)
    setForm({ email: '', role: 'specialist' })
    reloadMemberships()
  })
  const resendInvitation = (invite: any) => act.run(async () => {
    const result = await api<any>(`/clinic/memberships/invitations/${invite.id}/resend`, { method: 'POST' })
    setInvitationNotice({
      id: invite.id,
      email: invite.email,
      inviteUrl: result.invite_url,
      emailSent: result.email_sent,
      source: 'resent',
      copied: false,
      copyFailed: false,
    })
    reloadMemberships()
  })
  const copyInvitationLink = (invite: any) => act.run(async () => {
    let notice = invitationNotice?.id === invite.id ? invitationNotice : null
    if (!notice) {
      const result = await api<any>(`/clinic/memberships/invitations/${invite.id}/link`, { method: 'POST' })
      notice = {
        id: invite.id,
        email: invite.email,
        inviteUrl: result.invite_url,
        emailSent: null,
        source: 'link',
        copied: false,
        copyFailed: false,
      }
      setInvitationNotice(notice)
      reloadMemberships()
    }
    try {
      await navigator.clipboard.writeText(notice.inviteUrl)
      setInvitationNotice({ ...notice, copied: true, copyFailed: false })
    } catch {
      setInvitationNotice({ ...notice, copied: false, copyFailed: true })
    }
  })
  const reset = async (u: any) => (await confirmDialog(`¿Generar nueva contraseña temporal para ${u.email}?`)) && act.run(async () => {
    const r = await api<any>(`/clinic/staff/${u.id}/reset-password`, { method: 'POST' })
    setTemp({ email: u.email, password: r.temporary_password })
  })

  return (
    <SidebarLayout title="Equipo" subtitle="Usuarios, roles y comisiones de tu clínica"
      rightActions={can(session, 'staff.manage') && <Button size="sm" onClick={() => { setInvitationNotice(null); setCreating(true) }}><IconPlus className="w-4 h-4" />Invitar usuario</Button>}>
      {act.error && !creating && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {invitationNotice && (
        <Alert variant={invitationNotice.emailSent === false ? 'warning' : 'success'} className="mb-4">
          <p>
            {invitationNotice.emailSent === false
              ? `No se pudo enviar el correo a ${invitationNotice.email}, pero la invitación sigue activa. Copia el enlace para compartirlo por otro medio.`
              : invitationNotice.source === 'link'
                ? `Se generó un enlace nuevo para ${invitationNotice.email}; los enlaces anteriores ya no son válidos.`
                : `${invitationNotice.source === 'resent' ? 'Invitación reenviada' : 'Invitación enviada'} a ${invitationNotice.email}. El enlace caduca en 7 días.`}
          </p>
          <div className="mt-3 flex flex-col gap-2 sm:flex-row">
            <Input aria-label="Enlace de invitación" readOnly value={invitationNotice.inviteUrl} className="font-mono text-xs" />
            <Button size="sm" variant="secondary" onClick={() => copyInvitationLink({ id: invitationNotice.id, email: invitationNotice.email })}>
              {invitationNotice.copied ? 'Copiado' : 'Copiar enlace'}
            </Button>
          </div>
          {invitationNotice.copyFailed && <p role="status" className="mt-2 text-sm">No se pudo copiar automáticamente. Selecciona el enlace y cópialo manualmente.</p>}
          <p className="mt-2 text-xs">Por seguridad, generar un enlace nuevo invalida el anterior. No compartas este enlace públicamente.</p>
        </Alert>
      )}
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
                  <Td>
                    <div className="space-y-1">
                      {u.is_medical_professional ? u.specialty || <span className="text-surface-500 dark:text-surface-400">Sin especialidad</span> : '—'}
                      {!['specialist', 'medical_admin'].includes(u.role) && (
                        <label className="flex items-center gap-1 text-xs text-surface-500">
                          <input type="checkbox" checked={!!u.is_medical_professional} disabled={me || u.is_demo}
                            onChange={(e) => patch(u, { is_medical_professional: e.target.checked })} />
                          También atiende pacientes
                        </label>
                      )}
                    </div>
                  </Td>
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

      {(membershipData?.invitations || []).length > 0 && (
        <Card className="mt-5">
          <h2 className="text-base font-semibold text-surface-900 dark:text-surface-100 mb-3">Invitaciones pendientes</h2>
          <p className="text-xs text-surface-500 mb-3">Reenviar o generar un enlace nuevo invalida el enlace anterior. Los enlaces caducan a los 7 días.</p>
          <div className="divide-y divide-surface-200 dark:divide-surface-700">
            {membershipData.invitations.map((invite: any) => (
              <div key={invite.id} className="py-3 flex items-center justify-between gap-3">
                <div><div className="text-sm font-medium">{invite.email}</div><div className="text-xs text-surface-500">{ROLE_HELP[invite.role] || invite.role} · Caduca {fmtDateTime(invite.expires_at)}</div></div>
                <div className="flex flex-wrap justify-end gap-2">
                  <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => resendInvitation(invite)}>Reenviar</Button>
                  <Button size="sm" variant="ghost" disabled={act.busy} onClick={() => copyInvitationLink(invite)}>Copiar enlace</Button>
                  <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => act.run(async () => { await api(`/clinic/memberships/invitations/${invite.id}`, { method: 'DELETE' }); reloadMemberships() })}>Revocar</Button>
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="Invitar usuario">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
          <div>
            <Select label="Rol en esta clínica" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} options={ROLES.filter((r) => r.value !== 'medical_admin' || isOwner)} />
            <p className="text-xs text-surface-500 mt-1">{ROLE_HELP[form.role]}</p>
          </div>
          <p className="text-xs text-surface-500">Si ya tiene cuenta, conservará sus credenciales y se añadirá esta clínica a su perfil. Si es nuevo, podrá crear una cuenta desde el enlace enviado.</p>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCreating(false)}>Cancelar</Button><Button onClick={create} disabled={act.busy || !form.email}>Enviar invitación</Button></div>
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
