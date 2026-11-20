"use client"

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import { getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Button, ProgressBar, EmptyState } from '@/components/ui/components'
import {
  IconBuilding,
  IconArrowLeft,
  IconUsers,
  IconCalendar,
  IconVideo,
  IconDollarSign,
  IconShield,
  IconActivity,
  IconClipboard,
  IconMask,
} from '@/components/ui/icons'

interface ClinicDetail {
    clinic_id: number
    name: string
    domain: string | null
    status: string
    plan_name: string | null
    plan_id: number | null
    trial_ends_at: string | null
    suspended_at: string | null
    suspension_reason: string | null
    payment_failures: number
    consultations_used: number
    consultations_limit: number
    doctors_used: number
    doctors_limit: number
    rooms_used: number
    rooms_limit: number
    video_minutes: number
    storage_mb: number
    warning_level: string
    monthly_revenue: number
    invoices: Array<{
        id: number
        month: string
        total_amount: number
        status: string
        due_date: string
        paid_at: string | null
    }>
    overrides: Array<{
        id: number
        override_type: string
        extra_limit: number
        expires_at: string
        reason: string | null
    }>
}

export default function ClinicDetailPage() {
    const params = useParams()
    const router = useRouter()
    const clinicId = params.id as string
    const [clinic, setClinic] = useState<ClinicDetail | null>(null)
    const [loading, setLoading] = useState(true)
    const [impersonating, setImpersonating] = useState(false)
    const [impersonateError, setImpersonateError] = useState('')
    const [impersonateSuccess, setImpersonateSuccess] = useState('')

    useEffect(() => {
        loadClinic()
    }, [clinicId])

    const handleImpersonateClinic = async () => {
        if (!clinic) return
        setImpersonateError('')
        setImpersonateSuccess('')
        setImpersonating(true)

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
                    clinic_id: clinic.clinic_id,
                    reason: `Soporte desde detalle de clínica ${clinic.name}`,
                }),
            })

            const data = await res.json()

            if (!res.ok) {
                setImpersonateError(data.detail || 'Error al emular clínica')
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

            setImpersonateSuccess(`Ahora emulas a ${data.target_user_email}. Redirigiendo...`)
            setTimeout(() => {
                const role = data.target_user_role
                if (role === 'specialist' || role === 'doctor') {
                    router.push('/doctor')
                } else if (role === 'it_admin') {
                    router.push('/it/medical-professionals')
                } else {
                    router.push('/admin')
                }
            }, 1500)

        } catch (err) {
            console.error('Error impersonating clinic:', err)
            setImpersonateError('Error de conexión')
        } finally {
            setImpersonating(false)
        }
    }

    const loadClinic = async () => {
        try {
            const token = getToken()
            if (!token) {
                router.push('/login')
                return
            }

            const res = await fetch(`/api/v1/billing/clinics/${clinicId}`, {
                headers: {
                    'Authorization': `Bearer ${token}`,
                },
            })

            if (res.status === 401 || res.status === 403) {
                localStorage.removeItem('superadmin_token')
                router.push('/login')
                return
            }

            const data = await res.json()
            setClinic(data)
        } catch (error) {
            console.error('Error loading clinic:', error)
        } finally {
            setLoading(false)
        }
    }

    const logout = () => {
        localStorage.removeItem('superadmin_token')
        router.push('/login')
    }

    const getUsageColor = (used: number, limit: number) => {
        const pct = limit === 0 ? 0 : (used / limit) * 100
        if (pct >= 90) return 'danger'
        if (pct >= 70) return 'warning'
        return 'success'
    }

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'active': return <Badge variant="success">Activa</Badge>
            case 'suspended': return <Badge variant="danger">Suspendida</Badge>
            case 'trial': return <Badge variant="warning">Trial</Badge>
            default: return <Badge variant="neutral">{status}</Badge>
        }
    }

    const getWarningBadge = (level: string) => {
        switch (level) {
            case 'red': return <Badge variant="danger">Crítico</Badge>
            case 'yellow': return <Badge variant="warning">Advertencia</Badge>
            case 'green': return <Badge variant="success">Normal</Badge>
            default: return <Badge variant="neutral">{level}</Badge>
        }
    }

    if (loading) {
        return (
            <div className="min-h-screen bg-surface-50 flex items-center justify-center">
                <div className="inline-flex items-center gap-3">
                    <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
                    <span className="text-sm text-surface-500">Cargando...</span>
                </div>
            </div>
        )
    }

    if (!clinic) {
        return (
            <div className="min-h-screen bg-surface-50 flex items-center justify-center">
                <EmptyState title="Clínica no encontrada" description="La clínica que buscas no existe o ha sido eliminada." />
            </div>
        )
    }

    const navItems = [
        { label: 'Dashboard', href: '/superadmin', icon: <IconActivity className="w-4 h-4" /> },
        { label: 'Clínicas', href: '/superadmin', icon: <IconBuilding className="w-4 h-4" />, active: true },
    ]

    return (
        <SidebarLayout
            brand="Telemed"
            title={clinic.name}
            subtitle={`Clínica · ${clinic.clinic_id}`}
            navItems={navItems}
            onLogout={logout}
            rightActions={
                <div className="flex items-center gap-3">
                    {getStatusBadge(clinic.status)}
                    <Button
                        size="sm"
                        variant="primary"
                        onClick={handleImpersonateClinic}
                        disabled={impersonating || clinic.status === 'suspended'}
                    >
                        <IconMask className="w-4 h-4" />
                        {impersonating ? 'Emulando...' : 'Emular como admin'}
                    </Button>
                </div>
            }
        >
            {impersonateError && (
                <Alert variant="error" className="mb-6">{impersonateError}</Alert>
            )}
            {impersonateSuccess && (
                <Alert variant="success" className="mb-6">{impersonateSuccess}</Alert>
            )}

            {/* Info General */}
            <Card className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                    <IconBuilding className="w-5 h-5 text-surface-400" />
                    <h2 className="text-base font-semibold text-surface-900">Información General</h2>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-6">
                    <div>
                        <div className="flex items-center gap-1.5 text-xs text-surface-500 mb-1">
                            <IconClipboard className="w-3.5 h-3.5" />
                            Plan
                        </div>
                        <div className="text-sm font-medium text-surface-900">{clinic.plan_name || 'Sin plan'}</div>
                    </div>
                    <div>
                        <div className="flex items-center gap-1.5 text-xs text-surface-500 mb-1">
                            <IconShield className="w-3.5 h-3.5" />
                            Nivel
                        </div>
                        <div>{getWarningBadge(clinic.warning_level)}</div>
                    </div>
                    <div>
                        <div className="flex items-center gap-1.5 text-xs text-surface-500 mb-1">
                            <IconDollarSign className="w-3.5 h-3.5" />
                            Ingresos del mes
                        </div>
                        <div className="text-sm font-medium text-surface-900">{clinic.monthly_revenue.toFixed(2)}€</div>
                    </div>
                    <div>
                        <div className="flex items-center gap-1.5 text-xs text-surface-500 mb-1">
                            Fallos de pago
                        </div>
                        <div className="text-sm font-medium text-surface-900">{clinic.payment_failures}</div>
                    </div>
                </div>
                {clinic.suspension_reason && (
                    <Alert variant="error" className="mt-4">
                        <strong>Motivo de suspensión:</strong> {clinic.suspension_reason}
                    </Alert>
                )}
            </Card>

            {/* Límites y Uso */}
            <Card className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                    <IconActivity className="w-5 h-5 text-surface-400" />
                    <h2 className="text-base font-semibold text-surface-900">Límites y Uso</h2>
                </div>
                <div className="space-y-5">
                    <ProgressBar
                        value={clinic.consultations_used}
                        max={clinic.consultations_limit}
                        color={getUsageColor(clinic.consultations_used, clinic.consultations_limit)}
                        showLabel={true}
                    />
                    <ProgressBar
                        value={clinic.doctors_used}
                        max={clinic.doctors_limit}
                        color={getUsageColor(clinic.doctors_used, clinic.doctors_limit)}
                        showLabel={true}
                    />
                    <ProgressBar
                        value={clinic.rooms_used}
                        max={clinic.rooms_limit}
                        color={getUsageColor(clinic.rooms_used, clinic.rooms_limit)}
                        showLabel={true}
                    />
                </div>
                <div className="mt-5 flex items-center gap-4 text-xs text-surface-500">
                    <span className="flex items-center gap-1.5">
                        <IconVideo className="w-3.5 h-3.5" />
                        {clinic.video_minutes} min video
                    </span>
                    <span>Almacenamiento: {clinic.storage_mb}MB</span>
                </div>
            </Card>

            {/* Overrides */}
            {clinic.overrides.length > 0 && (
                <Card className="mb-6" padding={false}>
                    <div className="px-6 py-4 border-b border-surface-200">
                        <h2 className="text-base font-semibold text-surface-900">Overrides Activos</h2>
                    </div>
                    <div className="overflow-x-auto">
                        <table className="min-w-full">
                            <thead>
                                <tr className="bg-surface-50">
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Tipo</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Extra</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Expira</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Motivo</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-surface-100">
                                {clinic.overrides.map(o => (
                                    <tr key={o.id} className="hover:bg-surface-50 transition-colors">
                                        <td className="px-6 py-3 text-sm">{o.override_type}</td>
                                        <td className="px-6 py-3 text-sm">+{o.extra_limit}</td>
                                        <td className="px-6 py-3 text-sm">{new Date(o.expires_at).toLocaleDateString('es-ES')}</td>
                                        <td className="px-6 py-3 text-sm text-surface-500">{o.reason || '—'}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </Card>
            )}

            {/* Facturas */}
            {clinic.invoices.length > 0 && (
                <Card padding={false}>
                    <div className="px-6 py-4 border-b border-surface-200">
                        <h2 className="text-base font-semibold text-surface-900">Historial de Facturas</h2>
                    </div>
                    <div className="overflow-x-auto">
                        <table className="min-w-full">
                            <thead>
                                <tr className="bg-surface-50">
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Mes</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Monto</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Estado</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Vence</th>
                                    <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Pagada</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-surface-100">
                                {clinic.invoices.map(inv => (
                                    <tr key={inv.id} className="hover:bg-surface-50 transition-colors">
                                        <td className="px-6 py-3 text-sm">{inv.month}</td>
                                        <td className="px-6 py-3 text-sm font-medium text-surface-900">{inv.total_amount.toFixed(2)}€</td>
                                        <td className="px-6 py-3">
                                            {inv.status === 'paid' ? <Badge variant="success">Pagada</Badge> :
                                             inv.status === 'pending' ? <Badge variant="warning">Pendiente</Badge> :
                                             inv.status === 'overdue' ? <Badge variant="danger">Vencida</Badge> :
                                             <Badge variant="neutral">{inv.status}</Badge>}
                                        </td>
                                        <td className="px-6 py-3 text-sm text-surface-500">{new Date(inv.due_date).toLocaleDateString('es-ES')}</td>
                                        <td className="px-6 py-3 text-sm text-surface-500">{inv.paid_at ? new Date(inv.paid_at).toLocaleDateString('es-ES') : '—'}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                </Card>
            )}
        </SidebarLayout>
    )
}
