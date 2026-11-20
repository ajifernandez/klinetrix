"use client"

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'

interface ClinicSummary {
    clinic_id: number
    name: string
    status: string
    plan_name: string | null
    consultations_used: number
    consultations_limit: number
    doctors_used: number
    doctors_limit: number
    rooms_used: number
    rooms_limit: number
    warning_level: string
    monthly_revenue: number
}

interface DashboardStats {
    total_clinics: number
    active_clinics: number
    suspended_clinics: number
    total_revenue: number
}

export default function SuperadminPage() {
    const router = useRouter()
    const [clinics, setClinics] = useState<ClinicSummary[]>([])
    const [stats, setStats] = useState<DashboardStats>({
        total_clinics: 0,
        active_clinics: 0,
        suspended_clinics: 0,
        total_revenue: 0,
    })
    const [loading, setLoading] = useState(true)
    const [filter, setFilter] = useState<'all' | 'active' | 'suspended'>('all')
    const [search, setSearch] = useState('')

    useEffect(() => {
        loadClinics()
    }, [])

    const loadClinics = async () => {
        try {
            const token = localStorage.getItem('access_token')
            if (!token) {
                router.push('/superadmin/login')
                return
            }

            const res = await fetch('/api/v1/billing/clinics', {
                headers: {
                    'Authorization': `Bearer ${token}`,
                },
            })

            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('access_token')
                router.push('/superadmin/login')
                return
            }

            const data: ClinicSummary[] = await res.json()
            setClinics(data)

            // Calculate stats
            const active = data.filter((c: ClinicSummary) => c.status === 'active').length
            const suspended = data.filter((c: ClinicSummary) => c.status === 'suspended').length
            const totalRevenue = data.reduce((sum, c: ClinicSummary) => sum + c.monthly_revenue, 0)

            setStats({
                total_clinics: data.length,
                active_clinics: active,
                suspended_clinics: suspended,
                total_revenue: totalRevenue,
            })
        } catch (error) {
            console.error('Error loading clinics:', error)
        } finally {
            setLoading(false)
        }
    }

    const handleSuspend = async (clinicId: number) => {
        if (!confirm('¿Estás seguro de suspender esta clínica?')) return

        const token = localStorage.getItem('access_token')
        try {
            await fetch(`/api/v1/billing/clinics/${clinicId}/suspend`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                },
            })
            loadClinics()
        } catch (error) {
            console.error('Error suspending clinic:', error)
        }
    }

    const handleReactivate = async (clinicId: number) => {
        const token = localStorage.getItem('access_token')
        try {
            await fetch(`/api/v1/billing/clinics/${clinicId}/reactivate`, {
                method: 'POST',
                headers: {
                    'Authorization': `Bearer ${token}`,
                },
            })
            loadClinics()
        } catch (error) {
            console.error('Error reactivating clinic:', error)
        }
    }

    const filteredClinics = clinics.filter(c => {
        if (filter === 'active' && c.status !== 'active') return false
        if (filter === 'suspended' && c.status !== 'suspended') return false
        if (search && !c.name.toLowerCase().includes(search.toLowerCase())) return false
        return true
    })

    const getWarningColor = (level: string) => {
        switch (level) {
            case 'yellow': return 'bg-yellow-100 text-yellow-800'
            case 'red': return 'bg-red-100 text-red-800'
            default: return 'bg-green-100 text-green-800'
        }
    }

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'active': return 'bg-green-100 text-green-800'
            case 'suspended': return 'bg-red-100 text-red-800'
            case 'trial': return 'bg-blue-100 text-blue-800'
            default: return 'bg-gray-100 text-gray-800'
        }
    }

    const getUsagePercentage = (used: number, limit: number) => {
        if (limit === 0) return 0
        return Math.min(100, (used / limit) * 100)
    }

    const getUsageBarColor = (level: string) => {
        switch (level) {
            case 'yellow': return 'bg-yellow-500'
            case 'red': return 'bg-red-500'
            default: return 'bg-green-500'
        }
    }

    if (loading) {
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
                    <h1 className="text-2xl font-bold text-gray-900">Panel de Superadmin</h1>
                    <div className="flex items-center gap-4">
                        <Link
                            href="/superadmin/impersonate"
                            className="text-sm bg-amber-500 text-white px-4 py-2 rounded-lg hover:bg-amber-600"
                        >
                            🎭 Emular Usuario
                        </Link>
                        <Link
                            href="/superadmin/login"
                            className="text-sm text-gray-600 hover:text-gray-900"
                            onClick={() => localStorage.removeItem('access_token')}
                        >
                            Cerrar sesión
                        </Link>
                    </div>
                </div>
            </header>

            <main className="max-w-7xl mx-auto px-4 py-8">
                {/* Stats Cards */}
                <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="text-sm text-gray-500">Total Clínicas</div>
                        <div className="text-3xl font-bold text-gray-900">{stats.total_clinics}</div>
                    </div>
                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="text-sm text-gray-500">Activas</div>
                        <div className="text-3xl font-bold text-green-600">{stats.active_clinics}</div>
                    </div>
                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="text-sm text-gray-500">Suspendidas</div>
                        <div className="text-3xl font-bold text-red-600">{stats.suspended_clinics}</div>
                    </div>
                    <div className="bg-white rounded-lg shadow p-6">
                        <div className="text-sm text-gray-500">Ingresos del Mes</div>
                        <div className="text-3xl font-bold text-gray-900">
                            {stats.total_revenue.toFixed(2)}€
                        </div>
                    </div>
                </div>

                {/* Filters */}
                <div className="flex gap-4 mb-6">
                    <div className="flex gap-2">
                        {(['all', 'active', 'suspended'] as const).map(f => (
                            <button
                                key={f}
                                onClick={() => setFilter(f)}
                                className={`px-4 py-2 rounded-lg text-sm font-medium ${
                                    filter === f
                                        ? 'bg-blue-600 text-white'
                                        : 'bg-white text-gray-600 hover:bg-gray-100'
                                }`}
                            >
                                {f === 'all' ? 'Todas' : f === 'active' ? 'Activas' : 'Suspendidas'}
                            </button>
                        ))}
                    </div>
                    <input
                        type="text"
                        placeholder="Buscar clínica..."
                        value={search}
                        onChange={e => setSearch(e.target.value)}
                        className="px-4 py-2 border rounded-lg text-sm flex-1 max-w-xs"
                    />
                </div>

                {/* Clinics Table */}
                <div className="bg-white rounded-lg shadow overflow-hidden">
                    <table className="min-w-full divide-y divide-gray-200">
                        <thead className="bg-gray-50">
                            <tr>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Clínica</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Estado</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Plan</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Consultas</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Doctores</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Ingresos</th>
                                <th className="px-6 py-3 text-left text-xs font-medium text-gray-500 uppercase">Acciones</th>
                            </tr>
                        </thead>
                        <tbody className="bg-white divide-y divide-gray-200">
                            {filteredClinics.map(clinic => (
                                <tr key={clinic.clinic_id} className="hover:bg-gray-50">
                                    <td className="px-6 py-4">
                                        <Link
                                            href={`/superadmin/clinics/${clinic.clinic_id}`}
                                            className="text-blue-600 hover:text-blue-800 font-medium"
                                        >
                                            {clinic.name}
                                        </Link>
                                    </td>
                                    <td className="px-6 py-4">
                                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusBadge(clinic.status)}`}>
                                            {clinic.status}
                                        </span>
                                    </td>
                                    <td className="px-6 py-4 text-sm text-gray-600">
                                        {clinic.plan_name || '-'}
                                    </td>
                                    <td className="px-6 py-4">
                                        <div className="text-sm text-gray-600 mb-1">
                                            {clinic.consultations_used}/{clinic.consultations_limit}
                                        </div>
                                        <div className="w-full bg-gray-200 rounded-full h-2">
                                            <div
                                                className={`h-2 rounded-full ${getUsageBarColor(clinic.warning_level)}`}
                                                style={{ width: `${getUsagePercentage(clinic.consultations_used, clinic.consultations_limit)}%` }}
                                            />
                                        </div>
                                        <span className={`inline-block px-2 py-0.5 rounded text-xs mt-1 ${getWarningColor(clinic.warning_level)}`}>
                                            {clinic.warning_level}
                                        </span>
                                    </td>
                                    <td className="px-6 py-4 text-sm text-gray-600">
                                        {clinic.doctors_used}/{clinic.doctors_limit}
                                    </td>
                                    <td className="px-6 py-4 text-sm font-medium text-gray-900">
                                        {clinic.monthly_revenue.toFixed(2)}€
                                    </td>
                                    <td className="px-6 py-4">
                                        <div className="flex gap-2">
                                            {clinic.status === 'suspended' ? (
                                                <button
                                                    onClick={() => handleReactivate(clinic.clinic_id)}
                                                    className="text-sm text-green-600 hover:text-green-800"
                                                >
                                                    Reactivar
                                                </button>
                                            ) : (
                                                <button
                                                    onClick={() => handleSuspend(clinic.clinic_id)}
                                                    className="text-sm text-red-600 hover:text-red-800"
                                                >
                                                    Suspender
                                                </button>
                                            )}
                                        </div>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                    {filteredClinics.length === 0 && (
                        <div className="text-center py-8 text-gray-500">
                            No se encontraron clínicas
                        </div>
                    )}
                </div>
            </main>
        </div>
    )
}
