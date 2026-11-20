'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Card, Badge, Input, EmptyState } from '@/components/ui/components'
import {
  IconShield,
  IconHome,
  IconUsers,
  IconCalendar,
  IconDollarSign,
  IconFileText,
  IconActivity,
  IconClipboard,
  IconSearch,
} from '@/components/ui/icons'

type AuditLog = {
  id: number
  user_id: number
  user_email: string
  action: string
  resource_type: string
  resource_id: string | null
  patient_id: number | null
  clinic_id: number | null
  ip_address: string | null
  created_at: string
  details: string | null
}

export default function AdminAuditLogsPage() {
  const router = useRouter()
  const apiBase = getApiBase()
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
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
    loadLogs()
  }, [router])

  const loadLogs = async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/rgpd/audit/logs?limit=200`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setLogs(data)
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
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  const filteredLogs = logs.filter((log) => {
    return (
      !search ||
      log.user_email.toLowerCase().includes(search.toLowerCase()) ||
      log.action.toLowerCase().includes(search.toLowerCase()) ||
      (log.resource_type || '').toLowerCase().includes(search.toLowerCase()) ||
      (log.details || '').toLowerCase().includes(search.toLowerCase())
    )
  })

  const actionBadge = (action: string) => {
    const lower = action.toLowerCase()
    if (lower.includes('create') || lower.includes('add')) {
      return <Badge variant="success">{action}</Badge>
    }
    if (lower.includes('update') || lower.includes('edit')) {
      return <Badge variant="info">{action}</Badge>
    }
    if (lower.includes('delete') || lower.includes('cancel')) {
      return <Badge variant="danger">{action}</Badge>
    }
    if (lower.includes('access') || lower.includes('view')) {
      return <Badge variant="secondary">{action}</Badge>
    }
    if (lower.includes('impersonat')) {
      return <Badge variant="warning">{action}</Badge>
    }
    return <Badge variant="secondary">{action}</Badge>
  }

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Registro de auditoría RGPD"
      navItems={navItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
    >
      {/* Search */}
      <div className="flex flex-col md:flex-row gap-3 mb-6">
        <div className="flex-1 relative">
          <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400" />
          <Input
            placeholder="Buscar por usuario, acción, recurso o detalles..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
        </div>
      </div>

      {/* Logs list */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-brand-600 border-t-transparent"></div>
        </div>
      ) : filteredLogs.length === 0 ? (
        <EmptyState
          icon={<IconShield className="w-12 h-12 text-surface-300" />}
          title="No hay registros de auditoría"
          description="No se encontraron registros con los filtros aplicados."
        />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-200">
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Fecha/Hora</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Usuario</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Acción</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Recurso</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">IP</th>
                </tr>
              </thead>
              <tbody>
                {filteredLogs.map((log) => (
                  <tr key={log.id} className="border-b border-surface-100 hover:bg-surface-50">
                    <td className="py-3 px-4 text-surface-600 whitespace-nowrap">
                      {new Date(log.created_at).toLocaleString('es-ES')}
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-medium">
                          {log.user_email[0]?.toUpperCase()}
                        </div>
                        <span className="text-surface-900">{log.user_email}</span>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      {actionBadge(log.action)}
                    </td>
                    <td className="py-3 px-4 text-surface-600">
                      {log.resource_type && (
                        <span>
                          {log.resource_type}
                          {log.resource_id && ` #${log.resource_id}`}
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4 text-surface-500 font-mono text-xs">
                      {log.ip_address || '-'}
                    </td>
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
