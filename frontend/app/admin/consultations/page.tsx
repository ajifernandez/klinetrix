'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Input, Button, EmptyState } from '@/components/ui/components'
import {
  IconCalendar,
  IconClock,
  IconUsers,
  IconStethoscope,
  IconArrowLeft,
  IconHome,
  IconDollarSign,
  IconFileText,
  IconShield,
  IconClipboard,
  IconActivity,
  IconCheck,
  IconX,
} from '@/components/ui/icons'

type Patient = {
  id: number
  full_name?: string | null
  email: string
  phone?: string | null
}

type Doctor = {
  id: number
  email: string
  full_name?: string | null
  specialty?: string | null
}

type Consultation = {
  id: number
  scheduled_at: string
  duration_minutes: number
  status: string
  consultation_type: string
  specialty: string
  reason_for_visit?: string | null
  patient: Patient
  doctor: Doctor
}

export default function AdminConsultationsPage() {
  const router = useRouter()

  const apiBase = getApiBase()

  const [day, setDay] = useState<string>(() => {
    const d = new Date()
    const yyyy = d.getFullYear()
    const mm = String(d.getMonth() + 1).padStart(2, '0')
    const dd = String(d.getDate()).padStart(2, '0')
    return `${yyyy}-${mm}-${dd}`
  })

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [items, setItems] = useState<Consultation[]>([])

  const load = async () => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    setLoading(true)
    setError(null)
    try {
      const url = new URL(`${apiBase}/admin/consultations`, window.location.origin)
      if (day) url.searchParams.set('day', day)
      const res = await fetch(url.toString(), {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.status === 401) {
        localStorage.removeItem('admin_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error cargando consultas')
      }
      setItems((await res.json()) as Consultation[])
    } catch (e: any) {
      setError(e?.message || 'Error cargando consultas')
    } finally {
      setLoading(false)
    }
  }

  const setStatus = async (id: number, status: string) => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    setError(null)
    try {
      const res = await fetch(`${apiBase}/admin/consultations/${id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ status }),
      })

      if (res.status === 401) {
        localStorage.removeItem('admin_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error actualizando')
      }

      await load()
    } catch (e: any) {
      setError(e?.message || 'Error actualizando')
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const logout = () => {
    localStorage.removeItem('admin_token')
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    router.push('/login')
  }

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'confirmed': return <Badge variant="success">Confirmada</Badge>
      case 'cancelled': return <Badge variant="danger">Cancelada</Badge>
      case 'completed': return <Badge variant="info">Completada</Badge>
      case 'scheduled': return <Badge variant="warning">Programada</Badge>
      default: return <Badge variant="neutral">{status}</Badge>
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar, active: true },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Prescripciones', href: '/admin/prescriptions', icon: IconFileText },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  return (
    <SidebarLayout
      title="Consultas"
      subtitle="Gestión de citas"
      navItems={navItems}
      onLogout={logout}
      rightActions={
        <Link href="/admin" className="flex items-center gap-1.5 text-sm text-surface-600 hover:text-surface-900 transition-colors">
          <IconArrowLeft className="w-4 h-4" />
          Dashboard
        </Link>
      }
    >
      {error && (
        <Alert variant="error" className="mb-6">{error}</Alert>
      )}

      <Card className="mb-6">
        <div className="flex flex-col md:flex-row gap-3 md:items-end">
          <div className="flex-1">
            <Input
              type="date"
              value={day}
              onChange={(e) => setDay(e.target.value)}
            />
          </div>
          <div>
            <Button onClick={load} disabled={loading}>
              <IconCalendar className="w-4 h-4" />
              Cargar
            </Button>
          </div>
        </div>
      </Card>

      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="inline-flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
            <span className="text-sm text-surface-500">Cargando consultas…</span>
          </div>
        </div>
      ) : items.length > 0 ? (
        <Card padding={false}>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead>
                <tr className="border-b border-surface-200 bg-surface-50">
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Hora</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Paciente</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Médico</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Tipo</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Estado</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Acciones</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {items.map((c) => {
                  const time = new Date(c.scheduled_at).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  })
                  return (
                    <tr key={c.id} className="hover:bg-surface-50 transition-colors">
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-2">
                          <IconClock className="w-4 h-4 text-surface-400" />
                          <span className="text-sm font-medium text-surface-900">{time}</span>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-brand-50 flex items-center justify-center">
                            <IconUsers className="w-4 h-4 text-brand-600" />
                          </div>
                          <div>
                            <div className="text-sm font-medium text-surface-900">{c.patient.full_name || c.patient.email}</div>
                            <div className="text-xs text-surface-400">{c.patient.phone || '—'}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-3">
                          <div className="w-8 h-8 rounded-full bg-success-50 flex items-center justify-center">
                            <IconStethoscope className="w-4 h-4 text-success-600" />
                          </div>
                          <div>
                            <div className="text-sm font-medium text-surface-900">{c.doctor.full_name || c.doctor.email}</div>
                            <div className="text-xs text-surface-400">{c.doctor.specialty || '—'}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-6 py-4">
                        <Badge variant="neutral">{c.consultation_type}</Badge>
                      </td>
                      <td className="px-6 py-4">
                        {getStatusBadge(c.status)}
                      </td>
                      <td className="px-6 py-4">
                        <div className="flex items-center gap-2">
                          {c.status !== 'confirmed' && (
                            <Button size="sm" variant="success" onClick={() => setStatus(c.id, 'confirmed')}>
                              <IconCheck className="w-3.5 h-3.5" />
                              Confirmar
                            </Button>
                          )}
                          {c.status !== 'cancelled' && (
                            <Button size="sm" variant="danger" onClick={() => setStatus(c.id, 'cancelled')}>
                              <IconX className="w-3.5 h-3.5" />
                              Cancelar
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <EmptyState
          title="Sin consultas"
          description="No hay citas programadas para este día."
        />
      )}
    </SidebarLayout>
  )
}
