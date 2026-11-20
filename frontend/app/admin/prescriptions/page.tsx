'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Card, Badge, Button, Input, EmptyState } from '@/components/ui/components'
import {
  IconFileText,
  IconHome,
  IconUsers,
  IconCalendar,
  IconDollarSign,
  IconShield,
  IconActivity,
  IconClipboard,
  IconSearch,
  IconEye,
  IconX,
} from '@/components/ui/icons'

type PrescriptionItem = {
  id: number
  medication_name: string
  dosage: string
  frequency: string
  duration: string
  route: string
  instructions: string
}

type Prescription = {
  id: number
  patient_id: number
  doctor_id: number
  diagnosis: string
  notes: string
  prescription_date: string
  status: string
  items: PrescriptionItem[]
  created_at: string
  patient?: {
    full_name: string
  }
  doctor?: {
    full_name: string
  }
}

export default function AdminPrescriptionsPage() {
  const router = useRouter()
  const apiBase = getApiBase()
  const [prescriptions, setPrescriptions] = useState<Prescription[]>([])
  const [loading, setLoading] = useState(true)
  const [search, setSearch] = useState('')
  const [selectedPrescription, setSelectedPrescription] = useState<Prescription | null>(null)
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
    loadPrescriptions()
  }, [router])

  const loadPrescriptions = async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/prescriptions?limit=200`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setPrescriptions(data)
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

  const filteredPrescriptions = prescriptions.filter((p) => {
    return (
      !search ||
      (p.patient?.full_name?.toLowerCase().includes(search.toLowerCase()) ?? false) ||
      (p.doctor?.full_name?.toLowerCase().includes(search.toLowerCase()) ?? false) ||
      (p.diagnosis?.toLowerCase().includes(search.toLowerCase()) ?? false) ||
      p.items.some((item) =>
        item.medication_name.toLowerCase().includes(search.toLowerCase())
      )
    )
  })

  const statusBadge = (status: string) => {
    switch (status) {
      case 'active':
        return <Badge variant="success">Activa</Badge>
      case 'cancelled':
        return <Badge variant="danger">Cancelada</Badge>
      default:
        return <Badge variant="secondary">{status}</Badge>
    }
  }

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Prescripciones"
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
            placeholder="Buscar por paciente, doctor, diagnóstico o medicamento..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="pl-10"
          />
        </div>
      </div>

      {/* Prescriptions list */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-brand-600 border-t-transparent"></div>
        </div>
      ) : filteredPrescriptions.length === 0 ? (
        <EmptyState
          icon={<IconFileText className="w-12 h-12 text-surface-300" />}
          title="No hay prescripciones"
          description="No se encontraron prescripciones con los filtros aplicados."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredPrescriptions.map((rx) => (
            <Card key={rx.id} className="hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <div className="flex items-center gap-2 mb-1">
                    <h3 className="font-semibold text-surface-900">
                      {rx.patient?.full_name || 'Paciente desconocido'}
                    </h3>
                    {statusBadge(rx.status)}
                  </div>
                  <p className="text-sm text-surface-500">
                    Dr/a. {rx.doctor?.full_name || 'Desconocido'} ·{' '}
                    {new Date(rx.prescription_date).toLocaleDateString('es-ES')}
                  </p>
                </div>
                <button
                  onClick={() => setSelectedPrescription(rx)}
                  className="p-1.5 rounded-md text-surface-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                  title="Ver detalle"
                >
                  <IconEye className="w-4 h-4" />
                </button>
              </div>

              {rx.diagnosis && (
                <p className="text-sm text-surface-600 mb-2">
                  <span className="font-medium">Diagnóstico:</span> {rx.diagnosis}
                </p>
              )}

              <div className="space-y-1">
                {rx.items.map((item) => (
                  <div key={item.id} className="text-sm bg-surface-50 rounded-lg px-3 py-2">
                    <span className="font-medium text-surface-900">{item.medication_name}</span>
                    <span className="text-surface-500 ml-2">
                      {item.dosage} · {item.frequency}
                    </span>
                    {item.duration && (
                      <span className="text-surface-400 ml-1">· {item.duration}</span>
                    )}
                  </div>
                ))}
              </div>
            </Card>
          ))}
        </div>
      )}

      {/* Detail modal */}
      {selectedPrescription && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card className="w-full max-w-lg max-h-[80vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h2 className="text-lg font-semibold text-surface-900">Detalle de prescripción</h2>
              <button
                onClick={() => setSelectedPrescription(null)}
                className="p-1 rounded-md text-surface-400 hover:text-surface-600"
              >
                <IconX className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <p className="text-sm text-surface-500">Paciente</p>
                <p className="font-medium text-surface-900">
                  {selectedPrescription.patient?.full_name || 'Desconocido'}
                </p>
              </div>
              <div>
                <p className="text-sm text-surface-500">Médico</p>
                <p className="font-medium text-surface-900">
                  {selectedPrescription.doctor?.full_name || 'Desconocido'}
                </p>
              </div>
              <div>
                <p className="text-sm text-surface-500">Fecha</p>
                <p className="font-medium text-surface-900">
                  {new Date(selectedPrescription.prescription_date).toLocaleDateString('es-ES')}
                </p>
              </div>
              {selectedPrescription.diagnosis && (
                <div>
                  <p className="text-sm text-surface-500">Diagnóstico</p>
                  <p className="font-medium text-surface-900">{selectedPrescription.diagnosis}</p>
                </div>
              )}
              {selectedPrescription.notes && (
                <div>
                  <p className="text-sm text-surface-500">Notas</p>
                  <p className="text-surface-700">{selectedPrescription.notes}</p>
                </div>
              )}
              <div>
                <p className="text-sm text-surface-500 mb-2">Medicamentos</p>
                <div className="space-y-2">
                  {selectedPrescription.items.map((item) => (
                    <div key={item.id} className="bg-surface-50 rounded-lg p-3">
                      <p className="font-medium text-surface-900">{item.medication_name}</p>
                      <p className="text-sm text-surface-600">
                        {item.dosage} · {item.frequency}
                        {item.duration && ` · ${item.duration}`}
                      </p>
                      {item.route && <p className="text-sm text-surface-500">Vía: {item.route}</p>}
                      {item.instructions && (
                        <p className="text-sm text-surface-500">Instrucciones: {item.instructions}</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}
    </SidebarLayout>
  )
}
