"use client"

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getToken } from '@/lib/api'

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
    email: string
    full_name: string | null
    role: string | null
    clinic_id: number | null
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
                } else if (role === 'it_admin') {
                    router.push('/it/medical-professionals')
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

    const handleImpersonateUser = async (userId: number) => {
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
                } else if (role === 'it_admin') {
                    router.push('/it/medical-professionals')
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
            case 'active': return 'bg-green-100 text-green-800'
            case 'suspended': return 'bg-red-100 text-red-800'
            case 'trial': return 'bg-yellow-100 text-yellow-800'
            default: return 'bg-gray-100 text-gray-800'
        }
    }

    const getRoleBadge = (role: string | null) => {
        switch (role) {
            case 'it_admin': return 'bg-purple-100 text-purple-800'
            case 'medical_admin': return 'bg-blue-100 text-blue-800'
            case 'specialist': return 'bg-green-100 text-green-800'
            case 'administration': return 'bg-yellow-100 text-yellow-800'
            case 'reception': return 'bg-orange-100 text-orange-800'
            default: return 'bg-gray-100 text-gray-800'
        }
    }

    if (clinicsLoading && usersLoading) {
        return (
            <div className="min-h-screen bg-gray-50 flex items-center justify-center">
                <div className="text-gray-500">Cargando...</div>
            </div>
        )
    }

    return (
        <div className="min-h-screen bg-gray-50">
            {/* Header */}
            <header className="bg-white shadow">
                <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <button
                            onClick={() => router.push('/superadmin')}
                            className="text-sm text-gray-600 hover:text-gray-900"
                        >
                            ← Volver
                        </button>
                        <h1 className="text-2xl font-bold text-gray-900">Emular Usuario / Clínica</h1>
                    </div>
                    <button
                        onClick={() => router.push('/superadmin')}
                        className="text-sm text-gray-600 hover:text-gray-900"
                    >
                        Salir
                    </button>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-4 py-8">
                {/* Warning Banner */}
                <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 mb-6">
                    <div className="flex items-start gap-3">
                        <span className="text-amber-600 text-xl">⚠️</span>
                        <div>
                            <h3 className="font-semibold text-amber-800">Modo de emulación</h3>
                            <p className="text-sm text-amber-700 mt-1">
                                Al emular un usuario, actuarás con los permisos de ese usuario dentro de su clínica.
                                Todas las acciones se registran en el audit log con tu identidad como superadmin.
                            </p>
                        </div>
                    </div>
                </div>

                {/* Tabs */}
                <div className="flex gap-2 mb-6">
                    <button
                        onClick={() => setTab('clinics')}
                        className={`px-6 py-2 rounded-lg text-sm font-medium ${
                            tab === 'clinics'
                                ? 'bg-blue-600 text-white'
                                : 'bg-white text-gray-700 hover:bg-gray-100'
                        }`}
                    >
                        🏥 Emular por Clínica
                    </button>
                    <button
                        onClick={() => setTab('users')}
                        className={`px-6 py-2 rounded-lg text-sm font-medium ${
                            tab === 'users'
                                ? 'bg-blue-600 text-white'
                                : 'bg-white text-gray-700 hover:bg-gray-100'
                        }`}
                    >
                        👤 Emular por Usuario
                    </button>
                </div>

                {/* Reason */}
                <div className="bg-white rounded-lg shadow p-4 mb-6">
                    <label className="block text-sm font-medium text-gray-700 mb-1">
                        Motivo de la emulación (opcional)
                    </label>
                    <input
                        type="text"
                        placeholder="Ej: Soporte ticket #1234 - Problema con consulta"
                        value={reason}
                        onChange={e => setReason(e.target.value)}
                        className="w-full px-4 py-2 border rounded-lg text-sm"
                    />
                </div>

                {/* Messages */}
                {error && (
                    <div className="bg-red-50 border border-red-200 text-red-600 px-4 py-3 rounded-lg text-sm mb-4">
                        {error}
                    </div>
                )}
                {success && (
                    <div className="bg-green-50 border border-green-200 text-green-600 px-4 py-3 rounded-lg text-sm mb-4">
                        {success}
                    </div>
                )}

                {/* ─── Clinics Tab ──────────────────────────────────────── */}
                {tab === 'clinics' && (
                    <>
                        {/* Search */}
                        <div className="bg-white rounded-lg shadow p-4 mb-6">
                            <div className="flex gap-4">
                                <input
                                    type="text"
                                    placeholder="Buscar clínica por nombre..."
                                    value={clinicSearch}
                                    onChange={e => setClinicSearch(e.target.value)}
                                    onKeyDown={e => e.key === 'Enter' && handleClinicSearch()}
                                    className="flex-1 px-4 py-2 border rounded-lg text-sm"
                                />
                                <button
                                    onClick={handleClinicSearch}
                                    className="px-6 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700"
                                >
                                    Buscar
                                </button>
                            </div>
                        </div>

                        {/* Clinics Grid */}
                        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                            {clinics.map(clinic => (
                                <div
                                    key={clinic.id}
                                    className="bg-white rounded-lg shadow p-6 border border-gray-200 hover:border-blue-300 transition"
                                >
                                    <div className="flex items-start justify-between mb-3">
                                        <h3 className="text-lg font-semibold text-gray-900">{clinic.name}</h3>
                                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusBadge(clinic.status)}`}>
                                            {clinic.status}
                                        </span>
                                    </div>

                                    <div className="text-sm text-gray-600 mb-2">
                                        Plan: <span className="font-medium">{clinic.plan_name || 'Sin plan'}</span>
                                    </div>
                                    <div className="text-sm text-gray-600 mb-4">
                                        Usuarios: {clinic.user_count}
                                    </div>

                                    {clinic.admin_user && (
                                        <div className="bg-gray-50 rounded p-3 mb-4">
                                            <div className="text-xs text-gray-500 mb-1">Admin de la clínica</div>
                                            <div className="text-sm font-medium text-gray-900">
                                                {clinic.admin_user.full_name || clinic.admin_user.email}
                                            </div>
                                            <div className="text-xs text-gray-600">{clinic.admin_user.email}</div>
                                            <span className={`inline-block mt-1 px-2 py-0.5 rounded-full text-xs font-medium ${getRoleBadge(clinic.admin_user.role)}`}>
                                                {clinic.admin_user.role}
                                            </span>
                                        </div>
                                    )}

                                    {!clinic.admin_user && (
                                        <div className="bg-red-50 text-red-600 text-xs rounded p-2 mb-4">
                                            Sin usuarios activos
                                        </div>
                                    )}

                                    <button
                                        onClick={() => clinic.admin_user && handleImpersonateClinic(clinic.id)}
                                        disabled={!clinic.admin_user || impersonating}
                                        className="w-full text-sm bg-amber-500 text-white px-4 py-2 rounded-lg hover:bg-amber-600 disabled:opacity-50 disabled:cursor-not-allowed"
                                    >
                                        {impersonating && impersonatingClinicId === clinic.id
                                            ? 'Emulando...'
                                            : '🎭 Emular como admin'
                                        }
                                    </button>
                                </div>
                            ))}
                        </div>

                        {clinics.length === 0 && !clinicsLoading && (
                            <div className="text-center py-8 text-gray-500">
                                No se encontraron clínicas
                            </div>
                        )}
                    </>
                )}

                {/* ─── Users Tab ──────────────────────────────────────── */}
                {tab === 'users' && (
                    <>
                        {/* Search */}
                        <div className="bg-white rounded-lg shadow p-4 mb-6">
                            <div className="flex gap-4">
                                <input
                                    type="text"
                                    placeholder="Buscar por nombre o email..."
                                    value={userSearch}
                                    onChange={e => setUserSearch(e.target.value)}
                                    onKeyDown={e => e.key === 'Enter' && handleUserSearch()}
                                    className="flex-1 px-4 py-2 border rounded-lg text-sm"
                                />
                                <button
                                    onClick={handleUserSearch}
                                    className="px-6 py-2 bg-blue-600 text-white rounded-lg text-sm hover:bg-blue-700"
                                >
                                    Buscar
                                </button>
                            </div>
                        </div>

                        {/* Users Table */}
                        <div className="bg-white rounded-lg shadow overflow-hidden">
                            <table className="min-w-full divide-y divide-gray-200">
                                <thead className="bg-gray-50">
                                    <tr>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Usuario</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Email</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Rol</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Clínica</th>
                                        <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Acción</th>
                                    </tr>
                                </thead>
                                <tbody className="bg-white divide-y divide-gray-200">
                                    {users.map(user => (
                                        <tr key={user.id} className="hover:bg-gray-50">
                                            <td className="px-6 py-4 text-sm font-medium text-gray-900">
                                                {user.full_name || '-'}
                                            </td>
                                            <td className="px-6 py-4 text-sm text-gray-600">
                                                {user.email}
                                            </td>
                                            <td className="px-6 py-4">
                                                <span className={`px-2 py-1 rounded-full text-xs font-medium ${getRoleBadge(user.role)}`}>
                                                    {user.role || 'N/A'}
                                                </span>
                                                {user.is_medical_professional && (
                                                    <span className="ml-1 px-2 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                                                        Profesional
                                                    </span>
                                                )}
                                            </td>
                                            <td className="px-6 py-4 text-sm text-gray-600">
                                                {user.clinic_id || 'Sin clínica'}
                                            </td>
                                            <td className="px-6 py-4">
                                                <button
                                                    onClick={() => handleImpersonateUser(user.id)}
                                                    disabled={impersonating}
                                                    className="text-sm bg-amber-500 text-white px-4 py-2 rounded-lg hover:bg-amber-600 disabled:opacity-50"
                                                >
                                                    {impersonating ? 'Emulando...' : 'Emular'}
                                                </button>
                                            </td>
                                        </tr>
                                    ))}
                                </tbody>
                            </table>
                            {users.length === 0 && !usersLoading && (
                                <div className="text-center py-8 text-gray-500">
                                    No se encontraron usuarios
                                </div>
                            )}
                        </div>
                    </>
                )}
            </main>
        </div>
    )
}
