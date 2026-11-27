'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, Alert, Button, Input, Textarea, EmptyState } from '@/components/ui/components'
import {
  IconFileText,
  IconCalendar,
  IconUsers,
  IconHome,
  IconClipboard,
  IconPlus,
  IconTrash,
  IconCopy,
  IconArrowLeft,
  IconCheck,
  IconX,
} from '@/components/ui/icons'
import { confirmDialog } from '@/components/ui/confirm'

type ClinicalTemplate = {
  id: number
  name: string
  description?: string | null
  specialty?: string | null
  chief_complaint?: string | null
  background?: string | null
  assessment?: string | null
  plan?: string | null
  allergies?: string | null
  medications?: string | null
}

export default function DoctorTemplatesPage() {
  const router = useRouter()

  const apiBase = getApiBase()

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [success, setSuccess] = useState<string | null>(null)
  const [templates, setTemplates] = useState<ClinicalTemplate[]>([])
  const [showCreateForm, setShowCreateForm] = useState(false)
  const [createForm, setCreateForm] = useState({
    name: '',
    description: '',
    specialty: '',
    chief_complaint: '',
    background: '',
    assessment: '',
    plan: '',
    allergies: '',
    medications: '',
  })
  const [editingId, setEditingId] = useState<number | null>(null)
  const [editForm, setEditForm] = useState({
    name: '',
    description: '',
    specialty: '',
    chief_complaint: '',
    background: '',
    assessment: '',
    plan: '',
    allergies: '',
    medications: '',
  })
  const [saving, setSaving] = useState(false)
  const [doctorSpecialty, setDoctorSpecialty] = useState<string | null>(null)
  const [specialtyFilter, setSpecialtyFilter] = useState<string>('')
  const [allSpecialties, setAllSpecialties] = useState<string[]>([])

  const loadTemplates = async () => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }
    setLoading(true)
    try {
      const res = await fetch(`${apiBase}/templates`, {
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
        throw new Error(detail || 'Error cargando plantillas')
      }
      const data = (await res.json()) as ClinicalTemplate[]
      setTemplates(data)
      // Extract unique specialties for filter
      const seen = new Set<string>()
      const specs: string[] = []
      data.forEach((t) => {
        if (t.specialty && !seen.has(t.specialty)) {
          seen.add(t.specialty)
          specs.push(t.specialty)
        }
      })
      specs.sort()
      setAllSpecialties(specs)
    } catch (e: any) {
      setError(e?.message || 'Error cargando plantillas')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTemplates()
    // Load doctor's specialty to pre-select
    const token = getToken()
    if (token) {
      fetch(`${apiBase}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
        .then(r => r.ok ? r.json() : null)
        .then(data => {
          if (data?.specialty) {
            setDoctorSpecialty(data.specialty)
          }
        })
        .catch(() => {})
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const handleCreate = async () => {
    if (!createForm.name.trim()) {
      setError('El nombre de la plantilla es obligatorio')
      return
    }
    setSaving(true)
    setError(null)
    setSuccess(null)
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }
    try {
      const payload = Object.fromEntries(
        Object.entries({ ...createForm, specialty: createForm.specialty || doctorSpecialty || '' }).filter(([_, v]) => v && typeof v === 'string' ? v.trim() !== '' : true)
      )
      const res = await fetch(`${apiBase}/templates`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      })
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error creando plantilla')
      }
      setSuccess('Plantilla creada correctamente')
      await loadTemplates()
      setShowCreateForm(false)
      setCreateForm({
        name: '',
        description: '',
        specialty: '',
        chief_complaint: '',
        background: '',
        assessment: '',
        plan: '',
        allergies: '',
        medications: '',
      })
    } catch (e: any) {
      setError(e?.message || 'Error creando plantilla')
    } finally {
      setSaving(false)
    }
  }

  const handleEdit = (t: ClinicalTemplate) => {
    setEditingId(t.id)
    setEditForm({
      name: t.name,
      description: t.description || '',
      specialty: t.specialty || '',
      chief_complaint: t.chief_complaint || '',
      background: t.background || '',
      assessment: t.assessment || '',
      plan: t.plan || '',
      allergies: t.allergies || '',
      medications: t.medications || '',
    })
    setShowCreateForm(false)
    setError(null)
    setSuccess(null)
  }

  const handleUpdate = async () => {
    if (!editForm.name.trim()) {
      setError('El nombre de la plantilla es obligatorio')
      return
    }
    setSaving(true)
    setError(null)
    setSuccess(null)
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }
    try {
      const payload = Object.fromEntries(
        Object.entries(editForm).filter(([_, v]) => v.trim() !== '')
      )
      const res = await fetch(`${apiBase}/templates/${editingId}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      })
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error actualizando plantilla')
      }
      setSuccess('Plantilla actualizada correctamente')
      await loadTemplates()
      setEditingId(null)
      setEditForm({
        name: '',
        description: '',
        specialty: '',
        chief_complaint: '',
        background: '',
        assessment: '',
        plan: '',
        allergies: '',
        medications: '',
      })
    } catch (e: any) {
      setError(e?.message || 'Error actualizando plantilla')
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (templateId: number, templateName: string) => {
    if (!(await confirmDialog(`¿Seguro que quieres eliminar la plantilla "${templateName}"?`))) return
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }
    try {
      const res = await fetch(`${apiBase}/templates/${templateId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error eliminando plantilla')
      }
      setSuccess('Plantilla eliminada correctamente')
      await loadTemplates()
    } catch (e: any) {
      setError(e?.message || 'Error eliminando plantilla')
    }
  }

  const logout = () => {
    localStorage.removeItem('doctor_token')
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    router.push('/login')
  }

  const templateFields = [
    { key: 'chief_complaint', label: 'Motivo de consulta', icon: IconFileText },
    { key: 'background', label: 'Antecedentes', icon: IconFileText },
    { key: 'assessment', label: 'Valoración', icon: IconFileText },
    { key: 'plan', label: 'Plan', icon: IconFileText },
    { key: 'allergies', label: 'Alergias', icon: IconFileText },
    { key: 'medications', label: 'Medicación', icon: IconFileText },
  ]

  const filledFieldsCount = (t: ClinicalTemplate) =>
    templateFields.filter(f => {
      const val = t[f.key as keyof ClinicalTemplate]
      return typeof val === 'string' && val.trim().length > 0
    }).length

  // Filter templates by specialty
  const filteredTemplates = specialtyFilter
    ? templates.filter(t => t.specialty === specialtyFilter)
    : templates

  const navItems = [
    { label: 'Dashboard', href: '/doctor', icon: IconHome },
    { label: 'Agenda', href: '/doctor/agenda', icon: IconCalendar },
    { label: 'Pacientes', href: '/doctor/patients', icon: IconUsers },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard, active: true },
  ]

  return (
    <SidebarLayout
      title="Plantillas clínicas"
      subtitle="Gestiona tus plantillas para notas médicas"
      navItems={navItems}
      onLogout={logout}
      rightActions={
        <div className="flex items-center gap-3">
          <Link href="/doctor" className="flex items-center gap-1.5 text-sm text-surface-600 hover:text-surface-900 transition-colors">
            <IconArrowLeft className="w-4 h-4" />
            Dashboard
          </Link>
        </div>
      }
    >
      {error && (
        <Alert variant="error" className="mb-4">{error}</Alert>
      )}
      {success && (
        <Alert variant="success" className="mb-4">{success}</Alert>
      )}

      {/* Create form toggle */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-lg font-semibold text-surface-900">
            Mis plantillas
          </h2>
          <p className="text-sm text-surface-500 mt-0.5">
            {templates.length} plantilla{templates.length !== 1 ? 's' : ''} disponible
            {templates.length !== 1 ? 's' : ''}
          </p>
        </div>
        <Button
          variant={showCreateForm ? 'secondary' : 'primary'}
          size="sm"
          onClick={() => {
            setShowCreateForm(!showCreateForm)
            setError(null)
            setSuccess(null)
          }}
        >
          {showCreateForm ? (
            <>
              <IconX className="w-4 h-4" />
              Cancelar
            </>
          ) : (
            <>
              <IconPlus className="w-4 h-4" />
              Nueva plantilla
            </>
          )}
        </Button>
      </div>

      {/* Create form */}
      {showCreateForm && (
        <Card className="mb-6">
          <div className="flex items-center gap-2 mb-4">
            <IconPlus className="w-5 h-5 text-brand-600" />
            <h3 className="font-semibold text-surface-900">Nueva plantilla</h3>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">
                Nombre <span className="text-danger-500">*</span>
              </label>
              <Input
                placeholder="Ej: Consulta general, Control de diabetes..."
                value={createForm.name}
                onChange={(e) => setCreateForm({ ...createForm, name: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Especialidad
                </label>
                <select
                  className="w-full px-3 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  value={createForm.specialty}
                  onChange={(e) => setCreateForm({ ...createForm, specialty: e.target.value })}
                >
                  <option value="">Sin especialidad (visible para todos)</option>
                  {allSpecialties.map(s => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                  {doctorSpecialty && !allSpecialties.includes(doctorSpecialty) && (
                    <option value={doctorSpecialty}>{doctorSpecialty}</option>
                  )}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Descripción
                </label>
                <Input
                  placeholder="Breve descripción de la plantilla (opcional)"
                  value={createForm.description}
                  onChange={(e) => setCreateForm({ ...createForm, description: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Motivo de consulta
                </label>
                <Textarea
                  placeholder="Motivo de consulta predeterminado..."
                  value={createForm.chief_complaint}
                  onChange={(e) => setCreateForm({ ...createForm, chief_complaint: e.target.value })}
                  rows={2}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Antecedentes
                </label>
                <Textarea
                  placeholder="Antecedentes clínicos predeterminados..."
                  value={createForm.background}
                  onChange={(e) => setCreateForm({ ...createForm, background: e.target.value })}
                  rows={2}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Valoración
                </label>
                <Textarea
                  placeholder="Valoración clínica predeterminada..."
                  value={createForm.assessment}
                  onChange={(e) => setCreateForm({ ...createForm, assessment: e.target.value })}
                  rows={2}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Plan
                </label>
                <Textarea
                  placeholder="Plan de tratamiento predeterminado..."
                  value={createForm.plan}
                  onChange={(e) => setCreateForm({ ...createForm, plan: e.target.value })}
                  rows={2}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Alergias
                </label>
                <Input
                  placeholder="Alergias predeterminadas..."
                  value={createForm.allergies}
                  onChange={(e) => setCreateForm({ ...createForm, allergies: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Medicación
                </label>
                <Input
                  placeholder="Medicación predeterminada..."
                  value={createForm.medications}
                  onChange={(e) => setCreateForm({ ...createForm, medications: e.target.value })}
                />
              </div>
            </div>
            <div className="flex items-center gap-3 pt-2">
              <Button
                variant="primary"
                size="sm"
                onClick={handleCreate}
                disabled={saving || !createForm.name.trim()}
              >
                {saving ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent mr-2"></div>
                    Guardando...
                  </>
                ) : (
                  <>
                    <IconCheck className="w-4 h-4" />
                    Guardar plantilla
                  </>
                )}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setShowCreateForm(false)
                  setCreateForm({
                    name: '',
                    description: '',
                    specialty: '',
                    chief_complaint: '',
                    background: '',
                    assessment: '',
                    plan: '',
                    allergies: '',
                    medications: '',
                  })
                }}
              >
                Cancelar
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Edit form */}
      {editingId !== null && (
        <Card className="mb-6">
          <div className="flex items-center gap-2 mb-4">
            <IconCopy className="w-5 h-5 text-brand-600" />
            <h3 className="font-semibold text-surface-900">Editar plantilla</h3>
          </div>
          <div className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">
                Nombre <span className="text-danger-500">*</span>
              </label>
              <Input
                placeholder="Nombre de la plantilla"
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Especialidad
                </label>
                <select
                  className="w-full px-3 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  value={editForm.specialty}
                  onChange={(e) => setEditForm({ ...editForm, specialty: e.target.value })}
                >
                  <option value="">Sin especialidad (visible para todos)</option>
                  {allSpecialties.map(s => (
                    <option key={s} value={s}>{s}</option>
                  ))}
                  {doctorSpecialty && !allSpecialties.includes(doctorSpecialty) && (
                    <option value={doctorSpecialty}>{doctorSpecialty}</option>
                  )}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Descripción
                </label>
                <Input
                  placeholder="Breve descripción de la plantilla (opcional)"
                  value={editForm.description}
                  onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Motivo de consulta
                </label>
                <Textarea
                  placeholder="Motivo de consulta predeterminado..."
                  value={editForm.chief_complaint}
                  onChange={(e) => setEditForm({ ...editForm, chief_complaint: e.target.value })}
                  rows={2}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Antecedentes
                </label>
                <Textarea
                  placeholder="Antecedentes clínicos predeterminados..."
                  value={editForm.background}
                  onChange={(e) => setEditForm({ ...editForm, background: e.target.value })}
                  rows={2}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Valoración
                </label>
                <Textarea
                  placeholder="Valoración clínica predeterminada..."
                  value={editForm.assessment}
                  onChange={(e) => setEditForm({ ...editForm, assessment: e.target.value })}
                  rows={2}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Plan
                </label>
                <Textarea
                  placeholder="Plan de tratamiento predeterminado..."
                  value={editForm.plan}
                  onChange={(e) => setEditForm({ ...editForm, plan: e.target.value })}
                  rows={2}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Alergias
                </label>
                <Input
                  placeholder="Alergias predeterminadas..."
                  value={editForm.allergies}
                  onChange={(e) => setEditForm({ ...editForm, allergies: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">
                  Medicación
                </label>
                <Input
                  placeholder="Medicación predeterminada..."
                  value={editForm.medications}
                  onChange={(e) => setEditForm({ ...editForm, medications: e.target.value })}
                />
              </div>
            </div>
            <div className="flex items-center gap-3 pt-2">
              <Button
                variant="primary"
                size="sm"
                onClick={handleUpdate}
                disabled={saving || !editForm.name.trim()}
              >
                {saving ? (
                  <>
                    <div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent mr-2"></div>
                    Guardando...
                  </>
                ) : (
                  <>
                    <IconCheck className="w-4 h-4" />
                    Guardar cambios
                  </>
                )}
              </Button>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setEditingId(null)
                  setEditForm({
                    name: '',
                    description: '',
                    specialty: '',
                    chief_complaint: '',
                    background: '',
                    assessment: '',
                    plan: '',
                    allergies: '',
                    medications: '',
                  })
                }}
              >
                Cancelar
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Specialty filter */}
      {allSpecialties.length > 0 && (
        <div className="mb-4">
          <label className="block text-sm font-medium text-surface-700 mb-1">Filtrar por especialidad</label>
          <select
            className="w-full md:w-64 px-3 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
            value={specialtyFilter}
            onChange={(e) => setSpecialtyFilter(e.target.value)}
          >
            <option value="">Todas las especialidades</option>
            {allSpecialties.map(s => (
              <option key={s} value={s}>{s}</option>
            ))}
          </select>
        </div>
      )}

      {/* Templates list */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <div className="inline-flex items-center gap-3">
            <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-500 border-t-transparent"></div>
            <span className="text-sm text-surface-500">Cargando plantillas…</span>
          </div>
        </div>
      ) : filteredTemplates.length > 0 ? (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {filteredTemplates.map((t) => (
            <Card key={t.id} className="hover:shadow-md transition-shadow">
              <div className="flex items-start justify-between mb-3">
                <div className="flex items-start gap-3 flex-1 min-w-0">
                  <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0">
                    <IconFileText className="w-5 h-5 text-brand-600" />
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <h3 className="font-semibold text-surface-900 truncate">{t.name}</h3>
                      {t.specialty && <Badge variant="info">{t.specialty}</Badge>}
                    </div>
                    {t.description && (
                      <p className="text-xs text-surface-500 mt-0.5 truncate">{t.description}</p>
                    )}
                  </div>
                </div>
                <div className="flex items-center gap-1">
                  <button
                    type="button"
                    onClick={() => handleEdit(t)}
                    className="p-1.5 rounded-md text-surface-500 dark:text-surface-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                    title="Editar plantilla"
                  >
                    <IconCopy className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(t.id, t.name)}
                    className="p-1.5 rounded-md text-surface-500 dark:text-surface-400 hover:text-danger-600 hover:bg-danger-50 transition-colors"
                    title="Eliminar plantilla"
                  >
                    <IconTrash className="w-4 h-4" />
                  </button>
                </div>
              </div>

              {/* Fields preview */}
              <div className="flex flex-wrap gap-1.5 mb-3">
                <Badge variant="neutral">
                  {filledFieldsCount(t)}/{templateFields.length} campos
                </Badge>
                {t.chief_complaint && <Badge variant="info">Motivo</Badge>}
                {t.background && <Badge variant="info">Antecedentes</Badge>}
                {t.assessment && <Badge variant="info">Valoración</Badge>}
                {t.plan && <Badge variant="info">Plan</Badge>}
                {t.allergies && <Badge variant="warning">Alergias</Badge>}
                {t.medications && <Badge variant="success">Medicación</Badge>}
              </div>

              {/* Expandable content */}
              {filledFieldsCount(t) > 0 && (
                <details className="group">
                  <summary className="cursor-pointer text-xs text-surface-500 hover:text-brand-600 transition-colors select-none">
                    Ver contenido completo
                  </summary>
                  <div className="mt-3 space-y-2 text-xs">
                    {t.chief_complaint && (
                      <div className="p-2 bg-surface-50 rounded">
                        <div className="font-medium text-surface-600 mb-0.5">Motivo de consulta</div>
                        <div className="text-surface-700 whitespace-pre-wrap">{t.chief_complaint}</div>
                      </div>
                    )}
                    {t.background && (
                      <div className="p-2 bg-surface-50 rounded">
                        <div className="font-medium text-surface-600 mb-0.5">Antecedentes</div>
                        <div className="text-surface-700 whitespace-pre-wrap">{t.background}</div>
                      </div>
                    )}
                    {t.assessment && (
                      <div className="p-2 bg-surface-50 rounded">
                        <div className="font-medium text-surface-600 mb-0.5">Valoración</div>
                        <div className="text-surface-700 whitespace-pre-wrap">{t.assessment}</div>
                      </div>
                    )}
                    {t.plan && (
                      <div className="p-2 bg-surface-50 rounded">
                        <div className="font-medium text-surface-600 mb-0.5">Plan</div>
                        <div className="text-surface-700 whitespace-pre-wrap">{t.plan}</div>
                      </div>
                    )}
                    {t.allergies && (
                      <div className="p-2 bg-warning-50 rounded">
                        <div className="font-medium text-warning-700 mb-0.5">Alergias</div>
                        <div className="text-warning-800">{t.allergies}</div>
                      </div>
                    )}
                    {t.medications && (
                      <div className="p-2 bg-success-50 rounded">
                        <div className="font-medium text-success-700 mb-0.5">Medicación</div>
                        <div className="text-success-800">{t.medications}</div>
                      </div>
                    )}
                  </div>
                </details>
              )}
            </Card>
          ))}
        </div>
      ) : (
        <EmptyState
          title={specialtyFilter ? 'Sin plantillas para esta especialidad' : 'Sin plantillas clínicas'}
          description={specialtyFilter ? 'No hay plantillas configuradas para esta especialidad.' : 'Crea tu primera plantilla para agilizar la creación de notas médicas.'}
        />
      )}
    </SidebarLayout>
  )
}
