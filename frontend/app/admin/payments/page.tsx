'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Card, Badge, Button, Input, EmptyState } from '@/components/ui/components'
import {
  IconDollarSign,
  IconHome,
  IconUsers,
  IconCalendar,
  IconFileText,
  IconShield,
  IconActivity,
  IconClipboard,
  IconSearch,
  IconCheck,
  IconX,
  IconClock,
} from '@/components/ui/icons'

type Payment = {
  id: number
  consultation_id: number
  amount: number
  currency: string
  status: string
  created_at: string
  completed_at: string | null
  consultation?: {
    patient?: {
      full_name: string
    }
    doctor?: {
      full_name: string
    }
    specialty: string
    scheduled_at: string
  }
}

export default function AdminPaymentsPage() {
  const router = useRouter()
  const apiBase = getApiBase()
  const [payments, setPayments] = useState<Payment[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('all')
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
    loadPayments()
  }, [router])

  const loadPayments = async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/payments/doctor/payments?limit=200`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setPayments(data)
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

  const filteredPayments = payments.filter((p) => {
    const matchesSearch =
      !search ||
      (p.consultation?.patient?.full_name?.toLowerCase().includes(search.toLowerCase()) ?? false) ||
      (p.consultation?.doctor?.full_name?.toLowerCase().includes(search.toLowerCase()) ?? false) ||
      (p.consultation?.specialty?.toLowerCase().includes(search.toLowerCase()) ?? false)
    const matchesStatus = statusFilter === 'all' || p.status === statusFilter
    return matchesSearch && matchesStatus
  })

  const totalAmount = filteredPayments
    .filter((p) => p.status === 'completed')
    .reduce((sum, p) => sum + Number(p.amount), 0)

  const pendingAmount = filteredPayments
    .filter((p) => p.status === 'pending')
    .reduce((sum, p) => sum + Number(p.amount), 0)

  const statusBadge = (status: string) => {
    switch (status) {
      case 'completed':
        return <Badge variant="success">Completado</Badge>
      case 'pending':
        return <Badge variant="warning">Pendiente</Badge>
      case 'failed':
        return <Badge variant="danger">Fallido</Badge>
      case 'processing':
        return <Badge variant="info">Procesando</Badge>
      default:
        return <Badge variant="secondary">{status}</Badge>
    }
  }

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Pagos y transacciones"
      navItems={navItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
    >
      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <Card>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-surface-500">Total cobrado</p>
              <p className="text-2xl font-bold text-success-600">{totalAmount.toFixed(2)} €</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-success-50 flex items-center justify-center">
              <IconCheck className="w-6 h-6 text-success-600" />
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-surface-500">Pendiente de cobro</p>
              <p className="text-2xl font-bold text-warning-600">{pendingAmount.toFixed(2)} €</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-warning-50 flex items-center justify-center">
              <IconClock className="w-6 h-6 text-warning-600" />
            </div>
          </div>
        </Card>
        <Card>
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-surface-500">Total transacciones</p>
              <p className="text-2xl font-bold text-surface-900">{filteredPayments.length}</p>
            </div>
            <div className="w-12 h-12 rounded-xl bg-brand-50 flex items-center justify-center">
              <IconDollarSign className="w-6 h-6 text-brand-600" />
            </div>
          </div>
        </Card>
      </div>

      {/* Filters */}
      <div className="flex flex-col md:flex-row gap-3 mb-6">
        <div className="flex-1 relative">
          <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400" />
          <Input
            placeholder="Buscar por paciente, doctor o especialidad..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="px-3 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
        >
          <option value="all">Todos los estados</option>
          <option value="completed">Completado</option>
          <option value="pending">Pendiente</option>
          <option value="processing">Procesando</option>
          <option value="failed">Fallido</option>
        </select>
      </div>

      {/* Payments list */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-brand-600 border-t-transparent"></div>
        </div>
      ) : filteredPayments.length === 0 ? (
        <EmptyState
          icon={<IconDollarSign className="w-12 h-12 text-surface-300" />}
          title="No hay pagos"
          description="No se encontraron transacciones con los filtros aplicados."
        />
      ) : (
        <Card>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-200">
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Paciente</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Doctor</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Especialidad</th>
                  <th className="text-left py-3 px-4 font-medium text-surface-500">Fecha</th>
                  <th className="text-right py-3 px-4 font-medium text-surface-500">Monto</th>
                  <th className="text-center py-3 px-4 font-medium text-surface-500">Estado</th>
                </tr>
              </thead>
              <tbody>
                {filteredPayments.map((payment) => (
                  <tr key={payment.id} className="border-b border-surface-100 hover:bg-surface-50">
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-medium">
                          {(payment.consultation?.patient?.full_name || '?')[0]?.toUpperCase()}
                        </div>
                        <span className="font-medium text-surface-900">
                          {payment.consultation?.patient?.full_name || 'Desconocido'}
                        </span>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-surface-600">
                      {payment.consultation?.doctor?.full_name || '-'}
                    </td>
                    <td className="py-3 px-4 text-surface-600">
                      {payment.consultation?.specialty || '-'}
                    </td>
                    <td className="py-3 px-4 text-surface-600">
                      {payment.consultation?.scheduled_at
                        ? new Date(payment.consultation.scheduled_at).toLocaleDateString('es-ES')
                        : '-'}
                    </td>
                    <td className="py-3 px-4 text-right font-medium text-surface-900">
                      {Number(payment.amount).toFixed(2)} {payment.currency}
                    </td>
                    <td className="py-3 px-4 text-center">
                      {statusBadge(payment.status)}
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
