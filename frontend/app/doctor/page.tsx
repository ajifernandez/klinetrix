'use client'

import Link from 'next/link'
import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, StatCard, Alert, EmptyState } from '@/components/ui/components'
import {
  IconHome,
  IconUsers,
  IconCalendar,
  IconClipboard,
  IconDollarSign,
  IconClock,
  IconTrendingUp,
} from '@/components/ui/icons'

type Consultation = {
  id: number
  patient_id: number
  doctor_id: number
  consultation_type: string
  specialty: string
  reason_for_visit?: string | null
  scheduled_at: string
  duration_minutes: number
  status: string
  notes?: string | null
  jitsi_room_name?: string | null
  jitsi_room_url?: string | null
  created_at: string
  updated_at: string
  started_at?: string | null
  ended_at?: string | null
  patient?: {
    id: number
    full_name?: string | null
    email: string
    phone?: string | null
  }
}

type Patient = {
  id: number
  full_name?: string | null
  email: string
  phone?: string | null
  created_at: string
  records_count: number
  latest_record_date?: string | null
}

type ClinicalTemplate = {
  id: number
  name: string
  description?: string | null
  chief_complaint?: string | null
  background?: string | null
  assessment?: string | null
  plan?: string | null
  allergies?: string | null
  medications?: string | null
  created_at: string
}

type Payment = {
  id: number
  consultation_id: number
  amount: number
  currency: string
  status: string
  stripe_payment_intent_id?: string | null
  stripe_session_id?: string | null
  stripe_customer_id?: string | null
  refund_amount?: number | null
  stripe_refund_id?: string | null
  created_at: string
  updated_at: string
  completed_at?: string | null
  consultation?: {
    id: number
    patient?: {
      id: number
      full_name?: string | null
      email: string
    }
  }
}

function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
}

function formatDate(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('es-ES')
}

function getStatusColor(status: string) {
  switch (status) {
    case 'scheduled': return 'bg-brand-100 text-brand-800'
    case 'confirmed': return 'bg-success-100 text-success-800'
    case 'in_progress': return 'bg-warning-100 text-warning-800'
    case 'completed': return 'bg-surface-100 text-surface-800'
    case 'cancelled': return 'bg-danger-100 text-danger-800'
    default: return 'bg-surface-100 text-surface-800'
  }
}

function getPaymentStatusColor(status: string) {
  switch (status) {
    case 'pending': return 'bg-warning-100 text-warning-800'
    case 'paid': return 'bg-success-100 text-success-800'
    case 'failed': return 'bg-danger-100 text-danger-800'
    default: return 'bg-surface-100 text-surface-800'
  }
}

export default function DoctorDashboardPage() {
  const router = useRouter()

  const apiBase = getApiBase()

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [todayConsultations, setTodayConsultations] = useState<Consultation[]>([])
  const [recentPatients, setRecentPatients] = useState<Patient[]>([])
  const [templates, setTemplates] = useState<ClinicalTemplate[]>([])
  const [recentPayments, setRecentPayments] = useState<Payment[]>([])
  const [stats, setStats] = useState({
    totalPatients: 0,
    totalConsultations: 0,
    totalRevenue: 0,
    pendingPayments: 0
  })
  const [userRole, setUserRole] = useState<string | null>(null)
  const [impersonationInfo, setImpersonationInfo] = useState<{
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
  } | null>(null)

  // Financial data is only visible to owner and admin roles
  const canSeeFinancial = userRole === 'owner' || userRole === 'medical_admin' || userRole === 'administration'

  const loadData = async () => {
    setError(null)
    setLoading(true)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      // Get user role to determine what to show
      const meRes = await fetch(`${apiBase}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (meRes.ok) {
        const meData = await meRes.json()
        setUserRole(meData.role || null)
      }

      // Load today's consultations
      const today = new Date().toISOString().split('T')[0]
      const consultationsRes = await fetch(`${apiBase}/doctor/consultations`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      if (consultationsRes.status === 401) {
        localStorage.removeItem('doctor_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      let consultationsData: Consultation[] = []
      if (consultationsRes.ok) {
        consultationsData = (await consultationsRes.json()) as Consultation[]
        const todayConsults = consultationsData.filter(c => 
          c.scheduled_at.startsWith(today)
        ).sort((a, b) => new Date(a.scheduled_at).getTime() - new Date(b.scheduled_at).getTime())
        setTodayConsultations(todayConsults)
      }

      // Load recent patients
      const patientsRes = await fetch(`${apiBase}/doctor/patients`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      let patientsData: Patient[] = []
      if (patientsRes.ok) {
        patientsData = (await patientsRes.json()) as Patient[]
        const recent = patientsData
          .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
          .slice(0, 5)
        setRecentPatients(recent)
      }

      // Load templates
      const templatesRes = await fetch(`${apiBase}/templates`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      if (templatesRes.ok) {
        const templatesData = (await templatesRes.json()) as ClinicalTemplate[]
        setTemplates(templatesData)
      }

      // Load recent payments
      const paymentsRes = await fetch(`${apiBase}/payments/doctor/payments`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      if (paymentsRes.ok) {
        const payments = (await paymentsRes.json()) as Payment[]
        const recent = payments
          .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
          .slice(0, 5)
        setRecentPayments(recent)
        
        // Calculate stats - ensure amount is always a number
        const totalRevenue = payments
          .filter(p => p.status === 'completed')
          .reduce((sum, p) => sum + Number(p.amount), 0)
        
        const pendingPayments = payments.filter(p => p.status === 'pending').length

        setStats({
          totalPatients: patientsData.length,
          totalConsultations: consultationsData.length,
          totalRevenue,
          pendingPayments
        })
      }

    } catch (e: any) {
      setError(e?.message || 'Error cargando datos')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
    // Check if we're impersonating
    const info = localStorage.getItem('impersonation_info')
    if (info) {
      try {
        const parsed = JSON.parse(info)
        setImpersonationInfo({
          impersonatorEmail: parsed.impersonator_email,
          targetEmail: parsed.target_user_email,
          startedAt: parsed.started_at,
        })
      } catch {
        // ignore parse errors
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleStopImpersonation = async () => {
    const token = getToken()
    if (!token) return
    try {
      await fetch(`${apiBase}/impersonation/stop-impersonation`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    } catch {
      // ignore errors
    }
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    setImpersonationInfo(null)
    // Redirect back to superadmin
    window.location.href = '/superadmin'
  }

  const logout = () => {
    if (impersonationInfo) {
      handleStopImpersonation()
    } else {
      localStorage.removeItem('doctor_token')
      localStorage.removeItem('impersonation_token')
      localStorage.removeItem('impersonation_info')
      router.push('/login')
    }
  }

  const doctorNavItems = [
    { label: 'Dashboard', href: '/doctor', icon: IconHome },
    { label: 'Pacientes', href: '/doctor/patients', icon: IconUsers },
    { label: 'Agenda', href: '/doctor/agenda', icon: IconCalendar },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    ...(canSeeFinancial ? [
      { label: 'Pagos', href: '/doctor/payments', icon: IconDollarSign },
      { label: 'Ganancias', href: '/doctor/ganancias', icon: IconTrendingUp },
    ] : []),
  ]

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'scheduled': return 'info'
      case 'confirmed': return 'success'
      case 'in_progress': return 'warning'
      case 'completed': return 'neutral'
      case 'cancelled': return 'danger'
      default: return 'neutral'
    }
  }

  const getPaymentStatusBadge = (status: string) => {
    switch (status) {
      case 'pending': return 'warning'
      case 'paid': case 'completed': return 'success'
      case 'failed': return 'danger'
      default: return 'neutral'
    }
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-surface-50 flex items-center justify-center">
        <div className="flex items-center gap-3 text-surface-500">
          <div className="w-5 h-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
          <span className="text-sm">Cargando dashboard...</span>
        </div>
      </div>
    )
  }

  return (
    <SidebarLayout
      title="Dashboard Médico"
      subtitle={new Date().toLocaleDateString('es-ES', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
      navItems={doctorNavItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
    >
      {error && (
        <Alert variant="error" className="mb-6">{error}</Alert>
      )}

      <div className="space-y-6">
        {/* Stats */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard label="Total Pacientes" value={stats.totalPatients} icon={<IconUsers className="w-5 h-5" />} color="brand" />
          <StatCard label="Total Consultas" value={stats.totalConsultations} icon={<IconCalendar className="w-5 h-5" />} color="success" />
          {canSeeFinancial && (
            <>
              <StatCard label="Ingresos Totales" value={`${stats.totalRevenue.toFixed(2)}€`} icon={<IconDollarSign className="w-5 h-5" />} color="brand" />
              <StatCard label="Pagos Pendientes" value={stats.pendingPayments} icon={<IconClock className="w-5 h-5" />} color="warning" />
            </>
          )}
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Today's Agenda */}
          <Card>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-surface-900">Agenda del Día</h2>
              <Badge variant="info">{todayConsultations.length} consultas</Badge>
            </div>
            <div className="space-y-3">
              {todayConsultations.length > 0 ? (
                todayConsultations.map((consultation) => (
                  <div key={consultation.id} className="flex items-start gap-3 p-3 rounded-lg border border-surface-100 hover:bg-surface-50 transition-colors">
                    <div className="w-1 h-10 bg-brand-500 rounded-full flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-medium text-surface-900 truncate">
                          {consultation.patient?.full_name || 'Paciente'}
                        </span>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          <Badge variant={getStatusBadge(consultation.status)}>{consultation.status}</Badge>
                          <span className="text-xs text-surface-500">{formatTime(consultation.scheduled_at)}</span>
                        </div>
                      </div>
                      <p className="text-xs text-surface-500 mt-0.5">{consultation.consultation_type || 'Consulta médica'}</p>
                      {consultation.patient?.id && (
                        <Link
                          href={`/doctor/patients/${consultation.patient.id}`}
                          className="inline-flex items-center gap-1 mt-2 text-xs font-medium text-brand-600 hover:text-brand-700 transition-colors"
                        >
                          Ver ficha
                          <svg className="w-3 h-3" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><polyline points="9,18 15,12 9,6" /></svg>
                        </Link>
                      )}
                    </div>
                  </div>
                ))
              ) : (
                <EmptyState title="Sin consultas hoy" description="No hay consultas programadas para hoy." />
              )}
            </div>
          </Card>

          {/* Recent Patients */}
          <Card>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-surface-900">Pacientes Recientes</h2>
              <Link href="/doctor/patients" className="text-xs font-medium text-brand-600 hover:text-brand-700 transition-colors">
                Ver todos
              </Link>
            </div>
            <div className="space-y-1">
              {recentPatients.map((patient) => (
                <Link
                  key={patient.id}
                  href={`/doctor/patients/${patient.id}`}
                  className="flex items-center justify-between p-3 rounded-lg hover:bg-surface-50 transition-colors"
                >
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-surface-900 truncate">{patient.full_name || 'Sin nombre'}</p>
                    <p className="text-xs text-surface-500">{patient.email}</p>
                  </div>
                  <Badge variant="neutral">{patient.records_count} notas</Badge>
                </Link>
              ))}
            </div>
          </Card>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Templates */}
          <Card>
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-base font-semibold text-surface-900">Plantillas Clínicas</h2>
              <Link href="/doctor/templates" className="text-xs font-medium text-brand-600 hover:text-brand-700 transition-colors">
                Gestionar
              </Link>
            </div>
            <div className="space-y-2">
              {templates.slice(0, 3).map((template) => (
                <div key={template.id} className="flex items-start gap-3 p-3 rounded-lg border border-surface-100">
                  <div className="w-1 h-10 bg-brand-500 rounded-full flex-shrink-0" />
                  <div>
                    <p className="text-sm font-medium text-surface-900">{template.name}</p>
                    <p className="text-xs text-surface-500">{template.description || 'Sin descripción'}</p>
                  </div>
                </div>
              ))}
              {templates.length > 3 && (
                <Link href="/doctor/templates" className="text-xs font-medium text-brand-600 hover:text-brand-700 transition-colors">
                  Ver {templates.length - 3} más →
                </Link>
              )}
            </div>
          </Card>

          {/* Recent Payments - only for owner/admin */}
          {canSeeFinancial && (
            <Card>
              <div className="flex items-center justify-between mb-4">
                <h2 className="text-base font-semibold text-surface-900">Pagos Recientes</h2>
                <Link href="/doctor/payments" className="text-xs font-medium text-brand-600 hover:text-brand-700 transition-colors">
                  Ver todos
                </Link>
              </div>
              <div className="space-y-1">
                {recentPayments.map((payment) => (
                  <div key={payment.id} className="flex items-center justify-between p-3 rounded-lg hover:bg-surface-50 transition-colors">
                    <div>
                      <p className="text-sm font-medium text-surface-900">{Number(payment.amount).toFixed(2)}€</p>
                      <p className="text-xs text-surface-500">{payment.consultation?.patient?.full_name || 'Paciente'}</p>
                    </div>
                    <Badge variant={getPaymentStatusBadge(payment.status)}>{payment.status}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          )}
        </div>

        {/* Quick Actions */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Acciones Rápidas</h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <Link href="/doctor/patients" className="flex items-center justify-center gap-2 px-4 py-3 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors">
              <IconUsers className="w-4 h-4" />
              Buscar Pacientes
            </Link>
            <Link href="/doctor/templates" className="flex items-center justify-center gap-2 px-4 py-3 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors">
              <IconClipboard className="w-4 h-4" />
              Gestionar Plantillas
            </Link>
            {canSeeFinancial && (
              <Link href="/doctor/payments" className="flex items-center justify-center gap-2 px-4 py-3 bg-success-600 text-white text-sm font-medium rounded-lg hover:bg-success-700 transition-colors">
                <IconDollarSign className="w-4 h-4" />
                Ver Pagos
              </Link>
            )}
          </div>
        </Card>
      </div>
    </SidebarLayout>
  )
}
