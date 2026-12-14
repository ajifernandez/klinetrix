'use client'

import { FormEvent, useEffect, useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Spinner, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'

type Membership = { clinic_id: number; clinic_name: string; clinic_status: string; role: string; status: string }
type PlatformUser = {
  id: number
  email: string
  full_name: string | null
  is_active: boolean
  is_superuser: boolean
  created_at: string
  last_login: string | null
  memberships: Membership[]
}
type ClinicOption = { clinic_id: number; name: string; is_active: boolean }

const roleLabels: Record<string, string> = {
  owner: 'Propietario', medical_admin: 'Administrador médico', administration: 'Administración',
  admin: 'Administrador médico (legado)', reception: 'Recepción', specialist: 'Médico / especialista',
}

export default function PlatformUsersPage() {
  const [users, setUsers] = useState<PlatformUser[]>([])
  const [clinics, setClinics] = useState<ClinicOption[]>([])
  const [queryInput, setQueryInput] = useState('')
  const [query, setQuery] = useState('')
  const [clinicId, setClinicId] = useState('')
  const [role, setRole] = useState('all')
  const [accountStatus, setAccountStatus] = useState('all')
  const [page, setPage] = useState(0)
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const pageSize = 50

  useEffect(() => {
    api<ClinicOption[]>('/billing/clinics').then((items) => setClinics(items.filter((clinic) => clinic.is_active))).catch(() => setClinics([]))
  }, [])

  useEffect(() => {
    const load = async () => {
      setLoading(true)
      setError('')
      const params = new URLSearchParams({ limit: String(pageSize), offset: String(page * pageSize), account_status: accountStatus })
      if (query) params.set('q', query)
      if (clinicId) params.set('clinic_id', clinicId)
      if (role !== 'all') params.set('role', role)
      try {
        const result = await api<{ items: PlatformUser[]; total: number }>(`/platform/users?${params}`)
        setUsers(result.items)
        setTotal(result.total)
      } catch (err) {
        setError(err instanceof Error ? err.message : 'No se pudo cargar el directorio de usuarios.')
      } finally {
        setLoading(false)
      }
    }
    void load()
  }, [query, clinicId, role, accountStatus, page])

  const search = (event: FormEvent) => {
    event.preventDefault()
    setPage(0)
    setQuery(queryInput.trim())
  }

  const resetFilters = () => {
    setQueryInput('')
    setQuery('')
    setClinicId('')
    setRole('all')
    setAccountStatus('all')
    setPage(0)
  }

  return (
    <SidebarLayout title="Usuarios de la plataforma" subtitle="Directorio global de cuentas y membresías por clínica">
      {error && <Alert variant="error" className="mb-4">{error}</Alert>}
      <Card className="mb-5">
        <form onSubmit={search} className="grid gap-3 md:grid-cols-5 md:items-end">
          <label className="text-sm font-medium text-surface-700 md:col-span-2">Buscar persona, email o clínica
            <input value={queryInput} onChange={(event) => setQueryInput(event.target.value)} className="mt-1 w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" placeholder="Nombre, correo o nombre de clínica" />
          </label>
          <label className="text-sm font-medium text-surface-700">Clínica
            <select value={clinicId} onChange={(event) => { setClinicId(event.target.value); setPage(0) }} className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm">
              <option value="">Todas</option>{clinics.map((clinic) => <option key={clinic.clinic_id} value={clinic.clinic_id}>{clinic.name}</option>)}
            </select>
          </label>
          <label className="text-sm font-medium text-surface-700">Rol en clínica
            <select value={role} onChange={(event) => { setRole(event.target.value); setPage(0) }} className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm">
              <option value="all">Todos</option>{Object.entries(roleLabels).map(([key, label]) => <option key={key} value={key}>{label}</option>)}<option value="superuser">Superadmin</option>
            </select>
          </label>
          <div className="flex gap-2">
            <Button type="submit">Buscar</Button>
            <Button type="button" variant="secondary" onClick={resetFilters}>Limpiar</Button>
          </div>
          <label className="text-sm font-medium text-surface-700 md:col-start-4">Estado global
            <select value={accountStatus} onChange={(event) => { setAccountStatus(event.target.value); setPage(0) }} className="mt-1 w-full rounded-lg border border-surface-300 bg-white px-3 py-2 text-sm">
              <option value="all">Todas las cuentas</option><option value="active">Activas</option><option value="disabled">Desactivadas</option>
            </select>
          </label>
        </form>
      </Card>

      <Card padding={false}>
        <div className="flex items-center justify-between border-b border-surface-200 px-6 py-4">
          <div><h2 className="font-semibold text-surface-900">Cuentas</h2><p className="mt-1 text-xs text-surface-500">Una cuenta puede tener varias membresías, incluso en clínicas con propietarios distintos.</p></div>
          <Badge variant="info">{total} usuarios</Badge>
        </div>
        {loading ? <div className="p-8"><Spinner /></div> : (
          <Table head={['Usuario', 'Estado global', 'Clínicas y roles', 'Alta', 'Último acceso', '']} empty={<EmptyState title="No hay usuarios" description="Prueba a cambiar los filtros de búsqueda." />}>
            {users.map((user) => (
              <Tr key={user.id}>
                <Td><Link className="font-medium text-brand-700 hover:underline" href={`/superadmin/users/${user.id}`}>{user.full_name || 'Nombre no indicado'}</Link><div className="text-xs text-surface-500">{user.email}</div></Td>
                <Td>{user.is_superuser ? <Badge variant="info">Superadmin</Badge> : <Badge variant={user.is_active ? 'success' : 'warning'}>{user.is_active ? 'Activa' : 'Desactivada'}</Badge>}</Td>
                <Td><div className="space-y-1">{user.memberships.length ? user.memberships.map((membership) => <div key={membership.clinic_id}><Link href={`/superadmin/clinics/${membership.clinic_id}`} className="text-brand-700 hover:underline">{membership.clinic_name}</Link><span className="ml-2 text-xs text-surface-500">{roleLabels[membership.role] || membership.role} · {membership.status === 'active' ? 'activa' : 'revocada'}</span></div>) : <span className="text-xs text-surface-500">Sin clínicas</span>}</div></Td>
                <Td>{fmtDateTime(user.created_at)}</Td>
                <Td>{user.last_login ? fmtDateTime(user.last_login) : 'Nunca'}</Td>
                <Td><Link href={`/superadmin/users/${user.id}`} className="text-sm font-medium text-brand-700 hover:underline">Ver detalle</Link></Td>
              </Tr>
            ))}
          </Table>
        )}
        <div className="flex items-center justify-between border-t border-surface-200 px-6 py-3 text-sm">
          <span className="text-surface-500">{total ? `${page * pageSize + 1}–${Math.min((page + 1) * pageSize, total)} de ${total}` : '0 resultados'}</span>
          <div className="flex gap-2"><Button size="sm" variant="secondary" disabled={page === 0 || loading} onClick={() => setPage(page - 1)}>Anterior</Button><Button size="sm" variant="secondary" disabled={(page + 1) * pageSize >= total || loading} onClick={() => setPage(page + 1)}>Siguiente</Button></div>
        </div>
      </Card>
    </SidebarLayout>
  )
}