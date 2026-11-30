'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { api, fmtDateTime } from '@/lib/api'
import { Alert, Badge, Button, Card, EmptyState, Modal, Spinner } from '@/components/ui/components'
import { confirmDialog } from '@/components/ui/confirm'

type ClinicMember = {
  id: number
  email: string
  full_name: string | null
  is_active: boolean
  created_at: string
  last_login: string | null
  membership_id: number
  membership_role: string
  membership_status: string
  is_medical_professional: boolean
}

type Invitation = {
  id: number
  email: string
  role: string
  status: string
  created_at: string
  expires_at: string
}

const roleLabels: Record<string, string> = {
  owner: 'Propietario',
  medical_admin: 'Administrador médico',
  admin: 'Administrador médico (legado)',
  administration: 'Administración',
  reception: 'Recepción',
  specialist: 'Médico / especialista',
}

export default function ClinicMembersPanel({ clinicId }: { clinicId: number }) {
  const [members, setMembers] = useState<ClinicMember[]>([])
  const [invitations, setInvitations] = useState<Invitation[]>([])
  const [loading, setLoading] = useState(true)
  const [busyId, setBusyId] = useState<number | null>(null)
  const [resetTarget, setResetTarget] = useState<ClinicMember | null>(null)
  const [ticketId, setTicketId] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const data = await api<{ members: ClinicMember[]; invitations: Invitation[] }>(`/platform/clinics/${clinicId}/members`)
      setMembers(data.members)
      setInvitations(data.invitations)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo cargar el equipo de la clínica.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { void load() }, [clinicId])

  const updateMembership = async (member: ClinicMember, change: { role?: string; status?: string }) => {
    setBusyId(member.membership_id)
    setError('')
    setMessage('')
    try {
      await api(`/platform/clinics/${clinicId}/members/${member.membership_id}`, { method: 'PATCH', json: change })
      setMessage(`Se actualizó el acceso de ${member.full_name || member.email}.`)
      await load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo actualizar la membresía.')
    } finally {
      setBusyId(null)
    }
  }

  const toggleMembership = async (member: ClinicMember) => {
    const nextStatus = member.membership_status === 'active' ? 'inactive' : 'active'
    const accepted = await confirmDialog(
      nextStatus === 'inactive'
        ? `Revocar el acceso de ${member.full_name || member.email} a esta clínica? Sus otras clínicas no cambiarán.`
        : `Restaurar el acceso de ${member.full_name || member.email} a esta clínica?`,
    )
    if (accepted) await updateMembership(member, { status: nextStatus })
  }

  const requestPasswordReset = async () => {
    if (!resetTarget) return
    setBusyId(resetTarget.id)
    setError('')
    setMessage('')
    try {
      await api(`/platform/users/${resetTarget.id}/password-reset`, { method: 'POST', json: { support_ticket_id: Number(ticketId) } })
      setMessage(`Se solicitó el envío de un enlace de restablecimiento a ${resetTarget.email}.`)
      setResetTarget(null)
      setTicketId('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo solicitar el restablecimiento.')
    } finally {
      setBusyId(null)
    }
  }

  if (loading) return <Card><Spinner /></Card>

  return (
    <div className="space-y-4">
      {error && <Alert variant="error">{error}</Alert>}
      {message && <Alert variant="success">{message}</Alert>}
      <Card padding={false}>
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-surface-200 px-6 py-4">
          <div>
            <h2 className="font-semibold text-surface-900">Equipo registrado</h2>
            <p className="mt-1 text-xs text-surface-500">Las acciones de acceso afectan solo a esta clínica. La cuenta personal y sus otras clínicas se conservan.</p>
          </div>
          <Badge variant="info">{members.length} membresías</Badge>
        </div>
        {members.length === 0 ? <EmptyState title="Sin miembros" description="Esta clínica todavía no tiene usuarios vinculados." /> : (
          <div className="divide-y divide-surface-100">
            {members.map((member) => {
              const isOwner = member.membership_role === 'owner'
              return (
                <div key={member.membership_id} data-testid={`clinic-member-${member.id}`} className="grid gap-4 px-6 py-4 lg:grid-cols-[minmax(220px,1.3fr)_minmax(180px,1fr)_minmax(160px,0.8fr)_auto] lg:items-center">
                  <div className="min-w-0">
                    <Link href={`/superadmin/users/${member.id}`} className="font-medium text-brand-700 hover:underline">
                      {member.full_name || 'Nombre no indicado'}
                    </Link>
                    <div className="truncate text-sm text-surface-600">{member.email}</div>
                    <div className="mt-1 text-xs text-surface-500">Alta {fmtDateTime(member.created_at)} · Último acceso {member.last_login ? fmtDateTime(member.last_login) : 'Nunca'}</div>
                  </div>
                  <div>
                    {isOwner ? <Badge variant="info">Propietario (protegido)</Badge> : (
                      <select
                        aria-label={`Rol de ${member.email}`}
                        className="w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm text-surface-800"
                        value={member.membership_role}
                        disabled={busyId === member.membership_id}
                        onChange={(event) => void updateMembership(member, { role: event.target.value })}
                      >
                        {Object.entries(roleLabels).filter(([role]) => role !== 'owner').map(([role, label]) => <option key={role} value={role}>{label}</option>)}
                      </select>
                    )}
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={member.membership_status === 'active' && member.is_active ? 'success' : 'warning'}>
                      {!member.is_active ? 'Cuenta desactivada' : member.membership_status === 'active' ? 'Acceso activo' : 'Acceso revocado'}
                    </Badge>
                    {member.is_medical_professional && <Badge variant="neutral">Facultativo</Badge>}
                  </div>
                  <div className="flex flex-wrap gap-2 lg:justify-end">
                    <Button size="sm" variant="secondary" onClick={() => { setResetTarget(member); setTicketId('') }} disabled={!member.is_active || busyId === member.id}>
                      Restablecer contraseña
                    </Button>
                    {!isOwner && <Button size="sm" variant={member.membership_status === 'active' ? 'danger' : 'success'} onClick={() => void toggleMembership(member)} disabled={!member.is_active || busyId === member.membership_id}>
                      {member.membership_status === 'active' ? 'Revocar acceso' : 'Restaurar acceso'}
                    </Button>}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </Card>

      <Card padding={false}>
        <div className="border-b border-surface-200 px-6 py-4">
          <h2 className="font-semibold text-surface-900">Invitaciones</h2>
          <p className="mt-1 text-xs text-surface-500">Solo se muestran destinatario, rol y estado; los tokens de invitación nunca se exponen.</p>
        </div>
        {invitations.length === 0 ? <EmptyState title="Sin invitaciones" description="No hay invitaciones registradas para esta clínica." /> : (
          <div className="divide-y divide-surface-100">
            {invitations.map((invitation) => (
              <div key={invitation.id} className="flex flex-wrap items-center justify-between gap-3 px-6 py-3 text-sm">
                <div><span className="font-medium">{invitation.email}</span><span className="ml-2 text-surface-500">{roleLabels[invitation.role] || invitation.role}</span></div>
                <div className="flex items-center gap-3"><Badge variant={invitation.status === 'accepted' ? 'success' : invitation.status === 'pending' ? 'warning' : 'neutral'}>{invitation.status}</Badge><span className="text-xs text-surface-500">Caduca {fmtDateTime(invitation.expires_at)}</span></div>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={!!resetTarget} onClose={() => setResetTarget(null)} title="Solicitar restablecimiento de contraseña">
        {resetTarget && <div className="space-y-4">
          <p className="text-sm text-surface-600">Se enviará un enlace de un solo uso a <strong>{resetTarget.email}</strong>. Se cerrarán sus sesiones activas en todas las clínicas. No se mostrará ni cambiará la contraseña desde este panel.</p>
          <label className="block text-sm font-medium text-surface-700">ID del ticket de soporte
            <input type="number" min="1" required className="mt-1 w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" value={ticketId} onChange={(event) => setTicketId(event.target.value)} placeholder="Ej. 123" />
          </label>
          <p className="text-xs text-surface-500">Debe ser un ticket abierto vinculado a una clínica donde este usuario tenga membresía activa. <Link href="/superadmin/support" className="text-brand-700 hover:underline">Consultar tickets</Link>.</p>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setResetTarget(null)}>Cancelar</Button><Button onClick={() => void requestPasswordReset()} disabled={!Number(ticketId) || busyId === resetTarget.id}>{busyId === resetTarget.id ? 'Solicitando…' : 'Enviar enlace'}</Button></div>
        </div>}
      </Modal>
    </div>
  )
}