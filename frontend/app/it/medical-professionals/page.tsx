'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Input, Button, Select, EmptyState, Modal } from '@/components/ui/components'
import {
  IconUsers,
  IconStethoscope,
  IconActivity,
  IconCheck,
  IconX,
  IconEdit,
  IconPlus,
  IconMail,
  IconHome,
  IconCalendar,
  IconDollarSign,
  IconFileText,
  IconShield,
  IconClipboard,
} from '@/components/ui/icons'

type MedicalProfessional = {
  id: number
  email: string
  full_name?: string | null
  specialty?: string | null
  license_number?: string | null
  role?: string | null
  is_active: boolean
  is_medical_professional: boolean
}

export default function MedicalProfessionalsAdminPage() {
  const router = useRouter()

  const apiBase = getApiBase()

  const [email, setEmail] = useState('')
  const [fullName, setFullName] = useState('')
  const [licenseNumber, setLicenseNumber] = useState('')
  const [specialty, setSpecialty] = useState('')
  const [registrationToken, setRegistrationToken] = useState('mock')

  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)

  const [listLoading, setListLoading] = useState(true)
  const [professionals, setProfessionals] = useState<MedicalProfessional[]>([])

  const [editingId, setEditingId] = useState<number | null>(null)
  const [editFullName, setEditFullName] = useState('')
  const [editSpecialty, setEditSpecialty] = useState('')
  const [editRole, setEditRole] = useState('specialist')

  const [showCreateModal, setShowCreateModal] = useState(false)

  const loadProfessionals = async () => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    setListLoading(true)
    try {
      const res = await fetch(`${apiBase}/admin/medical-professionals`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.status === 401) {
        localStorage.removeItem('it_token')
        router.push('/login')
        return
      }
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error listando médicos')
      }
      const data = (await res.json()) as MedicalProfessional[]
      setProfessionals(data)
    } catch (e: any) {
      setError(e?.message || 'Error listando médicos')
    } finally {
      setListLoading(false)
    }
  }

  const startEdit = (mp: MedicalProfessional) => {
    setEditingId(mp.id)
    setEditFullName(mp.full_name || '')
    setEditSpecialty(mp.specialty || '')
    setEditRole(mp.role || 'specialist')
  }

  const cancelEdit = () => {
    setEditingId(null)
    setEditFullName('')
    setEditSpecialty('')
    setEditRole('specialist')
  }

  const saveEdit = async (mp: MedicalProfessional) => {
    setError(null)
    setSuccess(null)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      const payload: Record<string, any> = {}
      if ((mp.full_name || '') !== editFullName) payload.full_name = editFullName
      if ((mp.specialty || '') !== editSpecialty) payload.specialty = editSpecialty
      if ((mp.role || '') !== editRole) payload.role = editRole

      const res = await fetch(`${apiBase}/admin/medical-professionals/${mp.id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      })

      if (res.status === 401) {
        localStorage.removeItem('it_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error actualizando médico')
      }

      setSuccess('Actualizado')
      cancelEdit()
      await loadProfessionals()
    } catch (e: any) {
      setError(e?.message || 'Error actualizando médico')
    }
  }

  useEffect(() => {
    loadProfessionals()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const logout = () => {
    localStorage.removeItem('it_token')
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    router.push('/login')
  }

  const getRoleBadge = (role: string | null) => {
    switch (role) {
      case 'specialist': return <Badge variant="success">Especialista</Badge>
      case 'medical_admin': return <Badge variant="info">Admin Médico</Badge>
      case 'reception': return <Badge variant="neutral">Recepción</Badge>
      case 'administration': return <Badge variant="warning">Administración</Badge>
      case 'it_admin': return <Badge variant="neutral">IT Admin</Badge>
      default: return <Badge variant="neutral">{role || 'N/A'}</Badge>
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers, active: true },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Prescripciones', href: '/admin/prescriptions', icon: IconFileText },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  const onCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    setSuccess(null)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    if (!email || !fullName || !licenseNumber || !specialty) {
      setError('Rellena email, nombre, nº colegiado y especialidad')
      return
    }

    setLoading(true)
    try {
      const res = await fetch(`${apiBase}/auth/register-medical-professional`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          email,
          full_name: fullName,
          license_number: licenseNumber,
          specialty,
          registration_token: registrationToken,
        }),
      })

      if (res.status === 401) {
        localStorage.removeItem('it_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error creando médico')
      }

      const data = await res.json()
      setSuccess(`Médico creado. user_id=${data?.user_id}`)
      setEmail('')
      setFullName('')
      setLicenseNumber('')
      setSpecialty('')
      setShowCreateModal(false)

      await loadProfessionals()
    } catch (e: any) {
      setError(e?.message || 'Error creando médico')
    } finally {
      setLoading(false)
    }
  }

  const toggleActive = async (mp: MedicalProfessional) => {
    setError(null)
    setSuccess(null)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      const res = await fetch(`${apiBase}/admin/medical-professionals/${mp.id}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ is_active: !mp.is_active }),
      })

      if (res.status === 401) {
        localStorage.removeItem('it_token')
        localStorage.removeItem('impersonation_token')
        localStorage.removeItem('impersonation_info')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error actualizando médico')
      }

      setSuccess('Actualizado')
      await loadProfessionals()
    } catch (e: any) {
      setError(e?.message || 'Error actualizando médico')
    }
  }

  return (
    <SidebarLayout
      title="Profesionales Médicos"
      subtitle="Gestión de personal médico"
      navItems={navItems}
      onLogout={logout}
    >
      {error && <Alert variant="error" className="mb-6">{error}</Alert>}
      {success && <Alert variant="success" className="mb-6">{success}</Alert>}

      {/* Existing Professionals */}
      <Card className="mb-6" padding={false}>
        <div className="px-6 py-4 border-b border-surface-200 flex items-center justify-between">
          <h2 className="text-base font-semibold text-surface-900 flex items-center gap-2">
            <IconStethoscope className="w-5 h-5 text-surface-400" />
            Médicos Existentes
          </h2>
          <Button size="sm" variant="primary" onClick={() => setShowCreateModal(true)}>
            <IconPlus className="w-4 h-4" />
            Crear profesional
          </Button>
        </div>
        {listLoading ? (
          <div className="flex items-center justify-center py-12">
            <div className="inline-flex items-center gap-3">
              <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
              <span className="text-sm text-surface-500">Cargando…</span>
            </div>
          </div>
        ) : professionals.length > 0 ? (
          <div className="divide-y divide-surface-100">
            {professionals.map((p) => (
              <div key={p.id} className="px-6 py-4 hover:bg-surface-50 transition-colors">
                {editingId === p.id ? (
                  <div className="space-y-3">
                    <div className="text-xs text-surface-400">{p.email}</div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <Input
                        label="Nombre"
                        value={editFullName}
                        onChange={(e) => setEditFullName(e.target.value)}
                      />
                      <Input
                        label="Especialidad"
                        value={editSpecialty}
                        onChange={(e) => setEditSpecialty(e.target.value)}
                      />
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      <Select
                        label="Rol"
                        value={editRole}
                        onChange={(e) => setEditRole(e.target.value)}
                        options={[
                          { value: 'specialist', label: 'Especialista' },
                          { value: 'medical_admin', label: 'Admin Médico' },
                          { value: 'reception', label: 'Recepción' },
                          { value: 'administration', label: 'Administración' },
                          { value: 'it_admin', label: 'IT Admin' },
                        ]}
                      />
                      <div>
                        <label className="block text-sm font-medium text-surface-700 mb-1.5">Nº colegiado</label>
                        <div className="px-3 py-2 border border-surface-300 rounded-lg text-sm text-surface-500 bg-surface-50">
                          {p.license_number || '—'}
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="primary" onClick={() => saveEdit(p)}>
                        <IconCheck className="w-3.5 h-3.5" />
                        Guardar
                      </Button>
                      <Button size="sm" variant="secondary" onClick={cancelEdit}>
                        <IconX className="w-3.5 h-3.5" />
                        Cancelar
                      </Button>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className="w-10 h-10 rounded-full bg-brand-50 flex items-center justify-center">
                        <IconStethoscope className="w-5 h-5 text-brand-600" />
                      </div>
                      <div>
                        <div className="text-sm font-medium text-surface-900">{p.full_name || p.email}</div>
                        <div className="flex items-center gap-2 text-xs text-surface-500">
                          <span>{p.specialty || '—'}</span>
                          {p.license_number && <span>· {p.license_number}</span>}
                        </div>
                        <div className="flex items-center gap-2 mt-1">
                          {getRoleBadge(p.role ?? null)}
                          <Badge variant={p.is_active ? 'success' : 'danger'}>
                            {p.is_active ? 'Activo' : 'Inactivo'}
                          </Badge>
                        </div>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button size="sm" variant="secondary" onClick={() => startEdit(p)}>
                        <IconEdit className="w-3.5 h-3.5" />
                        Editar
                      </Button>
                      <Button
                        size="sm"
                        variant={p.is_active ? 'danger' : 'success'}
                        onClick={() => toggleActive(p)}
                      >
                        {p.is_active ? 'Desactivar' : 'Activar'}
                      </Button>
                    </div>
                  </div>
                )}
              </div>
            ))}
          </div>
        ) : (
          <EmptyState title="Sin profesionales" description="No hay médicos registrados todavía." />
        )}
      </Card>

      {/* Create Modal */}
      <Modal open={showCreateModal} onClose={() => setShowCreateModal(false)} title="Crear Nuevo Profesional">
        <form onSubmit={onCreate} className="space-y-4">
          <Input
            label="Email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="medico@clinica.es"
          />
          <Input
            label="Nombre y apellidos"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            placeholder="Dr. Juan García López"
          />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              label="Nº colegiado"
              value={licenseNumber}
              onChange={(e) => setLicenseNumber(e.target.value)}
              placeholder="M-12345"
            />
            <Input
              label="Especialidad"
              value={specialty}
              onChange={(e) => setSpecialty(e.target.value)}
              placeholder="Medicina General"
            />
          </div>
          <Input
            label="Registration token"
            value={registrationToken}
            onChange={(e) => setRegistrationToken(e.target.value)}
          />
          <div className="flex items-center gap-3 pt-2">
            <Button type="submit" disabled={loading} className="flex-1">
              <IconPlus className="w-4 h-4" />
              {loading ? 'Creando…' : 'Crear profesional'}
            </Button>
            <Button type="button" variant="secondary" onClick={() => setShowCreateModal(false)}>
              Cancelar
            </Button>
          </div>
          <p className="text-xs text-surface-400">
            Al crear el profesional, el backend genera una contraseña temporal y la envía por email.
          </p>
        </form>
      </Modal>
    </SidebarLayout>
  )
}
