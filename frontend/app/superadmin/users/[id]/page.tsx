'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { useParams } from 'next/navigation'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Spinner } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'

type Membership = {
  membership_id: number
  clinic_id: number
  clinic_name: string
  clinic_status: string
  role: string
  status: string
  is_medical_professional: boolean
}
type PlatformUser = {
  id: number
  email: string
  full_name: string | null
  is_active: boolean
  is_superuser: boolean
  is_first_login: boolean
  created_at: string
  last_login: string | null
  memberships: Membership[]
}

const roleLabels: Record<string, string> = {
  owner: 'Propietario', medical_admin: 'Administrador médico', administration: 'Administración',
  reception: 'Recepción', specialist: 'Médico / especialista',
}

export default function PlatformUserDetailPage() {
  const params = useParams()
  const userId = params.id as string
  const [user, setUser] = useState<PlatformUser | null>(null)
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [ticketId, setTicketId] = useState('')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')

  useEffect(() => {
    api<PlatformUser>(`/platform/users/${userId}`)
      .then(setUser)
      .catch((err) => setError(err instanceof Error ? err.message : 'No se pudo cargar el usuario.'))
      .finally(() => setLoading(false))
  }, [userId])

  const requestReset = async () => {
    if (!user || !Number(ticketId)) return
    setSending(true)
    setError('')
    setMessage('')
    try {
      await api(`/platform/users/${user.id}/password-reset`, { method: 'POST', json: { support_ticket_id: Number(ticketId) } })
      setMessage(`Se solicitó el envío de un enlace de restablecimiento a ${user.email}. Las sesiones activas se han cerrado.`)
      setTicketId('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo solicitar el restablecimiento.')
    } finally {
      setSending(false)
    }
  }

  if (loading) return <SidebarLayout title="Detalle de usuario"><Card><Spinner /></Card></SidebarLayout>

  return (
    <SidebarLayout
      title={user?.full_name || 'Detalle de usuario'}
      subtitle={user?.email || `Cuenta #${userId}`}
      rightActions={<Link href="/superadmin/users"><Button size="sm" variant="secondary">Volver al directorio</Button></Link>}
    >
      {error && <Alert variant="error" className="mb-4">{error}</Alert>}
      {message && <Alert variant="success" className="mb-4">{message}</Alert>}
      {!user ? <Card><p className="text-sm text-surface-500">No se encontró el usuario.</p></Card> : <div className="space-y-5">
        <Card>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-surface-900">Cuenta global</h2>
              <p className="mt-1 text-sm text-surface-600">{user.full_name || 'Nombre no indicado'} · {user.email}</p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Badge variant={user.is_superuser ? 'info' : user.is_active ? 'success' : 'warning'}>{user.is_superuser ? 'Superadmin' : user.is_active ? 'Activa' : 'Desactivada'}</Badge>
                {user.is_first_login && <Badge variant="warning">Debe cambiar contraseña</Badge>}
              </div>
            </div>
            <div className="grid gap-3 text-sm sm:grid-cols-2">
              <div><div className="text-xs text-surface-500">Creada</div><div>{fmtDateTime(user.created_at)}</div></div>
              <div><div className="text-xs text-surface-500">Último acceso</div><div>{user.last_login ? fmtDateTime(user.last_login) : 'Nunca'}</div></div>
            </div>
          </div>
        </Card>

        <Card padding={false}>
          <div className="border-b border-surface-200 px-6 py-4">
            <h2 className="font-semibold text-surface-900">Clínicas y permisos</h2>
            <p className="mt-1 text-xs text-surface-500">La identidad es única; los permisos se mantienen separados por membresía y clínica.</p>
          </div>
          {user.memberships.length === 0 ? <div className="p-6 text-sm text-surface-500">Esta cuenta no pertenece a ninguna clínica.</div> : (
            <div className="divide-y divide-surface-100">
              {user.memberships.map((membership) => (
                <div key={membership.membership_id} className="flex flex-wrap items-center justify-between gap-3 px-6 py-4">
                  <div>
                    <Link href={`/superadmin/clinics/${membership.clinic_id}`} className="font-medium text-brand-700 hover:underline">{membership.clinic_name}</Link>
                    <div className="mt-1 text-xs text-surface-500">Clínica #{membership.clinic_id} · estado {membership.clinic_status}</div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant="info">{roleLabels[membership.role] || membership.role}</Badge>
                    <Badge variant={membership.status === 'active' ? 'success' : 'warning'}>{membership.status === 'active' ? 'Acceso activo' : 'Acceso revocado'}</Badge>
                    {membership.is_medical_professional && <Badge variant="neutral">Facultativo</Badge>}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {!user.is_superuser && user.is_active && <Card>
          <h2 className="font-semibold text-surface-900">Ayuda de acceso</h2>
          <p className="mt-1 text-sm text-surface-600">Solicita el envío de un enlace de restablecimiento seguro. La contraseña actual nunca se muestra ni se establece desde el backoffice; se invalidarán sus sesiones activas en todas las clínicas.</p>
          <label className="mt-4 block text-sm font-medium text-surface-700">ID del ticket de soporte
            <input type="number" min="1" required className="mt-1 w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" value={ticketId} onChange={(event) => setTicketId(event.target.value)} placeholder="Ej. 123" />
          </label>
          <p className="mt-2 text-xs text-surface-500">Debe ser un ticket abierto vinculado a una clínica donde este usuario tenga membresía activa. <Link href="/superadmin/support" className="text-brand-700 hover:underline">Consultar tickets</Link>.</p>
          <div className="mt-3 flex justify-end"><Button onClick={() => void requestReset()} disabled={!Number(ticketId) || sending}>{sending ? 'Solicitando…' : 'Enviar enlace de restablecimiento'}</Button></div>
        </Card>}
      </div>}
    </SidebarLayout>
  )
}