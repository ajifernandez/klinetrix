"use client"

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import { getToken } from '@/lib/api'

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
                // Redirect to the appropriate dashboard based on the impersonated user's role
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

    if (loading) {
        return (
            <div className="min-h-screen bg-gray-50 flex items-center justify-center">
                <div className="text-gray-500">Cargando...</div>
            </div>
        )
    }

    if (!clinic) {
        return (
            <div className="min-h-screen bg-gray-50 flex items-center justify-center">
                <div className="text-gray-500">Clínica no encontrada</div>
            </div>
        )
    }

    const getUsagePercentage = (used: number, limit: number) => {
        if (limit === 0) return 0
        return Math.min(100, (used / limit) * 100)
    }

    const getStatusBadge = (status: string) => {
        switch (status) {
            case 'active': return 'bg-green-100 text-green-800'
            case 'suspended': return 'bg-red-100 text-red-800'
            case 'trial': return 'bg-blue-100 text-blue-800'
            default: return 'bg-gray-100 text-gray-800'
        }
    }

    return (
        <div className="min-h-screen bg-gray-50">
            <header className="bg-white shadow">
                <div className="max-w-7xl mx-auto px-4 py-4 flex items-center justify-between">
                    <div className="flex items-center gap-4">
                        <Link
                            href="/superadmin"
                            className="text-sm text-gray-600 hover:text-gray-900"
                        >
                            ← Volver
                        </Link>
                        <h1 className="text-2xl font-bold text-gray-900">{clinic.name}</h1>
                        <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusBadge(clinic.status)}`}>
                            {clinic.status}
                        </span>
                    </div>
                    <div>
                        <button
                            onClick={handleImpersonateClinic}
                            disabled={impersonating || clinic.status === 'suspended'}
                            className="px-4 py-2 bg-purple-600 text-white rounded-lg text-sm hover:bg-purple-700 disabled:opacity-50 disabled:cursor-not-allowed"
                        >
                            {impersonating ? 'Emulando...' : '🎭 Emular como admin'}
                        </button>
                    </div>
                </div>
            </header>

            {impersonateError && (
                <div className="max-w-7xl mx-auto px-4 mt-4">
                    <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-600">
                        {impersonateError}
                    </div>
                </div>
            )}
            {impersonateSuccess && (
                <div className="max-w-7xl mx-auto px-4 mt-4">
                    <div className="p-3 bg-green-50 border border-green-200 rounded-lg text-sm text-green-600">
                        {impersonateSuccess}
                    </div>
                </div>
            )}

            <main className="max-w-7xl mx-auto px-4 py-8">
                {/* Info General */}
                <div className="bg-white rounded-lg shadow p-6 mb-6">
                    <h2 className="text-lg font-semibold mb-4">Información General</h2>
                    <div className="grid grid-cols-2 gap-4">
                        <div>
                            <div className="text-sm text-gray-500">Plan</div>
                            <div className="font-medium">{clinic.plan_name || 'Sin plan'}</div>
                        </div>
                        <div>
                            <div className="text-sm text-gray-500">Dominio</div>
                            <div className="font-medium">{clinic.domain || '-'}</div>
                        </div>
                        <div>
                            <div className="text-sm text-gray-500">Fallos de pago</div>
                            <div className="font-medium">{clinic.payment_failures}</div>
                        </div>
                        <div>
                            <div className="text-sm text-gray-500">Ingresos del mes</div>
                            <div className="font-medium">{clinic.monthly_revenue.toFixed(2)}€</div>
                        </div>
                    </div>
                    {clinic.suspension_reason && (
                        <div className="mt-4 p-3 bg-red-50 border border-red-200 rounded-lg text-sm text-red-600">
                            <strong>Motivo de suspensión:</strong> {clinic.suspension_reason}
                        </div>
                    )}
                </div>

                {/* Límites y Uso */}
                <div className="bg-white rounded-lg shadow p-6 mb-6">
                    <h2 className="text-lg font-semibold mb-4">Límites y Uso</h2>
                    <div className="space-y-4">
                        <div>
                            <div className="flex justify-between text-sm mb-1">
                                <span>Consultas</span>
                                <span>{clinic.consultations_used}/{clinic.consultations_limit}</span>
                            </div>
                            <div className="w-full bg-gray-200 rounded-full h-2">
                                <div
                                    className="h-2 rounded-full bg-blue-500"
                                    style={{ width: `${getUsagePercentage(clinic.consultations_used, clinic.consultations_limit)}%` }}
                                />
                            </div>
                        </div>
                        <div>
                            <div className="flex justify-between text-sm mb-1">
                                <span>Doctores</span>
                                <span>{clinic.doctors_used}/{clinic.doctors_limit}</span>
                            </div>
                            <div className="w-full bg-gray-200 rounded-full h-2">
                                <div
                                    className="h-2 rounded-full bg-blue-500"
                                    style={{ width: `${getUsagePercentage(clinic.doctors_used, clinic.doctors_limit)}%` }}
                                />
                            </div>
                        </div>
                        <div>
                            <div className="flex justify-between text-sm mb-1">
                                <span>Gabinetes</span>
                                <span>{clinic.rooms_used}/{clinic.rooms_limit}</span>
                            </div>
                            <div className="w-full bg-gray-200 rounded-full h-2">
                                <div
                                    className="h-2 rounded-full bg-blue-500"
                                    style={{ width: `${getUsagePercentage(clinic.rooms_used, clinic.rooms_limit)}%` }}
                                />
                            </div>
                        </div>
                    </div>
                    <div className="mt-4 text-sm text-gray-500">
                        Minutos de video: {clinic.video_minutes} | Almacenamiento: {clinic.storage_mb}MB
                    </div>
                </div>

                {/* Overrides */}
                {clinic.overrides.length > 0 && (
                    <div className="bg-white rounded-lg shadow p-6 mb-6">
                        <h2 className="text-lg font-semibold mb-4">Overrides Activos</h2>
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead>
                                <tr>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Tipo</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Extra</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Expira</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Motivo</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-200">
                                {clinic.overrides.map(o => (
                                    <tr key={o.id}>
                                        <td className="py-2 text-sm">{o.override_type}</td>
                                        <td className="py-2 text-sm">+{o.extra_limit}</td>
                                        <td className="py-2 text-sm">{new Date(o.expires_at).toLocaleDateString()}</td>
                                        <td className="py-2 text-sm">{o.reason || '-'}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}

                {/* Facturas */}
                {clinic.invoices.length > 0 && (
                    <div className="bg-white rounded-lg shadow p-6 mb-6">
                        <h2 className="text-lg font-semibold mb-4">Historial de Facturas</h2>
                        <table className="min-w-full divide-y divide-gray-200">
                            <thead>
                                <tr>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Mes</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Monto</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Estado</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Vence</th>
                                    <th className="text-left text-xs font-medium text-gray-500 uppercase">Pagada</th>
                                </tr>
                            </thead>
                            <tbody className="divide-y divide-gray-200">
                                {clinic.invoices.map(inv => (
                                    <tr key={inv.id}>
                                        <td className="py-2 text-sm">{inv.month}</td>
                                        <td className="py-2 text-sm font-medium">{inv.total_amount.toFixed(2)}€</td>
                                        <td className="py-2 text-sm">{inv.status}</td>
                                        <td className="py-2 text-sm">{new Date(inv.due_date).toLocaleDateString()}</td>
                                        <td className="py-2 text-sm">{inv.paid_at ? new Date(inv.paid_at).toLocaleDateString() : '-'}</td>
                                    </tr>
                                ))}
                            </tbody>
                        </table>
                    </div>
                )}
            </main>
        </div>
    )
}
