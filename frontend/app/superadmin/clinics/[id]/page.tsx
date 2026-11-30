"use client"

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import Link from 'next/link'
import { api, fmtDateTime, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import ClinicCommercial from '@/components/superadmin/ClinicCommercial'
import ClinicDeal from '@/components/superadmin/ClinicDeal'
import ClinicFiscal from '@/components/superadmin/ClinicFiscal'
import ClinicMembersPanel from '@/components/superadmin/ClinicMembersPanel'
import ClinicInvoicesPanel from '@/components/superadmin/ClinicInvoicesPanel'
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
  IconCheck,
  IconX,
  IconMail,
  IconCreditCard,
  IconSettings,
} from '@/components/ui/icons'

interface ClinicDetail {
    clinic_id: number
    name: string
    domain: string | null
    owner_name: string | null
    owner_email: string | null
    created_at: string | null
    updated_at: string | null
    status: string
    plan_name: string | null
    plan_id: number | null
    billable_workstations: number
    trial_ends_at: string | null
    suspended_at: string | null
    suspension_reason: string | null
    billing_access_mode: string
    read_only_until: string | null
    payment_failures: number
    // Fiscal data
    legal_name: string | null
    tax_id: string | null
    address: string | null
    phone: string | null
    email: string | null
    invoice_prefix: string | null
    // Configuration status
    has_card: boolean
    card_last4: string | null
    email_configured: boolean
    email_invoices_enabled: boolean
    active_addons: string[]
    // Usage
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
    const [activeTab, setActiveTab] = useState<'overview' | 'commercial' | 'fiscal' | 'team' | 'invoices'>('overview')

    useEffect(() => {
        loadClinic()
    }, [clinicId])

    const handleImpersonateClinic = async () => {
        if (!clinic) return
        setImpersonateError('')
        setImpersonateSuccess('')
        setImpersonating(true)

        try {
            const data = await api('/impersonation/impersonate-clinic', {
                method: 'POST',
                json: {
                    clinic_id: clinic.clinic_id,
                    reason: `Soporte desde detalle de clínica ${clinic.name}`,
                },
            })

            localStorage.setItem('impersonation_token', data.access_token)
            localStorage.setItem('impersonation_info', JSON.stringify({
                mode: data.mode,
                impersonator_email: data.impersonator_email,
                target_user_id: data.target_user_id,
                target_user_email: data.target_user_email,
                target_user_role: data.target_user_role,
                target_clinic_id: data.target_clinic_id,
                clinic_name: data.clinic_name,
                expires_at: data.expires_at,
                started_at: data.started_at,
            }))

            setImpersonateSuccess(`Acceso de soporte activado para ${data.clinic_name}. Los cambios se registrarán con tu identidad.`)
            setTimeout(() => router.push('/admin'), 1500)

        } catch (err) {
            console.error('Error impersonating clinic:', err)
            setImpersonateError(err instanceof Error ? err.message : 'Error al emular clínica')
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
            case 'read_only': return <Badge variant="warning">Solo lectura</Badge>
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
        { label: 'Dashboard', href: '/superadmin', icon: IconActivity },
        { label: 'Clínicas', href: '/superadmin', icon: IconBuilding, active: true },
    ]

    return (
        <SidebarLayout
            title="Detalle de clínica"
            subtitle={`Gestión de cuenta · Clínica #${clinic.clinic_id}`}
            navItems={navItems}
            onLogout={logout}
            rightActions={
                <Button
                    size="sm"
                    variant="primary"
                    onClick={handleImpersonateClinic}
                    disabled={impersonating || clinic.status === 'suspended'}
                >
                    <IconMask className="w-4 h-4" />
                    {impersonating ? 'Activando acceso...' : 'Entrar como admin (soporte)'}
                </Button>
            }
        >
            {impersonateError && (
                <Alert variant="error" className="mb-6">{impersonateError}</Alert>
            )}
            {impersonateSuccess && (
                <Alert variant="success" className="mb-6">{impersonateSuccess}</Alert>
            )}
            {clinic.billing_access_mode === 'read_only' && (
                <Alert variant="warning" className="mb-6">
                    Solo lectura por impago hasta {clinic.read_only_until ? new Date(`${clinic.read_only_until}Z`).toLocaleString('es-ES') : 'el fin del plazo de gracia'}. Después se suspenderá el acceso si la deuda continúa pendiente.
                </Alert>
            )}

            <section data-testid="clinic-context-summary" aria-label="Resumen de clínica" className="mb-6">
                <Card>
                    <div className="flex flex-col gap-5 md:flex-row md:items-center md:justify-between">
                        <div className="flex min-w-0 items-center gap-4">
                            <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300">
                                <IconBuilding className="h-7 w-7" />
                            </div>
                            <div className="min-w-0">
                                <div className="text-xs font-semibold uppercase tracking-wide text-surface-500">Ficha de clínica</div>
                                <h2 className="truncate text-xl font-semibold text-surface-900">{clinic.name}</h2>
                                <p className="truncate text-sm text-surface-500">
                                    Clínica #{clinic.clinic_id}{clinic.domain ? ` · ${clinic.domain}` : ''}
                                </p>
                            </div>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                            {getStatusBadge(clinic.billing_access_mode || clinic.status)}
                            <Badge variant="info">{clinic.plan_name || 'Sin plan'}</Badge>
                        </div>
                    </div>
                    <div className="mt-4 grid gap-3 border-t border-surface-200 pt-4 text-xs sm:grid-cols-3">
                        <div>
                            <div className="text-surface-500">Propietario</div>
                            <div className="mt-1 font-medium text-surface-800">{clinic.owner_name || clinic.owner_email || 'Sin propietario activo'}</div>
                            {clinic.owner_name && clinic.owner_email && <div className="mt-0.5 text-surface-500">{clinic.owner_email}</div>}
                        </div>
                        <div>
                            <div className="text-surface-500">Creada</div>
                            <div className="mt-1 font-medium text-surface-800">{clinic.created_at ? fmtDateTime(clinic.created_at) : '—'}</div>
                        </div>
                        <div>
                            <div className="text-surface-500">Última modificación</div>
                            <div className="mt-1 font-medium text-surface-800">{clinic.updated_at ? fmtDateTime(clinic.updated_at) : '—'}</div>
                        </div>
                    </div>
                    <div className="mt-5 grid grid-cols-2 gap-4 border-t border-surface-200 pt-4 sm:grid-cols-4">
                        <div>
                            <div className="text-xs text-surface-500">Profesionales activos</div>
                            <div className="mt-1 text-sm font-semibold text-surface-900">{clinic.doctors_used}</div>
                        </div>
                        <div>
                            <div className="text-xs text-surface-500">Puestos contratados</div>
                            <div className="mt-1 text-sm font-semibold text-surface-900">{clinic.billable_workstations}</div>
                        </div>
                        <div>
                            <div className="text-xs text-surface-500">Fallos de pago</div>
                            <div className="mt-1 text-sm font-semibold text-surface-900">{clinic.payment_failures}</div>
                        </div>
                        <div>
                            <div className="text-xs text-surface-500">Add-ons activos</div>
                            <div className="mt-1 text-sm font-semibold text-surface-900">{clinic.active_addons.length}</div>
                        </div>
                    </div>
                </Card>
            </section>

            <div className="mb-6 overflow-x-auto border-b border-surface-200" role="tablist" aria-label="Secciones de la clínica">
                <div className="flex min-w-max gap-2">
                    {([
                        ['overview', 'Resumen'],
                        ['commercial', 'Plan y condiciones'],
                        ['fiscal', 'Datos fiscales'],
                        ['team', 'Equipo'],
                        ['invoices', 'Facturas y cobros'],
                    ] as const).map(([tab, label]) => (
                        <button
                            key={tab}
                            type="button"
                            role="tab"
                            aria-selected={activeTab === tab}
                            onClick={() => setActiveTab(tab)}
                            className={`border-b-2 px-4 py-3 text-xs font-semibold uppercase tracking-wide transition-colors ${activeTab === tab ? 'border-brand-600 bg-surface-100 text-brand-700' : 'border-transparent text-surface-500 hover:bg-surface-50 hover:text-surface-800'}`}
                        >
                            {label}
                        </button>
                    ))}
                </div>
            </div>

            {/* Info General */}
            {activeTab === 'overview' && <div className="space-y-6">
            <Card className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                    <IconBuilding className="w-5 h-5 text-surface-500 dark:text-surface-400" />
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
                            <IconSettings className="w-3.5 h-3.5" />
                            Puestos contratados
                        </div>
                        <div className="text-sm font-medium text-surface-900">{clinic.billable_workstations}</div>
                        <div className="text-xs text-surface-500">simultáneos · configurable en condiciones comerciales</div>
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

            {/* Estado de configuración */}
            <Card className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                    <IconSettings className="w-5 h-5 text-surface-500 dark:text-surface-400" />
                    <h2 className="text-base font-semibold text-surface-900">Estado de configuración</h2>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div className="flex items-center gap-3 p-3 rounded-lg border border-surface-200">
                        {clinic.has_card ? (
                            <IconCheck className="w-5 h-5 text-success-600 flex-shrink-0" />
                        ) : (
                            <IconX className="w-5 h-5 text-danger-600 flex-shrink-0" />
                        )}
                        <div className="min-w-0">
                            <div className="flex items-center gap-2">
                                <IconCreditCard className="w-4 h-4 text-surface-500 dark:text-surface-400 flex-shrink-0" />
                                <span className="text-sm font-medium text-surface-700">Tarjeta de pago</span>
                            </div>
                            <div className="text-xs text-surface-500 truncate">
                                {clinic.has_card ? `Visa •••• ${clinic.card_last4}` : 'No configurada — necesaria para plan de pago'}
                            </div>
                        </div>
                    </div>
                    <div className="flex items-center gap-3 p-3 rounded-lg border border-surface-200">
                        {clinic.email_configured ? (
                            <IconCheck className="w-5 h-5 text-success-600 flex-shrink-0" />
                        ) : (
                            <IconX className="w-5 h-5 text-danger-600 flex-shrink-0" />
                        )}
                        <div className="min-w-0">
                            <div className="flex items-center gap-2">
                                <IconMail className="w-4 h-4 text-surface-500 dark:text-surface-400 flex-shrink-0" />
                                <span className="text-sm font-medium text-surface-700">Email de contacto</span>
                            </div>
                            <div className="text-xs text-surface-500 truncate">
                                {clinic.email_configured ? clinic.email : 'No configurado'}
                            </div>
                        </div>
                    </div>
                    <div className="flex items-center gap-3 p-3 rounded-lg border border-surface-200">
                        {clinic.email_invoices_enabled ? (
                            <IconCheck className="w-5 h-5 text-success-600 flex-shrink-0" />
                        ) : (
                            <IconX className="w-5 h-5 text-warning-600 flex-shrink-0" />
                        )}
                        <div className="min-w-0">
                            <div className="flex items-center gap-2">
                                <IconMail className="w-4 h-4 text-surface-500 dark:text-surface-400 flex-shrink-0" />
                                <span className="text-sm font-medium text-surface-700">Envío de facturas por email</span>
                            </div>
                            <div className="text-xs text-surface-500">
                                {clinic.email_invoices_enabled ? 'Activado' : 'Desactivado — las facturas se entregan en papel'}
                            </div>
                        </div>
                    </div>
                    <div className="flex items-center gap-3 p-3 rounded-lg border border-surface-200">
                        <IconCheck className="w-5 h-5 text-success-600 flex-shrink-0" />
                        <div className="min-w-0">
                            <div className="flex items-center gap-2">
                                <IconSettings className="w-4 h-4 text-surface-500 dark:text-surface-400 flex-shrink-0" />
                                <span className="text-sm font-medium text-surface-700">Add-ons activos</span>
                            </div>
                            <div className="flex gap-1 mt-1 flex-wrap">
                                {clinic.active_addons.length > 0
                                    ? clinic.active_addons.map(a => <Badge key={a} variant="info" className="text-xs">{a}</Badge>)
                                    : <span className="text-xs text-surface-500">Sin add-ons activos</span>
                                }
                            </div>
                        </div>
                    </div>
                </div>
            </Card>
            </div>}

            {/* Datos Fiscales */}
            {activeTab === 'fiscal' && <ClinicFiscal clinicId={clinic.clinic_id} clinicDetail={clinic} onChange={loadClinic} />}

            {/* Uso */}
            {activeTab === 'overview' && <>
            <Card className="mb-6">
                <div className="flex items-center gap-2 mb-4">
                    <IconActivity className="w-5 h-5 text-surface-500 dark:text-surface-400" />
                    <h2 className="text-base font-semibold text-surface-900">Uso del mes</h2>
                </div>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
                    <div><div className="text-xs text-surface-500">Consultas</div><div className="text-xl font-semibold">{clinic.consultations_used}</div><div className="text-xs text-success-700">ilimitadas</div></div>
                    <div><div className="text-xs text-surface-500">Facultativos activos</div><div className="text-xl font-semibold">{clinic.doctors_used}</div><div className="text-xs text-surface-500">incluidos en el plan: {clinic.doctors_limit}</div></div>
                    <div><div className="text-xs text-surface-500">Minutos de vídeo</div><div className="text-xl font-semibold">{clinic.video_minutes}</div></div>
                    <div><div className="text-xs text-surface-500">Almacenamiento</div><div className="text-xl font-semibold">{clinic.storage_mb} MB</div></div>
                </div>
            </Card>
            </>}

            {activeTab === 'commercial' && <>
            <ClinicCommercial clinicId={clinic.clinic_id} planId={clinic.plan_id} billableWorkstations={clinic.billable_workstations} onChange={loadClinic} />
            <ClinicDeal clinicId={clinic.clinic_id} onChange={loadClinic} />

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
            </>}

            {activeTab === 'team' && <ClinicMembersPanel clinicId={clinic.clinic_id} />}
            {activeTab === 'invoices' && <ClinicInvoicesPanel clinicId={clinic.clinic_id} />}
        </SidebarLayout>
    )
}
