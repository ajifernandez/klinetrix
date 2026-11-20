'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Card, Badge, StatCard } from '@/components/ui/components'
import {
  IconActivity,
  IconHome,
  IconUsers,
  IconCalendar,
  IconDollarSign,
  IconFileText,
  IconShield,
  IconClipboard,
  IconCheck,
  IconAlertTriangle,
  IconTrendingUp,
} from '@/components/ui/icons'

type Metrics = {
  timestamp: string
  consultations: {
    today: number
    completed_today: number
    this_week: number
    avg_duration_minutes: number
  }
  users: {
    doctors: number
    patients: number
  }
  clinics: {
    total: number
    active: number
  }
}

type UsageSummary = {
  period_days: number
  since: string
  status_breakdown: Record<string, number>
  specialty_breakdown: Record<string, number>
}

export default function AdminMonitoringPage() {
  const router = useRouter()
  const apiBase = getApiBase()
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [usage, setUsage] = useState<UsageSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [impersonationInfo, setImpersonationInfo] = useState<{
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
  } | null>(null)

  useEffect(() => {
    const token = getToken()
    if (!token) router.push('/login')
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
        // ignore
      }
    }
    loadData()
  }, [router])

  const loadData = async () => {
    const token = getToken()
    if (!token) return
    try {
      const [metricsRes, usageRes] = await Promise.all([
        fetch(`${apiBase}/monitoring/metrics`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        fetch(`${apiBase}/monitoring/usage/summary?days=30`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ])
      if (metricsRes.ok) {
        setMetrics(await metricsRes.json())
      }
      if (usageRes.ok) {
        setUsage(await usageRes.json())
      }
    } catch {
      // ignore
    } finally {
      setLoading(false)
    }
  }

  const handleStopImpersonation = async () => {
    const token = getToken()
    if (!token) return
    try {
      await fetch(`${apiBase}/impersonation/stop-impersonation`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    } catch {
      // ignore
    }
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    setImpersonationInfo(null)
    window.location.href = '/superadmin'
  }

  const logout = () => {
    if (impersonationInfo) {
      handleStopImpersonation()
    } else {
      localStorage.removeItem('admin_token')
      localStorage.removeItem('impersonation_token')
      localStorage.removeItem('impersonation_info')
      router.push('/login')
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Prescripciones', href: '/admin/prescriptions', icon: IconFileText },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity, active: true },
  ]

  if (loading) {
    return (
      <SidebarLayout
        title="Administración Clínica"
        subtitle="Monitorización"
        navItems={navItems}
        onLogout={logout}
      >
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-brand-600 border-t-transparent"></div>
        </div>
      </SidebarLayout>
    )
  }

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Monitorización del sistema"
      navItems={navItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
    >
      {/* System health */}
      <div className="mb-6">
        <h2 className="text-base font-semibold text-surface-900 mb-3">Estado del sistema</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Card>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-success-50 flex items-center justify-center">
                <IconCheck className="w-5 h-5 text-success-600" />
              </div>
              <div>
                <p className="text-sm text-surface-500">Base de datos</p>
                <p className="font-medium text-success-600">Conectada</p>
              </div>
            </div>
          </Card>
          <Card>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
                <IconActivity className="w-5 h-5 text-brand-600" />
              </div>
              <div>
                <p className="text-sm text-surface-500">Última actualización</p>
                <p className="font-medium text-surface-900">
                  {metrics?.timestamp
                    ? new Date(metrics.timestamp).toLocaleTimeString('es-ES')
                    : '-'}
                </p>
              </div>
            </div>
          </Card>
          <Card>
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
                <IconUsers className="w-5 h-5 text-brand-600" />
              </div>
              <div>
                <p className="text-sm text-surface-500">Clínicas activas</p>
                <p className="font-medium text-surface-900">
                  {metrics?.clinics.active ?? 0} / {metrics?.clinics.total ?? 0}
                </p>
              </div>
            </div>
          </Card>
        </div>
      </div>

      {/* Key metrics */}
      <div className="mb-6">
        <h2 className="text-base font-semibold text-surface-900 mb-3">Métricas clave</h2>
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
          <StatCard
            label="Consultas hoy"
            value={metrics?.consultations.today ?? 0}
            icon={<IconCalendar className="w-5 h-5 text-brand-600" />}
          />
          <StatCard
            label="Completadas hoy"
            value={metrics?.consultations.completed_today ?? 0}
            icon={<IconCheck className="w-5 h-5 text-success-600" />}
          />
          <StatCard
            label="Esta semana"
            value={metrics?.consultations.this_week ?? 0}
            icon={<IconTrendingUp className="w-5 h-5 text-warning-600" />}
          />
          <StatCard
            label="Duración media"
            value={`${metrics?.consultations.avg_duration_minutes ?? 0} min`}
            icon={<IconActivity className="w-5 h-5 text-brand-600" />}
          />
        </div>
      </div>

      {/* Users */}
      <div className="mb-6">
        <h2 className="text-base font-semibold text-surface-900 mb-3">Usuarios</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <Card>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-surface-500">Médicos</p>
                <p className="text-2xl font-bold text-surface-900">
                  {metrics?.users.doctors ?? 0}
                </p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-brand-50 flex items-center justify-center">
                <IconUsers className="w-6 h-6 text-brand-600" />
              </div>
            </div>
          </Card>
          <Card>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm text-surface-500">Pacientes</p>
                <p className="text-2xl font-bold text-surface-900">
                  {metrics?.users.patients ?? 0}
                </p>
              </div>
              <div className="w-12 h-12 rounded-xl bg-success-50 flex items-center justify-center">
                <IconUsers className="w-6 h-6 text-success-600" />
              </div>
            </div>
          </Card>
        </div>
      </div>

      {/* Usage breakdown */}
      {usage && (
        <div>
          <h2 className="text-base font-semibold text-surface-900 mb-3">
            Uso últimos {usage.period_days} días
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Status breakdown */}
            <Card>
              <h3 className="text-sm font-medium text-surface-700 mb-3">Por estado</h3>
              <div className="space-y-2">
                {Object.entries(usage.status_breakdown).map(([status, count]) => {
                  const statusBadge = (s: string) => {
                    switch (s) {
                      case 'completed':
                        return <Badge variant="success">{s}</Badge>
                      case 'confirmed':
                        return <Badge variant="info">{s}</Badge>
                      case 'pending':
                        return <Badge variant="warning">{s}</Badge>
                      case 'cancelled':
                        return <Badge variant="danger">{s}</Badge>
                      default:
                        return <Badge variant="neutral">{s}</Badge>
                    }
                  }
                  return (
                    <div key={status} className="flex items-center justify-between">
                      {statusBadge(status)}
                      <span className="font-medium text-surface-900">{count}</span>
                    </div>
                  )
                })}
              </div>
            </Card>

            {/* Specialty breakdown */}
            <Card>
              <h3 className="text-sm font-medium text-surface-700 mb-3">Por especialidad</h3>
              <div className="space-y-2">
                {Object.entries(usage.specialty_breakdown)
                  .sort(([, a], [, b]) => b - a)
                  .map(([specialty, count]) => (
                    <div key={specialty} className="flex items-center justify-between">
                      <span className="text-sm text-surface-700">{specialty}</span>
                      <span className="font-medium text-surface-900">{count}</span>
                    </div>
                  ))}
              </div>
            </Card>
          </div>
        </div>
      )}
    </SidebarLayout>
  )
}
