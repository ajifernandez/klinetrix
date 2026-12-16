'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getIntlLocale, getToken } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Input, Button, EmptyState } from '@/components/ui/components'
import {
  IconUsers,
  IconSearch,
  IconMail,
  IconPhone,
  IconClipboard,
  IconHome,
  IconCalendar,
  IconArrowRight,
  IconActivity,
} from '@/components/ui/icons'

type ClinicalRecord = {
  id: number
  patient_id: number
  chief_complaint?: string | null
  background?: string | null
  assessment?: string | null
  plan?: string | null
  allergies?: string | null
  medications?: string | null
  created_at: string
}

type Patient = {
  id: number
  full_name?: string | null
  email: string
  phone?: string | null
  phone_secondary?: string | null
  created_at: string
  latest_record?: ClinicalRecord | null
  records_count: number
  latest_record_date?: string | null
}

export default function DoctorPatientsPage() {
  useI18n()
  const router = useRouter()

  const apiBase = getApiBase()

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [items, setItems] = useState<Patient[]>([])
  const [q, setQ] = useState('')
  const [hasSearched, setHasSearched] = useState(false)

  const load = async () => {
    setError(null)
    setLoading(true)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      const res = await fetch(`${apiBase}/doctor/patients`, {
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
        throw new Error(detail || 'Error cargando pacientes')
      }

      const data = (await res.json()) as Patient[]
      setItems(data)
    } catch (e: any) {
      setError(e?.message || 'Error cargando pacientes')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    // No cargar pacientes automáticamente, esperar a que el médico busque
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const logout = () => {
    localStorage.removeItem('doctor_token')
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    router.push('/login')
  }

  const handleSearch = async (searchQuery: string) => {
    setQ(searchQuery)
    
    if (!searchQuery.trim()) {
      setItems([])
      setHasSearched(false)
      return
    }

    setError(null)
    setLoading(true)
    setHasSearched(true)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      const res = await fetch(`${apiBase}/doctor/patients`, {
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
        throw new Error(detail || 'Error cargando pacientes')
      }

      const data = (await res.json()) as Patient[]
      
      const filtered = data.filter((p) => {
        const s = searchQuery.trim().toLowerCase()
        return (
          (p.full_name || '').toLowerCase().includes(s) ||
          p.email.toLowerCase().includes(s) ||
          (p.phone || '').toLowerCase().includes(s) ||
          (p.phone_secondary || '').toLowerCase().includes(s)
        )
      })
      
      setItems(filtered)
    } catch (e: any) {
      setError(e?.message || 'Error cargando pacientes')
    } finally {
      setLoading(false)
    }
  }

  const filtered = items

  const navItems = [
    { label: 'Dashboard', href: '/doctor', icon: IconHome },
    { label: 'Agenda', href: '/doctor/agenda', icon: IconCalendar },
    { label: 'Pacientes', href: '/doctor/patients', icon: IconUsers, active: true },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
  ]

  return (
    <SidebarLayout
      title="Pacientes"
      subtitle="Búsqueda de pacientes"
      navItems={navItems}
      onLogout={logout}
      rightActions={
        <Link href="/doctor" className="flex items-center gap-1.5 text-sm text-surface-600 hover:text-surface-900 transition-colors">
          <IconActivity className="w-4 h-4" />
          Dashboard
        </Link>
      }
    >
      {error && (
        <Alert variant="error" className="mb-6">{error}</Alert>
      )}

      <Card className="mb-6">
        <div className="mb-4">
          <h2 className="text-base font-semibold text-surface-900 flex items-center gap-2">
            <IconSearch className="w-5 h-5 text-surface-500 dark:text-surface-400" />
            Buscar Pacientes
          </h2>
          <p className="text-sm text-surface-500 mt-1">
            Por privacidad, los pacientes solo se mostrarán cuando realices una búsqueda.
          </p>
        </div>
        <div className="flex flex-col md:flex-row gap-3">
          <div className="flex-1">
            <Input
              data-testid="doctor-patient-search"
              value={q}
              onChange={(e) => handleSearch(e.target.value)}
              placeholder="Nombre, email o teléfono del paciente..."
            />
          </div>
          {hasSearched && (
            <div className="flex items-center">
              <Badge variant="neutral">{filtered.length} pacientes</Badge>
            </div>
          )}
        </div>
      </Card>

      {!hasSearched ? (
        <EmptyState
          title="Búsqueda de Pacientes"
          description="Escribe el nombre o email del paciente en el campo de búsqueda para ver los resultados. Por seguridad, no mostramos la lista completa."
        />
      ) : loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="inline-flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
            <span className="text-sm text-surface-500">Buscando pacientes...</span>
          </div>
        </div>
      ) : filtered.length > 0 ? (
        <Card padding={false}>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead>
                <tr className="border-b border-surface-200 bg-surface-50">
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Paciente</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Contacto</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Notas</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Última nota</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Acción</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {filtered.map((p) => (
                  <tr key={p.id} className="hover:bg-surface-50 transition-colors align-top">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-brand-50 flex items-center justify-center">
                          <IconUsers className="w-4 h-4 text-brand-600" />
                        </div>
                        <div>
                          <div className="text-sm font-medium text-surface-900">{p.full_name || '—'}</div>
                          <div className="text-xs text-surface-500 dark:text-surface-400">ID: {p.id}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex flex-col gap-1">
                        <div className="flex items-center gap-1.5 text-sm text-surface-600">
                          <IconMail className="w-3.5 h-3.5 text-surface-500 dark:text-surface-400" />
                          {p.email}
                        </div>
                        <div className="flex items-center gap-1.5 text-xs text-surface-500 dark:text-surface-400">
                          <IconPhone className="w-3 h-3" />
                          {p.phone || '—'}
                        </div>
                        {p.phone_secondary && <div className="pl-5 text-xs text-surface-500 dark:text-surface-400">Secundario: {p.phone_secondary}</div>}
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <Badge variant="neutral">{p.records_count}</Badge>
                    </td>
                    <td className="px-6 py-4 max-w-xs">
                      {p.latest_record ? (
                        <div className="text-xs text-surface-600">
                          <div className="font-medium text-surface-700">{p.latest_record.chief_complaint || '—'}</div>
                          {p.latest_record.background && (
                            <div className="text-surface-500 dark:text-surface-400 truncate">{p.latest_record.background}</div>
                          )}
                          {p.latest_record.plan && (
                            <div className="mt-1 text-surface-500">{p.latest_record.plan}</div>
                          )}
                          <div className="text-surface-500 dark:text-surface-400 mt-1">
                            {p.latest_record_date ? new Date(p.latest_record_date).toLocaleDateString(getIntlLocale()) : ''}
                          </div>
                        </div>
                      ) : (
                        <span className="text-xs text-surface-500 dark:text-surface-400">Sin historia</span>
                      )}
                    </td>
                    <td className="px-6 py-4">
                      <Link href={`/doctor/patients/${p.id}`}>
                        <Button size="sm" variant="secondary">
                          <IconArrowRight className="w-3.5 h-3.5" />
                          Ver
                        </Button>
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <EmptyState
          title="No se encontraron pacientes"
          description="Intenta con otros términos de búsqueda."
        />
      )}
    </SidebarLayout>
  )
}
