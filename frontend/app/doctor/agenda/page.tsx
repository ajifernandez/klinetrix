'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Button, EmptyState } from '@/components/ui/components'
import {
  IconCalendar,
  IconClock,
  IconUsers,
  IconStethoscope,
  IconVideo,
  IconPhone,
  IconBuilding,
  IconHome,
  IconClipboard,
  IconArrowLeft,
  IconPlus,
} from '@/components/ui/icons'

type Patient = {
  id: number
  full_name: string
  email: string
  phone?: string | null
}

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
  jitsi_room_url?: string | null
  patient: Patient
}

export default function DoctorAgendaPage() {
  const router = useRouter()

  const apiBase = getApiBase()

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
      const res = await fetch(`${apiBase}/consultations/me`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      if (res.status === 401) {
        localStorage.removeItem('doctor_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error cargando agenda')
      }

      setItems((await res.json()) as Consultation[])
    } catch (e: any) {
      setError(e?.message || 'Error cargando agenda')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const logout = () => {
    localStorage.removeItem('doctor_token')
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
      case 'waiting': return <Badge variant="neutral">En sala de espera</Badge>
      default: return <Badge variant="neutral">{status}</Badge>
    }
  }

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'video': return <IconVideo className="w-4 h-4 text-brand-600" />
      case 'phone': return <IconPhone className="w-4 h-4 text-warning-600" />
      case 'in_person': return <IconBuilding className="w-4 h-4 text-success-600" />
      default: return <IconCalendar className="w-4 h-4 text-surface-400" />
    }
  }

  const getTypeLabel = (type: string) => {
    switch (type) {
      case 'video': return 'Video'
      case 'phone': return 'Teléfono'
      case 'in_person': return 'Presencial'
      default: return type
    }
  }

  const formatTime = (iso: string) => {
    const d = new Date(iso)
    if (Number.isNaN(d.getTime())) return iso
    return d.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  const formatDate = (iso: string) => {
    const d = new Date(iso)
    if (Number.isNaN(d.getTime())) return iso
    return d.toLocaleDateString('es-ES', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
  }

  // Group consultations by date
  const grouped = items.reduce((acc, c) => {
    const dateKey = c.scheduled_at.split('T')[0]
    if (!acc[dateKey]) acc[dateKey] = []
    acc[dateKey].push(c)
    return acc
  }, {} as Record<string, Consultation[]>)

  const sortedDates = Object.keys(grouped).sort()

  const navItems = [
    { label: 'Dashboard', href: '/doctor', icon: IconHome },
    { label: 'Agenda', href: '/doctor/agenda', icon: IconCalendar, active: true },
    { label: 'Pacientes', href: '/doctor/patients', icon: IconUsers },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
  ]

  return (
    <SidebarLayout
      title="Agenda"
      subtitle="Tus citas programadas"
      navItems={navItems}
      onLogout={logout}
      rightActions={
        <div className="flex items-center gap-3">
          <Link href="/doctor/new-consultation">
            <Button size="sm" variant="primary">
              <IconPlus className="w-4 h-4" />
              Nueva cita
            </Button>
          </Link>
          <Link href="/doctor" className="flex items-center gap-1.5 text-sm text-surface-600 hover:text-surface-900 transition-colors">
            <IconArrowLeft className="w-4 h-4" />
            Dashboard
          </Link>
        </div>
      }
    >
      {error && (
        <Alert variant="error" className="mb-6">{error}</Alert>
      )}

      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="inline-flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
            <span className="text-sm text-surface-500">Cargando agenda…</span>
          </div>
        </div>
      ) : items.length > 0 ? (
        <div className="space-y-6">
          {sortedDates.map((dateKey) => (
            <div key={dateKey}>
              <h3 className="text-sm font-semibold text-surface-500 uppercase tracking-wider mb-3">
                {dateKey === new Date().toISOString().split('T')[0] ? 'Hoy' : formatDate(dateKey + 'T12:00:00')}
              </h3>
              <Card padding={false}>
                <div className="divide-y divide-surface-100">
                  {grouped[dateKey]
                    .sort((a, b) => a.scheduled_at.localeCompare(b.scheduled_at))
                    .map((c) => (
                      <div key={c.id} className="px-6 py-4 flex flex-col md:flex-row md:items-center md:justify-between gap-3 hover:bg-surface-50 transition-colors">
                        <div className="flex items-center gap-4">
                          <div className="flex flex-col items-center min-w-[60px]">
                            <IconClock className="w-4 h-4 text-surface-400 mb-1" />
                            <span className="text-lg font-semibold text-surface-900">{formatTime(c.scheduled_at)}</span>
                            <span className="text-xs text-surface-400">{c.duration_minutes}min</span>
                          </div>

                          <div className="flex items-center gap-3">
                            <div className="w-10 h-10 rounded-full bg-brand-50 flex items-center justify-center">
                              <IconUsers className="w-5 h-5 text-brand-600" />
                            </div>
                            <div>
                              <div className="text-sm font-medium text-surface-900">
                                {c.patient?.full_name || 'Paciente'}
                              </div>
                              <div className="text-xs text-surface-400">
                                {c.patient?.email}
                                {c.patient?.phone ? ` · ${c.patient.phone}` : ''}
                              </div>
                            </div>
                          </div>

                          <div className="hidden lg:block">
                            <div className="flex items-center gap-2 text-xs text-surface-500">
                              <IconStethoscope className="w-3.5 h-3.5" />
                              {c.specialty}
                            </div>
                            {c.reason_for_visit && (
                              <div className="text-xs text-surface-400 mt-0.5">{c.reason_for_visit}</div>
                            )}
                          </div>
                        </div>

                        <div className="flex items-center gap-3 ml-13 md:ml-0">
                          <div className="flex items-center gap-1.5">
                            <div className="w-7 h-7 rounded-full bg-surface-100 flex items-center justify-center">
                              {getTypeIcon(c.consultation_type)}
                            </div>
                            <span className="text-xs text-surface-500 hidden md:inline">{getTypeLabel(c.consultation_type)}</span>
                          </div>

                          {getStatusBadge(c.status)}

                          {c.consultation_type === 'video' && c.jitsi_room_url && (c.status === 'confirmed' || c.status === 'scheduled') ? (
                            <a
                              href={c.jitsi_room_url}
                              target="_blank"
                              rel="noreferrer"
                            >
                              <Button size="sm" variant="primary">
                                <IconVideo className="w-3.5 h-3.5" />
                                Entrar a sala
                              </Button>
                            </a>
                          ) : c.consultation_type === 'video' && !c.jitsi_room_url ? (
                            <span className="text-xs text-surface-400 italic">Sin sala</span>
                          ) : null}
                        </div>
                      </div>
                    ))}
                </div>
              </Card>
            </div>
          ))}
        </div>
      ) : (
        <EmptyState
          title="Sin citas programadas"
          description="No tienes consultas agendadas. Crea una nueva cita o espera a que un paciente reserve."
        />
      )}
    </SidebarLayout>
  )
}
