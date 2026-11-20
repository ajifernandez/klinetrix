"use client"

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, StatCard, Button, Input, Alert, EmptyState, ProgressBar } from '@/components/ui/components'
import { getToken } from '@/lib/api'
import {
  IconBuilding,
  IconUsers,
  IconDollarSign,
  IconActivity,
  IconSearch,
  IconMask,
  IconSettings,
  IconBarChart,
} from '@/components/ui/icons'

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

const navItems = [
  { label: 'Dashboard', href: '/superadmin', icon: IconBarChart },
  { label: 'Clínicas', href: '/superadmin', icon: IconBuilding },
  { label: 'Emular usuario', href: '/superadmin/impersonate', icon: IconMask },
  { label: 'Configuración', href: '/superadmin', icon: IconSettings },
]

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
            const token = getToken()
            if (!token) {
                router.push('/login')
                return
            }

            const res = await fetch('/api/v1/billing/clinics', {
                headers: {
                    'Authorization': `Bearer ${token}`,
                },
            })

            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('superadmin_token')
                localStorage.removeItem('impersonation_token')
                localStorage.removeItem('impersonation_info')
                router.push('/login')
                return
            }

            const data: ClinicSummary[] = await res.json()
            setClinics(data)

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
        const token = getToken()
        if (!token) return
        try {
            await fetch(`/api/v1/billing/clinics/${clinicId}/suspend`, {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` },
            })
            loadClinics()
        } catch (error) {
            console.error('Error suspending clinic:', error)
        }
    }

    const handleReactivate = async (clinicId: number) => {
        const token = getToken()
        if (!token) return
        try {
            await fetch(`/api/v1/billing/clinics/${clinicId}/reactivate`, {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` },
            })
            loadClinics()
        } catch (error) {
            console.error('Error reactivating clinic:', error)
        }
    }

    const handleLogout = () => {
        localStorage.removeItem('superadmin_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
    }

    const filteredClinics = clinics.filter(c => {
        if (filter === 'active' && c.status !== 'active') return false
        if (filter === 'suspended' && c.status !== 'suspended') return false
        if (search && !c.name.toLowerCase().includes(search.toLowerCase())) return false
        return true
    })

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'active': return 'success'
            case 'suspended': return 'danger'
            case 'trial': return 'info'
            default: return 'neutral'
        }
    }

    const getWarningColor = (level: string) => {
        switch (level) {
            case 'yellow': return 'warning'
            case 'red': return 'danger'
            default: return 'success'
        }
    }

    if (loading) {
        return (
            <div className="min-h-screen bg-surface-50 flex items-center justify-center">
                <div className="flex items-center gap-3 text-surface-500">
                    <div className="w-5 h-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
                    <span className="text-sm">Cargando...</span>
                </div>
            </div>
        )
    }

    return (
        <SidebarLayout
            title="Panel de Superadmin"
            subtitle="Gestión centralizada de clínicas"
            navItems={navItems}
            onLogout={handleLogout}
            rightActions={
                <Link
                    href="/superadmin/impersonate"
                    className="inline-flex items-center gap-2 px-3 py-2 bg-warning-600 text-white text-sm font-medium rounded-lg hover:bg-warning-700 transition-colors"
                >
                    <IconMask className="w-4 h-4" />
                    Emular usuario
                </Link>
            }
        >
            {/* Stats */}
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
                <StatCard
                    label="Total Clínicas"
                    value={stats.total_clinics}
                    icon={<IconBuilding className="w-5 h-5" />}
                    color="brand"
                />
                <StatCard
                    label="Activas"
                    value={stats.active_clinics}
                    icon={<IconActivity className="w-5 h-5" />}
                    color="success"
                />
                <StatCard
                    label="Suspendidas"
                    value={stats.suspended_clinics}
                    icon={<IconUsers className="w-5 h-5" />}
                    color="danger"
                />
                <StatCard
                    label="Ingresos del Mes"
                    value={`${stats.total_revenue.toFixed(2)}€`}
                    icon={<IconDollarSign className="w-5 h-5" />}
                    color="brand"
                />
            </div>

            {/* Filters */}
            <div className="flex flex-col sm:flex-row gap-4 mb-6">
                <div className="flex gap-2">
                    {([
                        { key: 'all' as const, label: 'Todas' },
                        { key: 'active' as const, label: 'Activas' },
                        { key: 'suspended' as const, label: 'Suspendidas' },
                    ]).map(f => (
                        <button
                            key={f.key}
                            onClick={() => setFilter(f.key)}
                            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${
                                filter === f.key
                                    ? 'bg-brand-600 text-white'
                                    : 'bg-white text-surface-600 border border-surface-200 hover:bg-surface-50'
                            }`}
                        >
                            {f.label}
                        </button>
                    ))}
                </div>
                <div className="relative flex-1 max-w-xs">
                    <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400" />
                    <input
                        type="text"
                        placeholder="Buscar clínica..."
                        value={search}
                        onChange={e => setSearch(e.target.value)}
                        className="w-full pl-10 pr-4 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                    />
                </div>
            </div>

            {/* Clinics Table */}
            <Card padding={false} className="overflow-hidden">
                <div className="overflow-x-auto">
                    <table className="w-full">
                        <thead>
                            <tr className="border-b border-surface-200 bg-surface-50">
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Clínica</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Estado</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Plan</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Consultas</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Doctores</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Ingresos</th>
                                <th className="px-6 py-3.5 text-left text-xs font-semibold text-surface-500 uppercase tracking-wider">Acciones</th>
                            </tr>
                        </thead>
                        <tbody className="divide-y divide-surface-100">
                            {filteredClinics.map(clinic => (
                                <tr key={clinic.clinic_id} className="hover:bg-surface-50 transition-colors">
                                    <td className="px-6 py-4">
                                        <Link
                                            href={`/superadmin/clinics/${clinic.clinic_id}`}
                                            className="text-sm font-medium text-brand-600 hover:text-brand-700 transition-colors"
                                        >
                                            {clinic.name}
                                        </Link>
                                    </td>
                                    <td className="px-6 py-4">
                                        <Badge variant={getStatusBadge(clinic.status)}>{clinic.status}</Badge>
                                    </td>
                                    <td className="px-6 py-4 text-sm text-surface-600">
                                        {clinic.plan_name || '—'}
                                    </td>
                                    <td className="px-6 py-4 min-w-[180px]">
                                        <ProgressBar
                                            value={clinic.consultations_used}
                                            max={clinic.consultations_limit}
                                            color={getWarningColor(clinic.warning_level)}
                                        />
                                        <Badge variant={getWarningColor(clinic.warning_level)} className="mt-1.5">
                                            {clinic.warning_level}
                                        </Badge>
                                    </td>
                                    <td className="px-6 py-4 text-sm text-surface-600">
                                        {clinic.doctors_used}/{clinic.doctors_limit}
                                    </td>
                                    <td className="px-6 py-4 text-sm font-medium text-surface-900">
                                        {clinic.monthly_revenue.toFixed(2)}€
                                    </td>
                                    <td className="px-6 py-4">
                                        {clinic.status === 'suspended' ? (
                                            <button
                                                onClick={() => handleReactivate(clinic.clinic_id)}
                                                className="text-sm font-medium text-success-600 hover:text-success-700 transition-colors"
                                            >
                                                Reactivar
                                            </button>
                                        ) : (
                                            <button
                                                onClick={() => handleSuspend(clinic.clinic_id)}
                                                className="text-sm font-medium text-danger-600 hover:text-danger-700 transition-colors"
                                            >
                                                Suspender
                                            </button>
                                        )}
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                </div>
                {filteredClinics.length === 0 && (
                    <EmptyState title="No se encontraron clínicas" description="Prueba a cambiar los filtros de búsqueda." />
                )}
            </Card>
        </SidebarLayout>
    )
}
