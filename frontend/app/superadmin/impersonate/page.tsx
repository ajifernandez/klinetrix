"use client"

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Input, Button, EmptyState } from '@/components/ui/components'
import {
  IconBuilding,
  IconUsers,
  IconSearch,
  IconShield,
  IconActivity,
  IconMask,
} from '@/components/ui/icons'

interface ClinicAdmin {
    id: number
    email: string
    full_name: string | null
    role: string | null
}

interface ClinicForImpersonation {
    id: number
    name: string
    status: string
    plan_name: string | null
    admin_user: ClinicAdmin | null
    user_count: number
}

interface UserForImpersonation {
    id: number
    membership_id: number | null
    email: string
    full_name: string | null
    role: string | null
    clinic_id: number | null
    clinic_name: string | null
    is_active: boolean
    is_medical_professional: boolean
}

export default function ImpersonatePage() {
    const router = useRouter()
    const [tab, setTab] = useState<'clinics' | 'users'>('clinics')

    // Clinics state
    const [clinics, setClinics] = useState<ClinicForImpersonation[]>([])
    const [clinicSearch, setClinicSearch] = useState('')
    const [clinicsLoading, setClinicsLoading] = useState(true)

    // Users state
    const [users, setUsers] = useState<UserForImpersonation[]>([])
    const [userSearch, setUserSearch] = useState('')
    const [usersLoading, setUsersLoading] = useState(true)

    // Common state
    const [reason, setReason] = useState('')
    const [impersonating, setImpersonating] = useState(false)
    const [impersonatingClinicId, setImpersonatingClinicId] = useState<number | null>(null)
    const [error, setError] = useState('')
    const [success, setSuccess] = useState('')

    useEffect(() => {
        if (tab === 'clinics') {
            loadClinics()
        } else {
            loadUsers()
        }
    }, [tab])

    // ─── Clinics ───────────────────────────────────────────────────────

    const loadClinics = async (q?: string) => {
        try {
            const token = getToken()
            if (!token) {
                router.push('/login')
                return
            }

            const params = new URLSearchParams()
            if (q) params.set('q', q)

            const res = await fetch(`/api/v1/impersonation/clinics?${params}`, {
                headers: { 'Authorization': `Bearer ${token}` },
            })

            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('superadmin_token')
                router.push('/login')
                return
            }

            const data = await res.json()
            setClinics(data)
        } catch (err) {
            console.error('Error loading clinics:', err)
        } finally {
            setClinicsLoading(false)
        }
    }

    const handleClinicSearch = () => {
        loadClinics(clinicSearch || undefined)
    }

    const handleImpersonateClinic = async (clinicId: number) => {
        setError('')
        setSuccess('')
        setImpersonating(true)
        setImpersonatingClinicId(clinicId)

        try {
            const token = getToken()
            if (!token) return

            const res = await fetch('/api/v1/impersonation/impersonate-clinic', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    clinic_id: clinicId,
                    reason: reason || undefined,
                }),
            })

            const data = await res.json()

            if (!res.ok) {
                setError(data.detail || 'Error al emular clínica')
                return
            }

            localStorage.setItem('impersonation_token', data.access_token)
            localStorage.setItem('impersonation_info', JSON.stringify({
                impersonator_email: data.impersonator_email,
                target_user_id: data.target_user_id,
                target_user_email: data.target_user_email,
                target_user_role: data.target_user_role,
                target_clinic_id: data.target_clinic_id,
                started_at: data.started_at,
            }))

            setSuccess(`Ahora emulas a ${data.target_user_email}. Redirigiendo...`)

            setTimeout(() => {
                // Redirect to the appropriate dashboard based on the impersonated user's role
                const role = data.target_user_role
                if (role === 'specialist' || role === 'doctor') {
                    router.push('/doctor')
                } else {
                    // owner, medical_admin, reception, administration
                    router.push('/admin')
                }
            }, 1500)

        } catch (err) {
            console.error('Error impersonating clinic:', err)
            setError('Error de conexión')
        } finally {
            setImpersonating(false)
            setImpersonatingClinicId(null)
        }
    }

    // ─── Users ─────────────────────────────────────────────────────────

    const loadUsers = async (q?: string, clinicId?: string) => {
        try {
            const token = getToken()
            if (!token) {
                router.push('/login')
                return
            }

            const params = new URLSearchParams()
            if (q) params.set('q', q)
            if (clinicId) params.set('clinic_id', clinicId)

            const res = await fetch(`/api/v1/impersonation/users?${params}`, {
                headers: { 'Authorization': `Bearer ${token}` },
            })

            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('superadmin_token')
                router.push('/login')
                return
            }

            const data = await res.json()
            setUsers(data)
        } catch (err) {
            console.error('Error loading users:', err)
        } finally {
            setUsersLoading(false)
        }
    }

    const handleUserSearch = () => {
        loadUsers(userSearch || undefined)
    }

    const handleImpersonateUser = async (userId: number, membershipId: number | null) => {
        setError('')
        setSuccess('')
        setImpersonating(true)

        try {
            const token = getToken()
            if (!token) return

            const res = await fetch('/api/v1/impersonation/impersonate', {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    target_user_id: userId,
                    membership_id: membershipId || undefined,
                    reason: reason || undefined,
                }),
            })

            const data = await res.json()

            if (!res.ok) {
                setError(data.detail || 'Error al emular usuario')
                return
            }

            localStorage.setItem('impersonation_token', data.access_token)
            localStorage.setItem('impersonation_info', JSON.stringify({
                impersonator_email: data.impersonator_email,
                target_user_id: data.target_user_id,
                target_user_email: data.target_user_email,
                target_user_role: data.target_user_role,
                started_at: data.started_at,
            }))

            setSuccess(`Ahora emulas a ${data.target_user_email}. Redirigiendo...`)

            setTimeout(() => {
                // Redirect to the appropriate dashboard based on the impersonated user's role
                const role = data.target_user_role
                if (role === 'specialist' || role === 'doctor') {
                    router.push('/doctor')
                } else {
                    // owner, medical_admin, reception, administration
                    router.push('/admin')
                }
            }, 1500)

        } catch (err) {
            console.error('Error impersonating:', err)
            setError('Error de conexión')
        } finally {
            setImpersonating(false)
        }
    }

    // ─── Helpers ───────────────────────────────────────────────────────

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'active': return <Badge variant="success">Activa</Badge>
            case 'suspended': return <Badge variant="danger">Suspendida</Badge>
            case 'trial': return <Badge variant="warning">Trial</Badge>
            default: return <Badge variant="neutral">{status}</Badge>
        }
    }

    const getRoleBadge = (role: string | null) => {
        switch (role) {
            case 'superadmin': return <Badge variant="danger">Superadmin</Badge>
            case 'owner': return <Badge variant="info">Owner</Badge>
            case 'it_admin': return <Badge variant="neutral">IT Admin</Badge>
            case 'medical_admin': return <Badge variant="info">Admin Médico</Badge>
            case 'specialist': return <Badge variant="success">Especialista</Badge>
            case 'administration': return <Badge variant="warning">Administración</Badge>
            case 'reception': return <Badge variant="neutral">Recepción</Badge>
            default: return <Badge variant="neutral">{role || 'N/A'}</Badge>
        }
    }

    const logout = () => {
        localStorage.removeItem('superadmin_token')
        router.push('/login')
    }

    if (clinicsLoading && usersLoading) {
        return (
            <div className="min-h-screen bg-surface-50 flex items-center justify-center">
                <div className="inline-flex items-center gap-3">
                    <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
                    <span className="text-sm text-surface-500">Cargando...</span>
                </div>
            </div>
        )
    }

    const navItems = [
        { label: 'Dashboard', href: '/superadmin', icon: IconActivity },
        { label: 'Emulación', href: '/superadmin/impersonate', icon: IconMask, active: true },
    ]

    return (
        <SidebarLayout
            title="Emulación"
            subtitle="Customer success — emular usuario o clínica"
            navItems={navItems}
            onLogout={logout}
        >
            {/* Warning Banner */}
            <Alert variant="warning" className="mb-6">
                <div className="flex items-start gap-3">
                    <IconShield className="w-5 h-5 mt-0.5 flex-shrink-0" />
                    <div>
                        <h3 className="font-semibold">Modo de emulación</h3>
                        <p className="text-sm mt-1 opacity-90">
                            Al emular un usuario, actuarás con los permisos de ese usuario dentro de su clínica.
                            Todas las acciones se registran en el audit log con tu identidad como superadmin.
                        </p>
                    </div>
                </div>
            </Alert>

            {/* Tabs */}
            <div className="flex gap-2 mb-6">
                <Button
                    variant={tab === 'clinics' ? 'primary' : 'secondary'}
                    onClick={() => setTab('clinics')}
                >
                    <IconBuilding className="w-4 h-4" />
                    Emular por Clínica
                </Button>
                <Button
                    variant={tab === 'users' ? 'primary' : 'secondary'}
                    onClick={() => setTab('users')}
                >
                    <IconUsers className="w-4 h-4" />
                    Emular por Usuario
                </Button>
            </div>

            {/* Reason */}
            <Card className="mb-6">
                <Input
                    label="Motivo de la emulación (opcional)"
                    placeholder="Ej: Soporte ticket #1234 — Problema con consulta"
                    value={reason}
                    onChange={e => setReason(e.target.value)}
                />
            </Card>

            {/* Messages */}
            {error && <Alert variant="error" className="mb-4">{error}</Alert>}
            {success && <Alert variant="success" className="mb-4">{success}</Alert>}

            {/* ─── Clinics Tab ──────────────────────────────────────── */}
            {tab === 'clinics' && (
                <>
                    <Card className="mb-6">
                        <div className="flex gap-3">
                            <div className="flex-1">
                                <Input
                                    placeholder="Buscar clínica por nombre..."
                                    value={clinicSearch}
                                    onChange={e => setClinicSearch(e.target.value)}
                                    onKeyDown={e => e.key === 'Enter' && handleClinicSearch()}
                                />
                            </div>
                            <Button onClick={handleClinicSearch}>
                                <IconSearch className="w-4 h-4" />
                                Buscar
                            </Button>
                        </div>
                    </Card>

                    <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                        {clinics.map(clinic => (
                            <Card key={clinic.id} className="border-surface-200 hover:border-brand-300 transition-colors">
                                <div className="flex items-start justify-between mb-3">
                                    <h3 className="text-base font-semibold text-surface-900">{clinic.name}</h3>
                                    {getStatusBadge(clinic.status)}
                                </div>

                                <div className="text-sm text-surface-500 mb-1">
                                    Plan: <span className="font-medium text-surface-700">{clinic.plan_name || 'Sin plan'}</span>
                                </div>
                                <div className="text-sm text-surface-500 mb-4">
                                    Usuarios: {clinic.user_count}
                                </div>

                                {clinic.admin_user && (
                                    <div className="bg-surface-50 rounded-lg p-3 mb-4">
                                        <div className="text-xs text-surface-500 dark:text-surface-400 mb-1">Admin de la clínica</div>
                                        <div className="text-sm font-medium text-surface-900">
                                            {clinic.admin_user.full_name || clinic.admin_user.email}
                                        </div>
                                        <div className="text-xs text-surface-500">{clinic.admin_user.email}</div>
                                        <div className="mt-1.5">{getRoleBadge(clinic.admin_user.role)}</div>
                                    </div>
                                )}

                                {!clinic.admin_user && (
                                    <Alert variant="error" className="mb-4">
                                        Sin usuarios activos
                                    </Alert>
                                )}

                                <Button
                                    variant="primary"
                                    className="w-full"
                                    size="sm"
                                    onClick={() => clinic.admin_user && handleImpersonateClinic(clinic.id)}
                                    disabled={!clinic.admin_user || impersonating}
                                >
                                    <IconMask className="w-4 h-4" />
                                    {impersonating && impersonatingClinicId === clinic.id
                                        ? 'Emulando...'
                                        : 'Emular como admin'
                                    }
                                </Button>
                            </Card>
                        ))}
                    </div>

                    {clinics.length === 0 && !clinicsLoading && (
                        <EmptyState title="Sin clínicas" description="No se encontraron clínicas con los criterios de búsqueda." />
                    )}
                </>
            )}

            {/* ─── Users Tab ──────────────────────────────────────── */}
            {tab === 'users' && (
                <>
                    <Card className="mb-6">
                        <div className="flex gap-3">
                            <div className="flex-1">
                                <Input
                                    placeholder="Buscar por nombre o email..."
                                    value={userSearch}
                                    onChange={e => setUserSearch(e.target.value)}
                                    onKeyDown={e => e.key === 'Enter' && handleUserSearch()}
                                />
                            </div>
                            <Button onClick={handleUserSearch}>
                                <IconSearch className="w-4 h-4" />
                                Buscar
                            </Button>
                        </div>
                    </Card>

                    <Card padding={false}>
                        <div className="overflow-x-auto">
                            <table className="min-w-full">
                                <thead>
                                    <tr className="border-b border-surface-200 bg-surface-50">
                                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Usuario</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Email</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Rol</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Clínica</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Acción</th>
                                    </tr>
                                </thead>
                                <tbody className="divide-y divide-surface-100">
                                    {users.map((user, index) => (
                                        <tr key={`${user.id}-${user.membership_id || 'platform'}-${index}`} className="hover:bg-surface-50 transition-colors">
                                            <td className="px-6 py-4">
                                                <div className="flex items-center gap-3">
                                                    <div className="w-8 h-8 rounded-full bg-brand-50 flex items-center justify-center">
                                                        <IconUsers className="w-4 h-4 text-brand-600" />
                                                    </div>
                                                    <span className="text-sm font-medium text-surface-900">{user.full_name || '—'}</span>
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 text-sm text-surface-600">{user.email}</td>
                                            <td className="px-6 py-4">
                                                <div className="flex items-center gap-1.5 flex-wrap">
                                                    {getRoleBadge(user.role)}
                                                    {user.is_medical_professional && (
                                                        <Badge variant="success">Profesional</Badge>
                                                    )}
                                                </div>
                                            </td>
                                            <td className="px-6 py-4 text-sm text-surface-500">{user.clinic_name || (user.clinic_id ? `Clínica ${user.clinic_id}` : 'Sin clínica')}</td>
                                            <td className="px-6 py-4">
                                                <Button
                                                    size="sm"
                                                    variant="primary"
                                                    onClick={() => handleImpersonateUser(user.id, user.membership_id)}
                                                    disabled={impersonating || (!user.membership_id && !user.is_active)}
                                                >
                                                    <IconMask className="w-3.5 h-3.5" />
                                                    {impersonating ? 'Emulando...' : 'Emular'}
                                                </Button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                            {users.length === 0 && !usersLoading && (
                                <EmptyState title="Sin usuarios" description="No se encontraron usuarios con los criterios de búsqueda." />
                            )}
                        </div>
                    </Card>
                </>
            )}
        </SidebarLayout>
    )
}
