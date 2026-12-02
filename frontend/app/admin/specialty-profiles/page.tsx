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
  /** How many grid rows this field spans (1-4) */
  row_span?: number
  /** How many grid columns this field spans (1-2) */
  col_span?: number
  /** true if this is a custom field not in NOTE_FIELD_OPTIONS */
  is_custom?: boolean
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
  { type: 'antecedentes', label: 'Antecedentes clínicos' },
  { type: 'medications', label: 'Medicación actual' },
  { type: 'vitals', label: 'Últimos signos vitales' },
  { type: 'stats', label: 'Estadísticas (notas, visitas)' },
]

const NOTE_FIELD_OPTIONS: { field: string; label: string; type: 'input' | 'textarea'; defaultLayout: 'full' | 'half' | 'third' }[] = [
  { field: 'chief_complaint', label: 'Motivo de consulta', type: 'textarea', defaultLayout: 'full' },
  { field: 'vitals', label: 'Signos vitales', type: 'input', defaultLayout: 'third' },
  { field: 'allergies', label: 'Alergias', type: 'textarea', defaultLayout: 'full' },
  { field: 'medications', label: 'Medicación', type: 'textarea', defaultLayout: 'full' },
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
                        <IconStethoscope className="w-5 h-5 text-surface-500 dark:text-surface-400" />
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
  // Render fields in a CSS grid respecting row_span and col_span
  return (
    <div className="grid grid-cols-1 md:grid-cols-6 gap-2" style={{ gridAutoFlow: 'dense', gridAutoRows: 'minmax(0, auto)' }}>
      {fields.map((f) => {
        const rowSpan = f.row_span || 1
        const colSpan = f.field === 'allergies' ? 6 : f.col_span ? Math.min(f.col_span, 2) * 3 : f.layout === 'full' ? 6 : f.layout === 'third' ? 2 : 3
        return (
          <div
            key={f.field}
            data-testid={f.field === 'allergies' ? 'specialty-preview-allergies' : undefined}
            className={colSpan >= 6 ? 'col-span-full' : colSpan === 3 ? 'col-span-full md:col-span-3' : 'col-span-full md:col-span-2'}
            style={{ gridRow: `span ${rowSpan}` }}
          >
            <label className="mb-1 block text-xs font-medium text-surface-600">
              {f.label || '(sin nombre)'} {f.required && <span className="text-danger-500">*</span>}
              {f.is_custom && <span className="text-purple-400 ml-1">(custom)</span>}
            </label>
            {f.type === 'textarea' || f.field === 'allergies' ? (
              <div className={`rounded-md border border-surface-200 bg-white ${f.field === 'allergies' ? 'h-20' : 'h-10'}`} />
            ) : (
              <div className="h-7 bg-white border border-surface-200 rounded-md" />
            )}
          </div>
        )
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
  const [layout, setLayout] = useState<LayoutConfig>(() => {
    const saved = JSON.parse(JSON.stringify(profile.layout_config)) as LayoutConfig
    const noteFields = saved.note_fields.map((field) => (
      field.field === 'allergies'
        ? { ...field, type: 'textarea' as const, layout: 'full' as const, col_span: 2 }
        : field
    ))
    if (!noteFields.some((field) => field.field === 'allergies')) {
      const allergyField = NOTE_FIELD_OPTIONS.find((field) => field.field === 'allergies')
      if (allergyField) {
        noteFields.splice(1, 0, {
          ...allergyField,
          required: false,
          layout: allergyField.defaultLayout,
          col_span: 2,
        })
      }
    }
    return {
      ...saved,
      summary_sections: saved.summary_sections.filter((section) => !['alerts', 'allergies'].includes(section.type)),
      note_fields: noteFields,
    }
  })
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
    if (field === 'allergies') return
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

  const setFieldRowSpan = (field: string, rowSpan: number) => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, row_span: rowSpan } : f),
    }))
  }

  const setFieldColSpan = (field: string, colSpan: number) => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, col_span: colSpan } : f),
    }))
  }

  const setFieldLabel = (field: string, label: string) => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, label } : f),
    }))
  }

  const setFieldType = (field: string, type: 'input' | 'textarea') => {
    setLayout(prev => ({
      ...prev,
      note_fields: prev.note_fields.map(f => f.field === field ? { ...f, type } : f),
    }))
  }

  const addCustomField = () => {
    // Generate a unique field key
    const base = 'custom_field'
    let i = layout.note_fields.filter(f => f.is_custom).length + 1
    let fieldKey = `${base}_${i}`
    while (layout.note_fields.some(f => f.field === fieldKey)) {
      i++
      fieldKey = `${base}_${i}`
    }
    setLayout(prev => ({
      ...prev,
      note_fields: [...prev.note_fields, {
        field: fieldKey,
        label: '',
        required: false,
        type: 'textarea',
        layout: 'full',
        row_span: 1,
        col_span: 1,
        is_custom: true,
      }],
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

          {/* Form fields tab — selected fields (draggable) + unselected below + custom fields */}
          {tab === 'form' && (
            <div className="space-y-4">
              <p className="text-xs text-surface-500">
                Arrastra los campos para reordenarlos. Configura el tamaño de cada campo en el grid (filas y columnas).
                Puedes añadir campos personalizados que no están en la lista estándar.
              </p>

              {/* Selected fields — draggable */}
              <div className="space-y-1">
                <div className="flex items-center justify-between mb-1">
                  <div className="text-xs font-medium text-surface-700">Campos activos (arrastra para reordenar)</div>
                  <button
                    onClick={addCustomField}
                    className="text-xs text-brand-600 hover:text-brand-800 font-medium flex items-center gap-1"
                    title="Añadir un campo personalizado"
                  >
                    <IconPlus className="w-3 h-3" />
                    Campo personalizado
                  </button>
                </div>
                {layout.note_fields.length === 0 && (
                  <div className="text-xs text-surface-500 dark:text-surface-400 italic">Ningún campo seleccionado</div>
                )}
                {layout.note_fields.map((fieldConfig, index) => {
                  const option = NOTE_FIELD_OPTIONS.find(o => o.field === fieldConfig.field)
                  const isCustom = fieldConfig.is_custom || !option
                  const isDragging = draggingKey === 'note_fields' && dragIndex === index
                  const fieldRowSpan = fieldConfig.row_span || 1
                  const fieldColSpan = fieldConfig.col_span || 1
                  return (
                    <div
                      key={fieldConfig.field}
                      draggable
                      onDragStart={() => onDragStart('note_fields', index)}
                      onDragOver={(e) => onDragOver(e, 'note_fields', index)}
                      onDragEnd={onDragEnd}
                      className={`flex flex-col gap-2 p-3 rounded-lg border cursor-grab active:cursor-grabbing transition-colors ${
                        isDragging ? 'border-brand-400 bg-brand-100 ring-2 ring-brand-300' : isCustom
                          ? 'border-purple-200 bg-purple-50'
                          : 'border-brand-200 bg-brand-50'
                      }`}
                    >
                      <div className="flex items-center gap-3">
                        <div className="text-surface-500 dark:text-surface-400 cursor-grab select-none">
                          <svg width="14" height="14" viewBox="0 0 14 14" fill="currentColor">
                            <circle cx="5" cy="2" r="1.5"/><circle cx="9" cy="2" r="1.5"/>
                            <circle cx="5" cy="7" r="1.5"/><circle cx="9" cy="7" r="1.5"/>
                            <circle cx="5" cy="12" r="1.5"/><circle cx="9" cy="12" r="1.5"/>
                          </svg>
                        </div>
                        <div className="flex-1 min-w-0">
                          {isCustom ? (
                            <input
                              type="text"
                              value={fieldConfig.label}
                              onChange={(e) => setFieldLabel(fieldConfig.field, e.target.value)}
                              placeholder="Nombre del campo..."
                              className="text-sm font-medium text-surface-900 bg-transparent border-b border-surface-300 focus:border-brand-600 outline-none w-full"
                            />
                          ) : (
                            <div className="text-sm font-medium text-surface-900">{fieldConfig.label}</div>
                          )}
                          <div className="text-xs text-surface-500">
                    {isCustom ? 'Campo personalizado' : (option?.type === 'textarea' ? 'Texto largo' : 'Texto corto')}
                            {' · '}
                            {fieldRowSpan}×{fieldColSpan}
                            {fieldRowSpan > 1 || fieldColSpan > 1 ? ` (ocupa ${fieldRowSpan} fila${fieldRowSpan>1?'s':''} × ${fieldColSpan} col${fieldColSpan>1?'s':''})` : ''}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 flex-shrink-0">
                          {fieldConfig.field === 'allergies' ? (
                            <span className="whitespace-nowrap rounded-md bg-danger-50 px-2 py-1 text-xs font-medium text-danger-700">Ancho completo</span>
                          ) : (
                            <div className="flex gap-1">
                              {LAYOUT_OPTIONS.map((lo) => {
                                const IconComp = lo.icon
                                const isActive = fieldConfig.layout === lo.value
                                return (
                                  <button
                                    key={lo.value}
                                    onClick={() => setFieldLayout(fieldConfig.field, lo.value)}
                                    title={lo.label}
                                    className={`p-1.5 rounded transition-colors ${isActive ? 'bg-brand-600 text-white' : 'bg-surface-100 text-surface-500 hover:bg-surface-200'}`}
                                  >
                                    <IconComp className="w-3.5 h-3.5" />
                                  </button>
                                )
                              })}
                            </div>
                          )}
                          {/* Row span selector */}
                          <div className="flex items-center gap-1">
                            <span className="text-xs text-surface-500">Filas:</span>
                            <select
                              value={fieldRowSpan}
                              onChange={(e) => setFieldRowSpan(fieldConfig.field, Number(e.target.value))}
                              className="text-xs border border-surface-200 rounded px-1 py-0.5 bg-white"
                            >
                              {[1, 2, 3, 4].map(n => (
                                <option key={n} value={n}>{n}</option>
                              ))}
                            </select>
                          </div>
                          {fieldConfig.field !== 'allergies' && (
                            <div className="flex items-center gap-1">
                              <span className="text-xs text-surface-500">Cols:</span>
                              <select
                                value={fieldColSpan}
                                onChange={(e) => setFieldColSpan(fieldConfig.field, Number(e.target.value))}
                                className="text-xs border border-surface-200 rounded px-1 py-0.5 bg-white"
                              >
                                {[1, 2].map(n => (
                                  <option key={n} value={n}>{n}</option>
                                ))}
                              </select>
                            </div>
                          )}
                          {/* Type selector for custom fields */}
                          {isCustom && (
                            <select
                              value={fieldConfig.type}
                              onChange={(e) => setFieldType(fieldConfig.field, e.target.value as 'input' | 'textarea')}
                              className="text-xs border border-surface-200 rounded px-1 py-0.5 bg-white"
                            >
                              <option value="input">Texto corto</option>
                              <option value="textarea">Texto largo</option>
                            </select>
                          )}
                          <label className="flex items-center gap-1 text-xs text-surface-600 cursor-pointer whitespace-nowrap">
                            <input
                              type="checkbox"
                              checked={fieldConfig.required}
                              onChange={(e) => setFieldRequired(fieldConfig.field, e.target.checked)}
                              className="w-3 h-3"
                            />
                            Obligatorio
                          </label>
                          {fieldConfig.field === 'allergies' ? (
                            <span className="whitespace-nowrap text-xs font-medium text-surface-500">Campo fijo</span>
                          ) : (
                            <button
                              onClick={() => {
                                if (isCustom) {
                                  setLayout(prev => ({ ...prev, note_fields: prev.note_fields.filter(f => f.field !== fieldConfig.field) }))
                                } else {
                                  toggleNoteField(fieldConfig.field)
                                }
                              }}
                              className="p-1 text-danger-400 hover:text-danger-600"
                              title="Quitar campo"
                            >
                              <IconX className="w-4 h-4" />
                            </button>
                          )}
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>

              {/* Unselected standard fields */}
              <div className="space-y-1 pt-2 border-t border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-1">Campos estándar disponibles</div>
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
                {NOTE_FIELD_OPTIONS.filter(o => !layout.note_fields.some(f => f.field === o.field)).length === 0 && (
                  <div className="text-xs text-surface-500 dark:text-surface-400 italic">Todos los campos estándar están activos</div>
                )}
              </div>
            </div>
          )}

          {/* Summary sections tab — selected (draggable) + unselected below */}
          {tab === 'summary' && (
            <div className="space-y-4">
              <p className="text-xs text-surface-500">
                Arrastra las secciones para reordenarlas en la pestaña "Resumen" del detalle del paciente.
              </p>
              <div className="rounded-lg border border-danger-200 bg-danger-50/60 p-3 text-sm text-danger-800 dark:border-danger-900 dark:bg-danger-950/20 dark:text-danger-200">
                Alergias y alertas clínicas aparecen siempre arriba del detalle, a todo el ancho, y no se configuran como tarjetas del resumen.
              </div>

              {/* Selected sections — draggable */}
              <div className="space-y-1">
                <div className="text-xs font-medium text-surface-700 mb-1">Secciones activas (arrastra para reordenar)</div>
                {layout.summary_sections.length === 0 && (
                  <div className="text-xs text-surface-500 dark:text-surface-400 italic">Ninguna sección seleccionada</div>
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
                      <div className="text-surface-500 dark:text-surface-400 cursor-grab select-none">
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

              <div className="rounded-lg border border-danger-200 bg-danger-50/60 p-3 text-sm text-danger-800 dark:border-danger-900 dark:bg-danger-950/20 dark:text-danger-200">
                En la ficha, alergias y alertas clínicas se mantienen en una franja fija de ancho completo sobre las pestañas.
              </div>

              <div className="p-4 bg-surface-50 rounded-lg border border-surface-200">
                <div className="text-xs font-medium text-surface-700 mb-2">Vista previa del grid del resumen</div>
                {layout.summary_sections.length === 0 ? (
                  <span className="text-xs text-surface-500 dark:text-surface-400">Ninguna sección seleccionada</span>
                ) : (
                  <div className="grid grid-cols-2 gap-2" style={{ gridAutoFlow: 'dense', gridAutoRows: 'minmax(60px, auto)' }}>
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
                          <div className="text-xs text-surface-500 dark:text-surface-400 mt-1">{rowSpan}×{colSpan}</div>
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
