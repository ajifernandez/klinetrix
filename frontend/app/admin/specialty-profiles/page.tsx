'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Button, Badge, Card, Modal, Input, EmptyState, Alert } from '@/components/ui/components'
import {
  IconStethoscope, IconSettings, IconPlus, IconX, IconCheck, IconSearch,
  IconHome, IconUsers, IconCalendar, IconClipboard, IconDollarSign,
  IconShield, IconActivity
} from '@/components/ui/icons'
import { getToken } from '@/lib/api'

// ─── Types ───────────────────────────────────────────────────────────────────

interface SummarySection {
  type: string
  label: string
}

interface NoteField {
  field: string
  label: string
  required: boolean
  type: 'input' | 'textarea'
}

interface LayoutConfig {
  summary_sections: SummarySection[]
  note_fields: NoteField[]
}

interface SpecialtyProfile {
  specialty: string
  layout_config: LayoutConfig
  template_id: number
  is_default?: boolean
}

// ─── Available options ───────────────────────────────────────────────────────

const SUMMARY_SECTION_OPTIONS: { type: string; label: string }[] = [
  { type: 'alerts', label: 'Alertas (alergias, notas urgentes)' },
  { type: 'antecedentes', label: 'Antecedentes clínicos' },
  { type: 'allergies', label: 'Alergias' },
  { type: 'medications', label: 'Medicación actual' },
  { type: 'vitals', label: 'Últimos signos vitales' },
  { type: 'stats', label: 'Estadísticas (notas, visitas)' },
]

const NOTE_FIELD_OPTIONS: { field: string; label: string; type: 'input' | 'textarea' }[] = [
  { field: 'chief_complaint', label: 'Motivo de consulta', type: 'textarea' },
  { field: 'vitals', label: 'Signos vitales', type: 'input' },
  { field: 'background', label: 'Antecedentes', type: 'textarea' },
  { field: 'assessment', label: 'Valoración', type: 'textarea' },
  { field: 'plan', label: 'Plan de tratamiento', type: 'textarea' },
  { field: 'allergies', label: 'Alergias', type: 'input' },
  { field: 'medications', label: 'Medicación', type: 'input' },
]

const DEFAULT_LAYOUT: LayoutConfig = {
  summary_sections: SUMMARY_SECTION_OPTIONS.map(s => ({ type: s.type, label: s.label.split(' (')[0] })),
  note_fields: NOTE_FIELD_OPTIONS.map(f => ({ ...f, required: f.field === 'chief_complaint' })),
}

// ─── Page ────────────────────────────────────────────────────────────────────

export default function SpecialtyProfilesPage() {
  const [profiles, setProfiles] = useState<SpecialtyProfile[]>([])
  const [specialties, setSpecialties] = useState<string[]>([])
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState<SpecialtyProfile | null>(null)
  const [newSpecialty, setNewSpecialty] = useState('')
  const [showNewModal, setShowNewModal] = useState(false)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')

  const token = typeof window !== 'undefined' ? getToken() : ''

  // Fetch existing profiles and specialties
  useEffect(() => {
    async function load() {
      try {
        // Load profiles
        const profilesRes = await fetch('/api/v1/templates/specialty-profiles', {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (profilesRes.ok) {
          const profilesData = await profilesRes.json()
          const profilesArr = Object.values(profilesData) as SpecialtyProfile[]
          setProfiles(profilesArr)
        }

        // Load specialties from medical professionals
        const usersRes = await fetch('/api/v1/admin/medical-professionals', {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (usersRes.ok) {
          const users = await usersRes.json()
          const seen = new Set<string>()
          const specs: string[] = []
          users.forEach((u: any) => {
            if (u.specialty && u.specialty.trim() && !seen.has(u.specialty)) {
              seen.add(u.specialty)
              specs.push(u.specialty)
            }
          })
          specs.sort()
          setSpecialties(specs)
        }
      } catch (e: any) {
        setError('Error cargando perfiles: ' + e.message)
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [token])

  // Open edit modal for existing profile
  const openEdit = async (specialty: string) => {
    try {
      const res = await fetch(`/api/v1/templates/specialty-profiles/${encodeURIComponent(specialty)}`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setEditing(data)
      }
    } catch (e: any) {
      setError('Error cargando perfil: ' + e.message)
    }
  }

  // Open new profile modal
  const openNew = () => {
    const spec = newSpecialty.trim() || specialties.find(s => !profiles.find(p => p.specialty === s)) || ''
    setEditing({
      specialty: spec,
      layout_config: JSON.parse(JSON.stringify(DEFAULT_LAYOUT)),
      template_id: 0,
      is_default: true,
    })
    setShowNewModal(false)
  }

  // Save profile
  const saveProfile = async (profile: SpecialtyProfile) => {
    try {
      setError('')
      setSuccess('')
      const res = await fetch(`/api/v1/templates/specialty-profiles/${encodeURIComponent(profile.specialty)}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ layout_config: profile.layout_config }),
      })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Error guardando')
      }
      setSuccess(`Perfil de "${profile.specialty}" guardado correctamente`)
      setEditing(null)
      // Reload profiles
      const profilesRes = await fetch('/api/v1/templates/specialty-profiles', {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (profilesRes.ok) {
        const profilesData = await profilesRes.json()
        setProfiles(Object.values(profilesData) as SpecialtyProfile[])
      }
      setTimeout(() => setSuccess(''), 3000)
    } catch (e: any) {
      setError('Error guardando perfil: ' + e.message)
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/admin/personal', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconStethoscope },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Perfiles especialidad', href: '/admin/specialty-profiles', icon: IconSettings, active: true },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  if (loading) {
    return (
      <SidebarLayout title="Perfiles por especialidad" subtitle="Configura la vista de cada especialidad" navItems={navItems}>
        <div className="flex items-center justify-center py-20">
          <div className="text-surface-500">Cargando perfiles...</div>
        </div>
      </SidebarLayout>
    )
  }

  return (
    <SidebarLayout title="Perfiles por especialidad" subtitle="Configura qué ve cada especialidad en el detalle del paciente" navItems={navItems}>
      <div>
        {error && <Alert variant="danger" onClose={() => setError('')}>{error}</Alert>}
        {success && <Alert variant="success" onClose={() => setSuccess('')}>{success}</Alert>}

        {/* Header actions */}
        <div className="flex items-center justify-between mb-6">
          <p className="text-sm text-surface-600">
            Cada especialidad puede tener un perfil visual distinto para el resumen del paciente y el formulario de notas clínicas.
          </p>
          <Button onClick={() => setShowNewModal(true)}>
            <IconPlus className="w-4 h-4 mr-1" />
            Nuevo perfil
          </Button>
        </div>

        {/* Specialty grid */}
        {profiles.length === 0 && specialties.length === 0 ? (
          <EmptyState
            icon={IconStethoscope}
            title="No hay especialidades configuradas"
            description="Crea profesionales médicos con especialidad para que aparezcan aquí, o crea un perfil manualmente."
            actionLabel="Nuevo perfil"
            onAction={() => setShowNewModal(true)}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {/* Specialties with profiles */}
            {profiles.map((profile) => (
              <Card key={profile.specialty} className="hover:shadow-md transition-shadow">
                <div className="flex items-start justify-between mb-3">
                  <div className="flex items-center gap-2">
                    <div className="w-10 h-10 rounded-lg bg-brand-100 flex items-center justify-center">
                      <IconStethoscope className="w-5 h-5 text-brand-600" />
                    </div>
                    <div>
                      <h3 className="font-semibold text-surface-900">{profile.specialty}</h3>
                      <Badge variant="success">Personalizado</Badge>
                    </div>
                  </div>
                  <Button variant="ghost" size="sm" onClick={() => openEdit(profile.specialty)}>
                    <IconSettings className="w-4 h-4" />
                  </Button>
                </div>
                <div className="text-xs text-surface-500 space-y-1">
                  <div>
                    <span className="font-medium text-surface-700">Secciones resumen:</span>{' '}
                    {profile.layout_config.summary_sections.length} configuradas
                  </div>
                  <div>
                    <span className="font-medium text-surface-700">Campos formulario:</span>{' '}
                    {profile.layout_config.note_fields.length} configurados
                  </div>
                </div>
              </Card>
            ))}

            {/* Specialties without profiles */}
            {specialties
              .filter(s => !profiles.find(p => p.specialty === s))
              .map((specialty) => (
                <Card key={specialty} className="border-dashed">
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex items-center gap-2">
                      <div className="w-10 h-10 rounded-lg bg-surface-100 flex items-center justify-center">
                        <IconStethoscope className="w-5 h-5 text-surface-400" />
                      </div>
                      <div>
                        <h3 className="font-semibold text-surface-700">{specialty}</h3>
                        <Badge variant="secondary">Layout por defecto</Badge>
                      </div>
                    </div>
                  </div>
                  <div className="text-xs text-surface-500 mb-3">
                    Usa el layout por defecto. Personaliza para adaptar la vista.
                  </div>
                  <Button variant="secondary" size="sm" className="w-full" onClick={() => openEdit(specialty)}>
                    <IconSettings className="w-4 h-4 mr-1" />
                    Personalizar
                  </Button>
                </Card>
              ))}
          </div>
        )}
      </div>

      {/* New specialty modal */}
      <Modal open={showNewModal} onClose={() => setShowNewModal(false)} title="Nuevo perfil de especialidad">
        <div className="space-y-4">
          <Input
            label="Nombre de la especialidad"
            value={newSpecialty}
            onChange={(e) => setNewSpecialty(e.target.value)}
            placeholder="Ej: Pediatría, Dermatología, Traumatología..."
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowNewModal(false)}>Cancelar</Button>
            <Button onClick={openNew} disabled={!newSpecialty.trim()}>
              Configurar perfil
            </Button>
          </div>
        </div>
      </Modal>

      {/* Edit profile modal */}
      {editing && <ProfileEditor profile={editing} onSave={saveProfile} onClose={() => setEditing(null)} />}
    </SidebarLayout>
  )
}

// ─── Profile Editor Modal ────────────────────────────────────────────────────

function ProfileEditor({ profile, onSave, onClose }: {
  profile: SpecialtyProfile
  onSave: (p: SpecialtyProfile) => void
  onClose: () => void
}) {
  const [specialty, setSpecialty] = useState(profile.specialty)
  const [layout, setLayout] = useState<LayoutConfig>(JSON.parse(JSON.stringify(profile.layout_config)))
  const [tab, setTab] = useState<'summary' | 'form'>('summary')
  const [saving, setSaving] = useState(false)

  const toggleSummarySection = (type: string) => {
    setLayout(prev => {
      const exists = prev.summary_sections.find(s => s.type === type)
      if (exists) {
        return { ...prev, summary_sections: prev.summary_sections.filter(s => s.type !== type) }
      } else {
        const option = SUMMARY_SECTION_OPTIONS.find(o => o.type === type)
        return { ...prev, summary_sections: [...prev.summary_sections, { type, label: option?.label.split(' (')[0] || type }] }
      }
    })
  }

  const toggleNoteField = (field: string) => {
    setLayout(prev => {
      const exists = prev.note_fields.find(f => f.field === field)
      if (exists) {
        return { ...prev, note_fields: prev.note_fields.filter(f => f.field !== field) }
      } else {
        const option = NOTE_FIELD_OPTIONS.find(o => o.field === field)
        return { ...prev, note_fields: [...prev.note_fields, { field, label: option?.label || field, required: false, type: option?.type || 'textarea' }] }
      }
    })
  }

  const setFieldRequired = (field: string, required: boolean) => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, required } : f),
    }))
  }

  const moveField = (index: number, direction: 'up' | 'down', key: 'summary_sections' | 'note_fields') => {
    setLayout(prev => {
      const arr = [...prev[key]]
      const newIndex = direction === 'up' ? index - 1 : index + 1
      if (newIndex < 0 || newIndex >= arr.length) return prev
      ;[arr[index], arr[newIndex]] = [arr[newIndex], arr[index]]
      return { ...prev, [key]: arr }
    })
  }

  const handleSave = async () => {
    if (!specialty.trim()) return
    setSaving(true)
    await onSave({ ...profile, specialty: specialty.trim(), layout_config: layout })
    setSaving(false)
  }

  return (
    <Modal open={true} onClose={onClose} title={`Perfil: ${profile.specialty}`}>
      <div className="max-h-[70vh] overflow-y-auto">
        <div className="space-y-4">
          <Input
            label="Especialidad"
            value={specialty}
            onChange={(e) => setSpecialty(e.target.value)}
            placeholder="Nombre de la especialidad"
          />

          {/* Tabs */}
          <div className="flex gap-1 border-b border-surface-200">
            {([
              ['summary', 'Secciones del resumen'],
              ['form', 'Campos del formulario'],
            ] as const).map(([k, label]) => (
              <button
                key={k}
                onClick={() => setTab(k)}
                className={`px-4 py-2 text-sm border-b-2 transition-colors ${tab === k ? 'border-brand-600 text-brand-600 font-medium' : 'border-transparent text-surface-500 hover:text-surface-700'}`}
              >
                {label}
              </button>
            ))}
          </div>

          {/* Summary sections tab */}
          {tab === 'summary' && (
            <div className="space-y-2">
              <p className="text-xs text-surface-500 mb-2">
                Selecciona las secciones que se mostrarán en la pestaña "Resumen" del detalle del paciente.
              </p>
              {SUMMARY_SECTION_OPTIONS.map((option) => {
                const selected = layout.summary_sections.some(s => s.type === option.type)
                const index = layout.summary_sections.findIndex(s => s.type === option.type)
                return (
                  <div key={option.type} className={`flex items-center gap-3 p-2 rounded-lg border transition-colors ${selected ? 'border-brand-200 bg-brand-50' : 'border-surface-200'}`}>
                    <input
                      type="checkbox"
                      checked={selected}
                      onChange={() => toggleSummarySection(option.type)}
                      className="w-4 h-4 text-brand-600 rounded"
                    />
                    <div className="flex-1">
                      <div className="text-sm font-medium text-surface-900">{option.label}</div>
                    </div>
                    {selected && (
                      <div className="flex gap-1">
                        <button
                          onClick={() => moveField(index, 'up', 'summary_sections')}
                          disabled={index === 0}
                          className="p-1 text-surface-400 hover:text-surface-700 disabled:opacity-30"
                        >
                          ↑
                        </button>
                        <button
                          onClick={() => moveField(index, 'down', 'summary_sections')}
                          disabled={index === layout.summary_sections.length - 1}
                          className="p-1 text-surface-400 hover:text-surface-700 disabled:opacity-30"
                        >
                          ↓
                        </button>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {/* Note form fields tab */}
          {tab === 'form' && (
            <div className="space-y-2">
              <p className="text-xs text-surface-500 mb-2">
                Selecciona los campos que aparecerán en el formulario "Nueva nota clínica" y configura su orden.
              </p>
              {NOTE_FIELD_OPTIONS.map((option) => {
                const selected = layout.note_fields.some(f => f.field === option.field)
                const fieldConfig = layout.note_fields.find(f => f.field === option.field)
                const index = layout.note_fields.findIndex(f => f.field === option.field)
                return (
                  <div key={option.field} className={`flex items-center gap-3 p-2 rounded-lg border transition-colors ${selected ? 'border-brand-200 bg-brand-50' : 'border-surface-200'}`}>
                    <input
                      type="checkbox"
                      checked={selected}
                      onChange={() => toggleNoteField(option.field)}
                      className="w-4 h-4 text-brand-600 rounded"
                    />
                    <div className="flex-1">
                      <div className="text-sm font-medium text-surface-900">{option.label}</div>
                      <div className="text-xs text-surface-500">{option.type === 'textarea' ? 'Campo de texto largo' : 'Campo de texto corto'}</div>
                    </div>
                    {selected && fieldConfig && (
                      <div className="flex items-center gap-2">
                        <label className="flex items-center gap-1 text-xs text-surface-600 cursor-pointer">
                          <input
                            type="checkbox"
                            checked={fieldConfig.required}
                            onChange={(e) => setFieldRequired(option.field, e.target.checked)}
                            className="w-3 h-3"
                          />
                          Obligatorio
                        </label>
                        <div className="flex gap-1">
                          <button
                            onClick={() => moveField(index, 'up', 'note_fields')}
                            disabled={index === 0}
                            className="p-1 text-surface-400 hover:text-surface-700 disabled:opacity-30"
                          >
                            ↑
                          </button>
                          <button
                            onClick={() => moveField(index, 'down', 'note_fields')}
                            disabled={index === layout.note_fields.length - 1}
                            className="p-1 text-surface-400 hover:text-surface-700 disabled:opacity-30"
                          >
                            ↓
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {/* Preview */}
          <div className="mt-4 p-3 bg-surface-50 rounded-lg border border-surface-200">
            <div className="text-xs font-medium text-surface-700 mb-2">Vista previa del layout</div>
            <div className="grid grid-cols-2 gap-4 text-xs">
              <div>
                <div className="font-medium text-surface-600 mb-1">Resumen ({layout.summary_sections.length})</div>
                {layout.summary_sections.map((s, i) => (
                  <div key={s.type} className="text-surface-500 pl-2">{i + 1}. {s.label}</div>
                ))}
              </div>
              <div>
                <div className="font-medium text-surface-600 mb-1">Formulario ({layout.note_fields.length})</div>
                {layout.note_fields.map((f, i) => (
                  <div key={f.field} className="text-surface-500 pl-2">
                    {i + 1}. {f.label} {f.required && <span className="text-danger-500">*</span>}
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* Actions */}
          <div className="flex justify-end gap-2 pt-2 border-t border-surface-200">
            <Button variant="secondary" onClick={onClose}>Cancelar</Button>
            <Button onClick={handleSave} disabled={saving || !specialty.trim()}>
              {saving ? 'Guardando...' : 'Guardar perfil'}
            </Button>
          </div>
        </div>
      </div>
    </Modal>
  )
}
