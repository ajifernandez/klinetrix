'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Button, Badge, Card, Modal, Input, EmptyState, Alert } from '@/components/ui/components'
import {
  IconStethoscope, IconSettings, IconPlus, IconX, IconCheck, IconSearch,
  IconHome, IconUsers, IconCalendar, IconClipboard, IconDollarSign,
  IconShield, IconActivity, IconLayout, IconColumns, IconColumn
} from '@/components/ui/icons'
import { getToken } from '@/lib/api'

// ─── Types ───────────────────────────────────────────────────────────────────

interface SummarySection {
  type: string
  label: string
  /** How many grid rows this section spans (1-4) */
  row_span?: number
  /** How many grid columns this section spans (1-2) */
  col_span?: number
}

interface NoteField {
  field: string
  label: string
  required: boolean
  type: 'input' | 'textarea'
  /** Visual layout: 'full' = ancho completo, 'half' = 2 columnas, 'third' = 3 columnas */
  layout: 'full' | 'half' | 'third'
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

const NOTE_FIELD_OPTIONS: { field: string; label: string; type: 'input' | 'textarea'; defaultLayout: 'full' | 'half' | 'third' }[] = [
  { field: 'chief_complaint', label: 'Motivo de consulta', type: 'textarea', defaultLayout: 'full' },
  { field: 'vitals', label: 'Signos vitales', type: 'input', defaultLayout: 'third' },
  { field: 'allergies', label: 'Alergias', type: 'input', defaultLayout: 'third' },
  { field: 'medications', label: 'Medicación', type: 'input', defaultLayout: 'third' },
  { field: 'background', label: 'Antecedentes', type: 'textarea', defaultLayout: 'full' },
  { field: 'assessment', label: 'Valoración', type: 'textarea', defaultLayout: 'full' },
  { field: 'plan', label: 'Plan de tratamiento', type: 'textarea', defaultLayout: 'full' },
]

const LAYOUT_OPTIONS: { value: 'full' | 'half' | 'third'; label: string; icon: any }[] = [
  { value: 'full', label: 'Ancho completo', icon: IconLayout },
  { value: 'half', label: '2 columnas', icon: IconColumns },
  { value: 'third', label: '3 columnas', icon: IconColumn },
]

const DEFAULT_LAYOUT: LayoutConfig = {
  summary_sections: SUMMARY_SECTION_OPTIONS.map(s => ({ type: s.type, label: s.label.split(' (')[0] })),
  note_fields: NOTE_FIELD_OPTIONS.map(f => ({ ...f, required: f.field === 'chief_complaint', layout: f.defaultLayout })),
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
        const profilesRes = await fetch('/api/v1/templates/specialty-profiles', {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (profilesRes.ok) {
          const profilesData = await profilesRes.json()
          const profilesArr = Object.values(profilesData) as SpecialtyProfile[]
          setProfiles(profilesArr)
        }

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
        {error && <Alert variant="error">{error}</Alert>}
        {success && <Alert variant="success">{success}</Alert>}

        <div className="flex items-center justify-between mb-6">
          <p className="text-sm text-surface-600">
            Cada especialidad puede tener un perfil visual distinto para el resumen del paciente y el formulario de notas clínicas.
            Configura qué campos mostrar, su orden y cómo se disponen en pantalla (ancho completo, 2 o 3 columnas).
          </p>
          <Button onClick={() => setShowNewModal(true)}>
            <IconPlus className="w-4 h-4 mr-1" />
            Nuevo perfil
          </Button>
        </div>

        {profiles.length === 0 && specialties.length === 0 ? (
          <EmptyState
            title="No hay especialidades configuradas"
            description="Crea profesionales médicos con especialidad para que aparezcan aquí, o crea un perfil manualmente."
            action={<Button onClick={() => setShowNewModal(true)}><IconPlus className="w-4 h-4 mr-1" />Nuevo perfil</Button>}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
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
                  <div>
                    <span className="font-medium text-surface-700">Layout:</span>{' '}
                    {profile.layout_config.note_fields.filter(f => f.layout === 'full').length} completo,{' '}
                    {profile.layout_config.note_fields.filter(f => f.layout === 'half').length} 2 col,{' '}
                    {profile.layout_config.note_fields.filter(f => f.layout === 'third').length} 3 col
                  </div>
                </div>
              </Card>
            ))}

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
                        <Badge variant="neutral">Layout por defecto</Badge>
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

      <Modal open={showNewModal} onClose={() => setShowNewModal(false)} title="Nuevo perfil de especialidad" size="xl">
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

      {editing && <ProfileEditor profile={editing} onSave={saveProfile} onClose={() => setEditing(null)} />}
    </SidebarLayout>
  )
}

// ─── Profile Editor Modal ────────────────────────────────────────────────────

function renderPreviewFields(fields: NoteField[]) {
  const groups: NoteField[][] = []
  let currentGroup: NoteField[] = []
  let currentLayout: string = ''

  for (const field of fields) {
    const layout = field.layout || 'full'
    if (layout === 'full') {
      if (currentGroup.length > 0) {
        groups.push(currentGroup)
        currentGroup = []
        currentLayout = ''
      }
      groups.push([field])
    } else {
      if (layout !== currentLayout && currentGroup.length > 0) {
        groups.push(currentGroup)
        currentGroup = []
        currentLayout = layout
      }
      currentLayout = layout
      currentGroup.push(field)
    }
  }
  if (currentGroup.length > 0) {
    groups.push(currentGroup)
  }

  return (
    <div className="space-y-2">
      {groups.map((group, gi) => {
        const first = group[0]
        const layout = first.layout || 'full'
        const isRow = layout !== 'full'
        const colSpan = layout === 'half' ? 2 : 3

        if (isRow) {
          return (
            <div key={gi} className={`grid grid-cols-1 md:grid-cols-${colSpan} gap-2`}>
              {group.map((f) => (
                <div key={f.field}>
                  <label className="block text-xs font-medium text-surface-600 mb-1">
                    {f.label} {f.required && <span className="text-danger-500">*</span>}
                  </label>
                  {f.type === 'textarea' ? (
                    <div className="h-10 bg-white border border-surface-200 rounded-md" />
                  ) : (
                    <div className="h-7 bg-white border border-surface-200 rounded-md" />
                  )}
                </div>
              ))}
            </div>
          )
        } else {
          const f = first
          return (
            <div key={gi}>
              <label className="block text-xs font-medium text-surface-600 mb-1">
                {f.label} {f.required && <span className="text-danger-500">*</span>}
              </label>
              {f.type === 'textarea' ? (
                <div className="h-12 bg-white border border-surface-200 rounded-md" />
              ) : (
                <div className="h-7 bg-white border border-surface-200 rounded-md" />
              )}
            </div>
          )
        }
      })}
    </div>
  )
}

function ProfileEditor({ profile, onSave, onClose }: {
  profile: SpecialtyProfile
  onSave: (p: SpecialtyProfile) => void
  onClose: () => void
}) {
  const [specialty, setSpecialty] = useState(profile.specialty)
  const [layout, setLayout] = useState<LayoutConfig>(JSON.parse(JSON.stringify(profile.layout_config)))
  const [tab, setTab] = useState<'summary' | 'form' | 'preview'>('form')
  const [saving, setSaving] = useState(false)
  const [draggingKey, setDraggingKey] = useState<'summary_sections' | 'note_fields' | null>(null)
  const [dragIndex, setDragIndex] = useState(-1)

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
        return { ...prev, note_fields: [...prev.note_fields, { field, label: option?.label || field, required: false, type: option?.type || 'textarea', layout: option?.defaultLayout || 'full' }] }
      }
    })
  }

  const setFieldRequired = (field: string, required: boolean) => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, required } : f),
    }))
  }

  const setFieldLayout = (field: string, layoutType: 'full' | 'half' | 'third') => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, layout: layoutType } : f),
    }))
  }

  const setSectionRowSpan = (type: string, rowSpan: number) => {
    setLayout(prev => ({
      ...prev,
      summary_sections: prev.summary_sections.map(s => s.type === type ? { ...s, row_span: rowSpan } : s),
    }))
  }

  const setSectionColSpan = (type: string, colSpan: number) => {
    setLayout(prev => ({
      ...prev,
      summary_sections: prev.summary_sections.map(s => s.type === type ? { ...s, col_span: colSpan } : s),
    }))
  }

  const reorder = (key: 'summary_sections' | 'note_fields', fromIndex: number, toIndex: number) => {
    setLayout(prev => {
      const arr = [...prev[key]]
      if (fromIndex < 0 || toIndex < 0 || fromIndex >= arr.length || toIndex >= arr.length) return prev
      const [item] = arr.splice(fromIndex, 1)
      arr.splice(toIndex, 0, item)
      return { ...prev, [key]: arr }
    })
  }

  const onDragStart = (key: 'summary_sections' | 'note_fields', index: number) => {
    setDraggingKey(key)
    setDragIndex(index)
  }

  const onDragOver = (e: React.DragEvent, key: 'summary_sections' | 'note_fields', index: number) => {
    e.preventDefault()
    if (draggingKey === key && dragIndex !== index) {
      reorder(key, dragIndex, index)
      setDragIndex(index)
    }
  }

  const onDragEnd = () => {
    setDraggingKey(null)
    setDragIndex(-1)
  }

  const handleSave = async () => {
    if (!specialty.trim()) return
    setSaving(true)
    await onSave({ ...profile, specialty: specialty.trim(), layout_config: layout })
    setSaving(false)
  }

  return (
    <Modal open={true} onClose={onClose} title={`Perfil: ${profile.specialty}`} size="xl">
      <div className="max-h-[80vh] overflow-y-auto">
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
              ['form', 'Campos del formulario'],
              ['summary', 'Secciones del resumen'],
              ['preview', 'Vista previa'],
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

          {/* Form fields tab — selected fields (draggable) + unselected below */}
          {tab === 'form' && (
            <div className="space-y-4">
              <p className="text-xs text-surface-500">
                Arrastra los campos para reordenarlos. Activa los campos que quieras mostrar en el formulario.
              </p>

              {/* Selected fields — draggable */}
              <div className="space-y-1">
                <div className="text-xs font-medium text-surface-700 mb-1">Campos activos (arrastra para reordenar)</div>
                {layout.note_fields.length === 0 && (
                  <div className="text-xs text-surface-400 italic">Ningún campo seleccionado</div>
                )}
                {layout.note_fields.map((fieldConfig, index) => {
                  const option = NOTE_FIELD_OPTIONS.find(o => o.field === fieldConfig.field)
                  if (!option) return null
                  const isDragging = draggingKey === 'note_fields' && dragIndex === index
                  return (
                    <div
                      key={fieldConfig.field}
                      draggable
                      onDragStart={() => onDragStart('note_fields', index)}
                      onDragOver={(e) => onDragOver(e, 'note_fields', index)}
                      onDragEnd={onDragEnd}
                      className={`flex items-center gap-3 p-3 rounded-lg border cursor-grab active:cursor-grabbing transition-colors ${
                        isDragging ? 'border-brand-400 bg-brand-100 ring-2 ring-brand-300' : 'border-brand-200 bg-brand-50'
                      }`}
                    >
                      <div className="text-surface-400 cursor-grab select-none">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="currentColor">
                          <circle cx="5" cy="2" r="1.5"/><circle cx="9" cy="2" r="1.5"/>
                          <circle cx="5" cy="7" r="1.5"/><circle cx="9" cy="7" r="1.5"/>
                          <circle cx="5" cy="12" r="1.5"/><circle cx="9" cy="12" r="1.5"/>
                        </svg>
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-medium text-surface-900">{fieldConfig.label}</div>
                        <div className="text-xs text-surface-500">{option.type === 'textarea' ? 'Texto largo' : 'Texto corto'}</div>
                      </div>
                      <div className="flex items-center gap-2 flex-shrink-0">
                        {/* Layout selector */}
                        <div className="flex gap-1">
                          {LAYOUT_OPTIONS.map((lo) => {
                            const IconComp = lo.icon
                            const isActive = fieldConfig.layout === lo.value
                            return (
                              <button
                                key={lo.value}
                                onClick={() => setFieldLayout(option.field, lo.value)}
                                title={lo.label}
                                className={`p-1.5 rounded transition-colors ${isActive ? 'bg-brand-600 text-white' : 'bg-surface-100 text-surface-500 hover:bg-surface-200'}`}
                              >
                                <IconComp className="w-3.5 h-3.5" />
                              </button>
                            )
                          })}
                        </div>
                        <label className="flex items-center gap-1 text-xs text-surface-600 cursor-pointer whitespace-nowrap">
                          <input
                            type="checkbox"
                            checked={fieldConfig.required}
                            onChange={(e) => setFieldRequired(option.field, e.target.checked)}
                            className="w-3 h-3"
                          />
                          Obligatorio
                        </label>
                        <button
                          onClick={() => toggleNoteField(option.field)}
                          className="p-1 text-danger-400 hover:text-danger-600"
                          title="Quitar campo"
                        >
                          <IconX className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>

              {/* Unselected fields */}
              <div className="space-y-1 pt-2 border-t border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-1">Campos disponibles</div>
                {NOTE_FIELD_OPTIONS.filter(o => !layout.note_fields.some(f => f.field === o.field)).map((option) => (
                  <div
                    key={option.field}
                    className="flex items-center gap-3 p-2 rounded-lg border border-surface-200 opacity-60"
                  >
                    <input
                      type="checkbox"
                      checked={false}
                      onChange={() => toggleNoteField(option.field)}
                      className="w-4 h-4 text-brand-600 rounded"
                    />
                    <div className="flex-1">
                      <div className="text-sm font-medium text-surface-900">{option.label}</div>
                      <div className="text-xs text-surface-500">{option.type === 'textarea' ? 'Texto largo' : 'Texto corto'}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Summary sections tab — selected (draggable) + unselected below */}
          {tab === 'summary' && (
            <div className="space-y-4">
              <p className="text-xs text-surface-500">
                Arrastra las secciones para reordenarlas en la pestaña "Resumen" del detalle del paciente.
              </p>

              {/* Selected sections — draggable */}
              <div className="space-y-1">
                <div className="text-xs font-medium text-surface-700 mb-1">Secciones activas (arrastra para reordenar)</div>
                {layout.summary_sections.length === 0 && (
                  <div className="text-xs text-surface-400 italic">Ninguna sección seleccionada</div>
                )}
                {layout.summary_sections.map((section, index) => {
                  const isDragging = draggingKey === 'summary_sections' && dragIndex === index
                  const rowSpan = section.row_span || 1
                  const colSpan = section.col_span || 1
                  return (
                    <div
                      key={section.type}
                      draggable
                      onDragStart={() => onDragStart('summary_sections', index)}
                      onDragOver={(e) => onDragOver(e, 'summary_sections', index)}
                      onDragEnd={onDragEnd}
                      className={`flex items-center gap-3 p-3 rounded-lg border cursor-grab active:cursor-grabbing transition-colors ${
                        isDragging ? 'border-brand-400 bg-brand-100 ring-2 ring-brand-300' : 'border-brand-200 bg-brand-50'
                      }`}
                    >
                      <div className="text-surface-400 cursor-grab select-none">
                        <svg width="14" height="14" viewBox="0 0 14 14" fill="currentColor">
                          <circle cx="5" cy="2" r="1.5"/><circle cx="9" cy="2" r="1.5"/>
                          <circle cx="5" cy="7" r="1.5"/><circle cx="9" cy="7" r="1.5"/>
                          <circle cx="5" cy="12" r="1.5"/><circle cx="9" cy="12" r="1.5"/>
                        </svg>
                      </div>
                      <div className="flex-1">
                        <div className="text-sm font-medium text-surface-900">{section.label}</div>
                        <div className="text-xs text-surface-500">{rowSpan}×{colSpan} {rowSpan > 1 || colSpan > 1 ? `(ocupa ${rowSpan} fila${rowSpan>1?'s':''} × ${colSpan} col${colSpan>1?'s':''})` : ''}</div>
                      </div>
                      <div className="flex items-center gap-2 flex-shrink-0">
                        {/* Row span selector */}
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-surface-500">Filas:</span>
                          <select
                            value={rowSpan}
                            onChange={(e) => setSectionRowSpan(section.type, Number(e.target.value))}
                            className="text-xs border border-surface-200 rounded px-1 py-0.5 bg-white"
                          >
                            {[1, 2, 3, 4].map(n => (
                              <option key={n} value={n}>{n}</option>
                            ))}
                          </select>
                        </div>
                        {/* Col span selector */}
                        <div className="flex items-center gap-1">
                          <span className="text-xs text-surface-500">Cols:</span>
                          <select
                            value={colSpan}
                            onChange={(e) => setSectionColSpan(section.type, Number(e.target.value))}
                            className="text-xs border border-surface-200 rounded px-1 py-0.5 bg-white"
                          >
                            {[1, 2].map(n => (
                              <option key={n} value={n}>{n}</option>
                            ))}
                          </select>
                        </div>
                        <button
                          onClick={() => toggleSummarySection(section.type)}
                          className="p-1 text-danger-400 hover:text-danger-600"
                          title="Quitar sección"
                        >
                          <IconX className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  )
                })}
              </div>

              {/* Unselected sections */}
              <div className="space-y-1 pt-2 border-t border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-1">Secciones disponibles</div>
                {SUMMARY_SECTION_OPTIONS.filter(o => !layout.summary_sections.some(s => s.type === o.type)).map((option) => (
                  <div
                    key={option.type}
                    className="flex items-center gap-3 p-2 rounded-lg border border-surface-200 opacity-60"
                  >
                    <input
                      type="checkbox"
                      checked={false}
                      onChange={() => toggleSummarySection(option.type)}
                      className="w-4 h-4 text-brand-600 rounded"
                    />
                    <div className="flex-1">
                      <div className="text-sm font-medium text-surface-900">{option.label}</div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Preview tab */}
          {tab === 'preview' && (
            <div className="space-y-4">
              <div className="p-4 bg-surface-50 rounded-lg border border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-3">Vista previa del formulario</div>
                <div className="space-y-3">
                  {renderPreviewFields(layout.note_fields)}
                </div>
              </div>

              <div className="p-4 bg-surface-50 rounded-lg border border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-2">Vista previa del grid del resumen</div>
                {layout.summary_sections.length === 0 ? (
                  <span className="text-xs text-surface-400">Ninguna sección seleccionada</span>
                ) : (
                  <div className="grid grid-cols-2 gap-2" style={{ gridTemplateRows: 'repeat(4, minmax(60px, auto))' }}>
                    {layout.summary_sections.map((s) => {
                      const rowSpan = s.row_span || 1
                      const colSpan = s.col_span || 1
                      return (
                        <div
                          key={s.type}
                          style={{ gridRow: `span ${rowSpan}`, gridColumn: `span ${colSpan}` }}
                          className="bg-white border border-surface-300 rounded-lg p-3 flex flex-col justify-center items-center text-center"
                        >
                          <div className="text-xs font-medium text-surface-700">{s.label}</div>
                          <div className="text-xs text-surface-400 mt-1">{rowSpan}×{colSpan}</div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            </div>
          )}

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
