'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Input, Button, EmptyState } from '@/components/ui/components'
import {
  IconUsers,
  IconSearch,
  IconMail,
  IconPhone,
  IconArrowLeft,
  IconHome,
  IconCalendar,
  IconDollarSign,
  IconFileText,
  IconShield,
  IconClipboard,
  IconActivity,
} from '@/components/ui/icons'

type Patient = {
  id: number
  full_name?: string | null
  email: string
  phone?: string | null
}

export default function AdminPatientsPage() {
  const router = useRouter()

  const apiBase = getApiBase()

  const [q, setQ] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [patients, setPatients] = useState<Patient[]>([])

  const load = async () => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    setLoading(true)
    setError(null)
    try {
      const url = new URL(`${apiBase}/admin/patients`, window.location.origin)
      if (q.trim()) url.searchParams.set('q', q.trim())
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
        throw new Error(detail || 'Error cargando pacientes')
      }
      setPatients((await res.json()) as Patient[])
    } catch (e: any) {
      setError(e?.message || 'Error cargando pacientes')
    } finally {
      setLoading(false)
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

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers, active: true },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Prescripciones', href: '/admin/prescriptions', icon: IconFileText },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  return (
    <SidebarLayout
      title="Pacientes"
      subtitle="Gestión de pacientes"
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
        <div className="flex flex-col md:flex-row gap-3">
          <div className="flex-1">
            <Input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Buscar por nombre o email..."
            />
          </div>
          <div className="md:pt-0">
            <Button onClick={load} disabled={loading}>
              <IconSearch className="w-4 h-4" />
              Buscar
            </Button>
          </div>
        </div>
      </Card>

      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="inline-flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
            <span className="text-sm text-surface-500">Cargando pacientes…</span>
          </div>
        </div>
      ) : patients.length > 0 ? (
        <Card padding={false}>
          <div className="overflow-x-auto">
            <table className="min-w-full">
              <thead>
                <tr className="border-b border-surface-200 bg-surface-50">
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Nombre</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Email</th>
                  <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">Teléfono</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-surface-100">
                {patients.map((p) => (
                  <tr key={p.id} className="hover:bg-surface-50 transition-colors">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-brand-50 flex items-center justify-center">
                          <IconUsers className="w-4 h-4 text-brand-600" />
                        </div>
                        <div>
                          <div className="text-sm font-medium text-surface-900">{p.full_name || '—'}</div>
                          <div className="text-xs text-surface-400">ID: {p.id}</div>
                        </div>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2 text-sm text-surface-600">
                        <IconMail className="w-3.5 h-3.5 text-surface-400" />
                        {p.email}
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2 text-sm text-surface-600">
                        <IconPhone className="w-3.5 h-3.5 text-surface-400" />
                        {p.phone || '—'}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : (
        <EmptyState
          title="Sin pacientes"
          description="No se encontraron pacientes con los criterios de búsqueda."
        />
      )}
    </SidebarLayout>
  )
}
