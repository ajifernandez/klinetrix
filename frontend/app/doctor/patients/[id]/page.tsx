'use client'

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { getApiBase, getIntlLocale, getToken, fmtDateTime } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Card, Badge, Button, Input, Textarea, EmptyState, Modal, StatusBadge, Toggle } from '@/components/ui/components'
import { ConsentCard } from '@/components/patient/PatientAdmin'
import TanitaMeasurements from '@/components/patient/TanitaMeasurements'
import NutritionAssessments from '@/components/patient/NutritionAssessments'
import TherapyEpisodes from '@/components/patient/TherapyEpisodes'
import AudiologyAssessments from '@/components/patient/AudiologyAssessments'
import DiagnosticWorkflow from '@/components/patient/DiagnosticWorkflow'
import DentalPatient from '@/components/patient/DentalPatient'
import { useClinicConfig } from '@/lib/useClinicConfig'
import { can, useSession } from '@/lib/session'
import { useI18n } from '@/lib/i18n'
import {
  IconMail,
  IconPhone,
  IconCalendar,
  IconActivity,
  IconFileText,
  IconHome,
  IconUsers,
  IconClipboard,
  IconSearch,
  IconPlus,
  IconCheck,
  IconAlertTriangle,
  IconSettings,
  IconBarChart,
} from '@/components/ui/icons'

type ClinicalRecord = {
  id: number
  patient_id: number
  author_name?: string | null
  author_id?: number | null
  amends_id?: number | null
  amended_by?: number[]
  short_hash?: string | null
  chief_complaint?: string | null
  background?: string | null
  assessment?: string | null
  plan?: string | null
  allergies?: string | null
  medications?: string | null
  icd9?: string | null
  vitals?: string | null
  custom_fields?: Record<string, string> | null
  created_at: string
}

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

type Patient = {
  id: number
  full_name?: string | null
  email: string
  phone?: string | null
  phone_secondary?: string | null
  email_delivery_status?: string
  email_bounced_at?: string | null
  email_complained_at?: string | null
  email_suppressed_at?: string | null
  email_suppression_reason?: string | null
  email_is_suppressed?: boolean
  created_at: string
  has_data_processing_consent?: boolean
}

type TabKey = 'summary' | 'notes' | 'tanita' | 'nutrition' | 'therapy' | 'audiology' | 'diagnostics' | 'dental'
type LayoutTabKey = 'summary' | 'notes'

const tabs: { key: TabKey; label: string; icon: any }[] = [
  { key: 'summary', label: 'Resumen', icon: IconActivity },
  { key: 'notes', label: 'Notas clínicas', icon: IconClipboard },
  { key: 'tanita', label: 'Tanita', icon: IconBarChart },
  { key: 'nutrition', label: 'Nutrición', icon: IconActivity },
  { key: 'therapy', label: 'Terapias', icon: IconActivity },
  { key: 'audiology', label: 'Audiología', icon: IconActivity },
  { key: 'diagnostics', label: 'Diagnóstico', icon: IconActivity },
  { key: 'dental', label: 'Odontología', icon: IconActivity },
]
const layoutTabs = tabs.filter((tab) => !['tanita', 'nutrition', 'therapy', 'audiology', 'diagnostics', 'dental'].includes(tab.key)) as {
  key: LayoutTabKey
  label: string
  icon: any
}[]

// ─── Specialty layout types ──────────────────────────────────────────────────

interface SummarySection {
  type: string
  label: string
  col_span?: number
  visible?: boolean
  width?: 'full' | 'half'
}

interface NoteField {
  field: string
  label: string
  required: boolean
  type: 'input' | 'textarea'
  layout?: 'full' | 'half' | 'third'
  row_span?: number
  col_span?: number
  is_custom?: boolean
  visible?: boolean
  width?: 'full' | 'half' | 'third'
}

interface LayoutConfig {
  summary_sections: SummarySection[]
  note_fields: NoteField[]
}

interface LayoutPreferenceItem {
  key: string
  visible: boolean
  width: 'full' | 'half' | 'third'
}

interface LayoutPreferences {
  summary_sections: LayoutPreferenceItem[]
  note_fields: LayoutPreferenceItem[]
}

const DEFAULT_LAYOUT: LayoutConfig = {
  summary_sections: [
    { type: 'antecedentes', label: 'Antecedentes clínicos' },
    { type: 'medications', label: 'Medicación actual' },
    { type: 'stats', label: 'Estadísticas' },
  ],
  note_fields: [
    { field: 'chief_complaint', label: 'Motivo de consulta', required: true, type: 'textarea', layout: 'full' },
    { field: 'vitals', label: 'Signos vitales', required: false, type: 'input', layout: 'half' },
    { field: 'allergies', label: 'Alergias', required: false, type: 'textarea', layout: 'full' },
    { field: 'medications', label: 'Medicación', required: false, type: 'textarea', layout: 'full' },
    { field: 'background', label: 'Antecedentes', required: false, type: 'textarea', layout: 'full' },
    { field: 'assessment', label: 'Valoración', required: false, type: 'textarea', layout: 'full' },
    { field: 'plan', label: 'Plan de tratamiento', required: false, type: 'textarea', layout: 'full' },
  ],
}

function normalizeNoteFields(fields: NoteField[] = []): NoteField[] {
  const normalized = fields.map((field) => (
    field.field === 'allergies'
      ? { ...field, type: 'textarea' as const, layout: 'full' as const, col_span: 2 }
      : field
  ))
  if (!normalized.some((field) => field.field === 'allergies')) {
    normalized.splice(1, 0, DEFAULT_LAYOUT.note_fields.find((field) => field.field === 'allergies')!)
  }
  return normalized
}

function applyLayoutPreferences(layout: LayoutConfig, preferences: LayoutPreferences | null): LayoutConfig {
  const summaryPreferences = new Map<string, LayoutPreferenceItem & { index: number }>(
    (preferences?.summary_sections || []).map((item, index) => [item.key, { ...item, index }])
  )
  const notePreferences = new Map<string, LayoutPreferenceItem & { index: number }>(
    (preferences?.note_fields || []).map((item, index) => [item.key, { ...item, index }])
  )

  const summarySections = layout.summary_sections
    .filter((section) => !['alerts', 'allergies'].includes(section.type))
    .map((section, index) => {
      const preference = summaryPreferences.get(section.type)
      return {
        ...section,
        visible: preference?.visible ?? true,
        width: (preference?.width === 'full' || preference?.width === 'half'
          ? preference.width
          : section.col_span === 2 ? 'full' : 'half') as 'full' | 'half',
        layoutOrder: preference?.index ?? index,
      }
    })
    .sort((a, b) => a.layoutOrder - b.layoutOrder)
    .map(({ layoutOrder: _layoutOrder, ...section }) => section)

  const noteFields = normalizeNoteFields(layout.note_fields)
    .map((field, index) => {
      const preference = notePreferences.get(field.field)
      const allergyField = field.field === 'allergies'
      const defaultWidth = field.layout === 'full' || field.col_span === 2
        ? 'full'
        : field.layout === 'third' ? 'third' : 'half'
      return {
        ...field,
        visible: allergyField || field.required ? true : preference?.visible ?? true,
        width: allergyField
          ? 'full' as const
          : preference?.width || defaultWidth,
        layoutOrder: preference?.index ?? index,
      }
    })
    .sort((a, b) => a.layoutOrder - b.layoutOrder)
    .map(({ layoutOrder: _layoutOrder, ...field }) => field)

  return { summary_sections: summarySections, note_fields: noteFields }
}

function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString(getIntlLocale())
}

function RecentVisits({ patientId, apiBase }: { patientId: string; apiBase: string }) {
  const [visits, setVisits] = useState<any[] | null>(null)
  useEffect(() => {
    const token = getToken()
    if (!token) return
    fetch(`${apiBase}/doctor/patients/${patientId}/summary`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then(r => r.ok ? r.json() : null)
      .then(data => setVisits(data?.recent_visits || []))
      .catch(() => setVisits([]))
  }, [apiBase, patientId])
  return (
    <Card>
      <h3 className="text-base font-semibold text-surface-900 mb-4">Últimas visitas</h3>
      {visits === null ? (
        <p className="text-sm text-surface-500">Cargando...</p>
      ) : visits.length === 0 ? (
        <p className="text-sm text-surface-500">Sin visitas registradas.</p>
      ) : (
        <div className="space-y-2">
          {visits.map((v) => (
            <div key={v.id} className="flex items-center justify-between text-sm text-surface-600">
              <span>{fmtDateTime(v.scheduled_at)}</span>
              <StatusBadge status={v.status} />
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}

export default function DoctorPatientDetailPage() {
  useI18n()
  const clinicConfig = useClinicConfig()
  const { session } = useSession()
  const hasClinicalNotes = clinicConfig.isEnabled('clinical_notes')
  const canManageBilling = can(session, 'billing.manage')
  const router = useRouter()
  const params = useParams()
  const patientId = params?.id as string
  const apiBase = getApiBase()

  const [loadingPatient, setLoadingPatient] = useState(true)
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [patient, setPatient] = useState<Patient | null>(null)
  const [history, setHistory] = useState<ClinicalRecord[]>([])
  const [q, setQ] = useState('')
  const [activeTab, setActiveTab] = useState<TabKey>('summary')
  const [canReadClinical, setCanReadClinical] = useState(false)
  const [canWriteClinical, setCanWriteClinical] = useState(false)
  const [selectedNoteId, setSelectedNoteId] = useState<number | null>(null)
  const tabQueryApplied = useRef(false)
  const tabIsEnabled = useCallback((key: TabKey) => {
    if (key === 'notes') return hasClinicalNotes
    if (key === 'tanita') return hasClinicalNotes || clinicConfig.isEnabled('tanita_measurements')
    if (key === 'nutrition') return clinicConfig.isEnabled('nutrition_followup')
    if (key === 'therapy') return clinicConfig.isEnabled('therapy_management')
      && clinicConfig.clinicSpecialties.some((specialty) => ['speech_therapy', 'occupational_therapy', 'chiropractic'].includes(specialty))
    if (key === 'audiology') return clinicConfig.isEnabled('audiology_assessments')
      && clinicConfig.clinicSpecialties.includes('audiology')
    if (key === 'diagnostics') return clinicConfig.isEnabled('diagnostic_workflow')
      && clinicConfig.clinicSpecialties.includes('ambulatory_diagnostics')
    if (key === 'dental') return clinicConfig.isEnabled('odontogram')
    return true
  }, [clinicConfig.isEnabled, hasClinicalNotes])
  useEffect(() => {
    if (clinicConfig.loading || tabQueryApplied.current) return
    tabQueryApplied.current = true
    const t = new URLSearchParams(window.location.search).get('tab') as TabKey | null
    if (t && ['summary', 'notes', 'tanita', 'nutrition', 'therapy', 'audiology', 'diagnostics', 'dental'].includes(t) && tabIsEnabled(t)) setActiveTab(t)
  }, [clinicConfig.loading, tabIsEnabled])
  useEffect(() => {
    if (!clinicConfig.loading && !tabIsEnabled(activeTab)) setActiveTab('summary')
  }, [activeTab, clinicConfig.loading, tabIsEnabled])
  const [showNewNote, setShowNewNote] = useState(false)
  const [createForm, setCreateForm] = useState({
    chief_complaint: '',
    background: '',
    assessment: '',
    plan: '',
    allergies: '',
    medications: '',
    icd9: '',
    vitals: '',
  })
  const [customFieldValues, setCustomFieldValues] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [noteSaveError, setNoteSaveError] = useState<string | null>(null)
  const [noteValidationAttempted, setNoteValidationAttempted] = useState(false)
  const [templates, setTemplates] = useState<ClinicalTemplate[]>([])
  const [amending, setAmending] = useState<ClinicalRecord | null>(null)   // note being corrected (notes are append-only)
  const [integrity, setIntegrity] = useState<{ checked: number; valid: boolean; broken: number[]; legacy_unsigned: number } | null>(null)
  const [impersonationInfo, setImpersonationInfo] = useState<{
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
  } | null>(null)

  // Specialty-aware layout
  const [doctorSpecialty, setDoctorSpecialty] = useState<string | null>(null)
  const [layoutConfig, setLayoutConfig] = useState<LayoutConfig>(DEFAULT_LAYOUT)
  const [specialtyLayoutConfig, setSpecialtyLayoutConfig] = useState<LayoutConfig>(DEFAULT_LAYOUT)
  const [layoutEditorOpen, setLayoutEditorOpen] = useState(false)
  const [layoutEditorTab, setLayoutEditorTab] = useState<LayoutTabKey>('summary')
  const [savingLayout, setSavingLayout] = useState(false)
  const [layoutSaveMessage, setLayoutSaveMessage] = useState('')

  const loadPatient = async () => {
    const token = getToken()
    if (!token) { router.push('/login'); return }
    try {
      const res = await fetch(`${apiBase}/doctor/patients`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.status === 401) { localStorage.removeItem('doctor_token'); router.push('/login'); return }
      if (!res.ok) throw new Error('Error cargando paciente')
      const patients = (await res.json()) as Patient[]
      const found = patients.find((p) => p.id === Number(patientId))
      if (!found) throw new Error('Paciente no encontrado')
      setPatient(found)
    } catch (e: any) { setError(e?.message || 'Error cargando paciente') }
    finally { setLoadingPatient(false) }
  }

  const loadHistory = async () => {
    const token = getToken()
    if (!token) { router.push('/login'); return }
    try {
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.status === 401) { localStorage.removeItem('doctor_token'); router.push('/login'); return }
      if (!res.ok) throw new Error('Error cargando historia')
      setHistory((await res.json()) as ClinicalRecord[])
    } catch (e: any) { setError(e?.message || 'Error cargando historia') }
    finally { setLoadingHistory(false) }
  }

  const loadTemplates = async (specialty?: string) => {
    const token = getToken()
    if (!token) return
    try {
      const url = specialty
        ? `${apiBase}/templates?specialty=${encodeURIComponent(specialty)}`
        : `${apiBase}/templates`
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) setTemplates((await res.json()) as ClinicalTemplate[])
    } catch { /* ignore */ }
  }

  const loadLayoutConfig = async (specialty?: string) => {
    const token = getToken()
    if (!token) return
    let baseLayout = DEFAULT_LAYOUT
    try {
      if (specialty) {
        const res = await fetch(`${apiBase}/templates/specialty-profiles/${encodeURIComponent(specialty)}`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        if (res.ok) {
          const data = await res.json()
          if (data.layout_config) {
            baseLayout = {
              summary_sections: Array.isArray(data.layout_config.summary_sections)
                ? data.layout_config.summary_sections
                : DEFAULT_LAYOUT.summary_sections,
              note_fields: normalizeNoteFields(
                Array.isArray(data.layout_config.note_fields) ? data.layout_config.note_fields : DEFAULT_LAYOUT.note_fields
              ),
            }
          }
        }
      }
    } catch { /* fallback to DEFAULT_LAYOUT */ }
    setSpecialtyLayoutConfig(baseLayout)
    try {
      const res = await fetch(`${apiBase}/templates/view-preferences`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      const data = res.ok ? await res.json() : null
      setLayoutConfig(applyLayoutPreferences(baseLayout, data?.preferences || null))
    } catch {
      setLayoutConfig(applyLayoutPreferences(baseLayout, null))
    }
  }

  useEffect(() => {
    if (!patientId || clinicConfig.loading) return
    const info = localStorage.getItem('impersonation_info')
    if (info) {
      try {
        const parsed = JSON.parse(info)
        setImpersonationInfo({
          impersonatorEmail: parsed.impersonator_email,
          targetEmail: parsed.target_user_email,
          startedAt: parsed.started_at,
        })
      } catch { /* ignore */ }
    }
    loadPatient()
    if (hasClinicalNotes) loadHistory()
    else {
      setHistory([])
      setLoadingHistory(false)
    }

    // Load doctor's specialty and layout config
    const token = getToken()
    if (token) {
      fetch(`${apiBase}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
        .then(r => r.ok ? r.json() : null)
        .then(data => {
          setCanReadClinical(Boolean(data?.is_superuser || data?.permissions?.includes('clinical.read')))
          setCanWriteClinical(Boolean(data?.is_superuser || data?.permissions?.includes('clinical.write')))
          if (hasClinicalNotes && data?.specialty) {
            setDoctorSpecialty(data.specialty)
            loadLayoutConfig(data.specialty)
            loadTemplates(data.specialty)
          } else if (hasClinicalNotes) {
            loadTemplates()
            loadLayoutConfig()
          }
        })
        .catch(() => loadTemplates())
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [patientId, clinicConfig.loading, clinicConfig.isEnabled, hasClinicalNotes])

  const filteredHistory = useMemo(() => {
    if (!q.trim()) return history
    const s = q.trim().toLowerCase()
    return history.filter((r) =>
      (r.chief_complaint || '').toLowerCase().includes(s) ||
      (r.background || '').toLowerCase().includes(s) ||
      (r.assessment || '').toLowerCase().includes(s) ||
      (r.plan || '').toLowerCase().includes(s)
    )
  }, [history, q])

  const selectedNote = history.find((record) => record.id === selectedNoteId) || null
  const selectedNoteFields = selectedNote ? [
    { label: 'Motivo de consulta', value: selectedNote.chief_complaint, alert: false },
    { label: 'Antecedentes', value: selectedNote.background, alert: false },
    { label: 'Valoración', value: selectedNote.assessment, alert: false },
    { label: 'Plan', value: selectedNote.plan, alert: false },
    { label: 'Alergias documentadas', value: selectedNote.allergies, alert: true },
    { label: 'Medicación', value: selectedNote.medications, alert: false },
    { label: 'Signos vitales', value: selectedNote.vitals, alert: false },
    { label: 'Código ICD-9', value: selectedNote.icd9, alert: false },
    ...Object.entries(selectedNote.custom_fields || {}).map(([label, value]) => ({ label, value, alert: false })),
  ].filter((field) => Boolean(field.value?.trim())) : []

  const allergyTerms = useMemo(() => {
    const values = history.flatMap((record) =>
      (record.allergies || '').split(',').map((allergy) => allergy.trim()).filter(Boolean)
    )
    return Array.from(new Set(values))
  }, [history])

  const visibleSummarySections = useMemo(
    () => layoutConfig.summary_sections.filter((section) => section.visible !== false),
    [layoutConfig.summary_sections]
  )
  const visibleNoteFields = useMemo(
    () => layoutConfig.note_fields.filter((field) => field.visible !== false),
    [layoutConfig.note_fields]
  )

  const moveLayoutItem = (group: 'summary_sections' | 'note_fields', index: number, direction: -1 | 1) => {
    setLayoutConfig((current) => {
      const items = group === 'summary_sections' ? [...current.summary_sections] : [...current.note_fields]
      const nextIndex = index + direction
      if (nextIndex < 0 || nextIndex >= items.length) return current
      ;[items[index], items[nextIndex]] = [items[nextIndex], items[index]]
      return group === 'summary_sections'
        ? { ...current, summary_sections: items as SummarySection[] }
        : { ...current, note_fields: items as NoteField[] }
    })
  }

  const setLayoutItemVisibility = (group: 'summary_sections' | 'note_fields', key: string, visible: boolean) => {
    setLayoutConfig((current) => group === 'summary_sections'
      ? {
        ...current,
        summary_sections: current.summary_sections.map((section) =>
          section.type === key ? { ...section, visible } : section
        ),
      }
      : {
        ...current,
        note_fields: current.note_fields.map((field) =>
          field.field === key ? { ...field, visible } : field
        ),
      })
  }

  const setLayoutItemWidth = (
    group: 'summary_sections' | 'note_fields',
    key: string,
    width: 'full' | 'half' | 'third'
  ) => {
    setLayoutConfig((current) => group === 'summary_sections'
      ? {
        ...current,
        summary_sections: current.summary_sections.map((section) =>
          section.type === key ? { ...section, width: width === 'third' ? 'half' : width } : section
        ),
      }
      : {
        ...current,
        note_fields: current.note_fields.map((field) =>
          field.field === key ? { ...field, width } : field
        ),
      })
  }

  const saveLayoutPreferences = async () => {
    const token = getToken()
    if (!token) { router.push('/login'); return }
    setSavingLayout(true)
    setLayoutSaveMessage('')
    const preferences: LayoutPreferences = {
      summary_sections: layoutConfig.summary_sections.map((section) => ({
        key: section.type,
        visible: section.visible !== false,
        width: section.width || (section.col_span === 2 ? 'full' : 'half'),
      })),
      note_fields: layoutConfig.note_fields.map((field) => ({
        key: field.field,
        visible: field.visible !== false,
        width: field.field === 'allergies' ? 'full' : field.width || field.layout || 'full',
      })),
    }
    try {
      const response = await fetch(`${apiBase}/templates/view-preferences`, {
        method: 'PUT',
        headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
        body: JSON.stringify(preferences),
      })
      if (!response.ok) throw new Error('No se pudo guardar la disposición')
      const data = await response.json()
      setLayoutConfig(applyLayoutPreferences(specialtyLayoutConfig, data.preferences))
      setLayoutSaveMessage('Disposición guardada para tu clínica')
    } catch (saveError: any) {
      setLayoutSaveMessage(saveError?.message || 'No se pudo guardar la disposición')
    } finally {
      setSavingLayout(false)
    }
  }

  const resetLayoutPreferences = async () => {
    const token = getToken()
    if (!token) { router.push('/login'); return }
    setSavingLayout(true)
    setLayoutSaveMessage('')
    try {
      const response = await fetch(`${apiBase}/templates/view-preferences`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!response.ok) throw new Error('No se pudo restablecer la disposición')
      setLayoutConfig(applyLayoutPreferences(specialtyLayoutConfig, null))
      setLayoutSaveMessage('Disposición restablecida al perfil de especialidad')
    } catch (resetError: any) {
      setLayoutSaveMessage(resetError?.message || 'No se pudo restablecer la disposición')
    } finally {
      setSavingLayout(false)
    }
  }

  const applyTemplate = (t: ClinicalTemplate) => {
    setNoteSaveError(null)
    setCreateForm({
      chief_complaint: t.chief_complaint || '',
      background: t.background || '',
      assessment: t.assessment || '',
      plan: t.plan || '',
      allergies: t.allergies || '',
      medications: t.medications || '',
      icd9: '',
      vitals: '',
    })
  }

  const handleCreate = async () => {
    setNoteSaveError(null)
    setNoteValidationAttempted(true)
    const missingRequiredFields = visibleNoteFields.filter((field) => {
      if (!field.required) return false
      const isCustom = field.is_custom || !Object.prototype.hasOwnProperty.call(createForm, field.field)
      const value = isCustom
        ? customFieldValues[field.field]
        : createForm[field.field as keyof typeof createForm]
      return !value?.trim()
    })
    if (missingRequiredFields.length > 0) {
      setNoteSaveError(`Completa los campos obligatorios: ${missingRequiredFields.map((field) => field.label).join(', ')}.`)
      document.getElementById(`clinical-note-field-${missingRequiredFields[0].field}`)?.focus()
      return
    }
    const token = getToken()
    if (!token) { router.push('/login'); return }
    setSaving(true)
    try {
      const payload: Record<string, any> = Object.fromEntries(
        Object.entries(createForm).filter(([_, v]) => v.trim() !== '')
      )
      // Add custom fields
      const customFields: Record<string, string> = {}
      layoutConfig.note_fields.filter(f => f.is_custom).forEach(f => {
        const val = customFieldValues[f.field] || ''
        if (val.trim()) customFields[f.field] = val.trim()
      })
      if (Object.keys(customFields).length > 0) {
        payload.custom_fields = customFields
      }
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(amending ? { ...payload, amends_id: amending.id } : payload),
      })
      const responseBody = await res.json().catch(() => null)
      if (!res.ok) {
        if (res.status === 422) {
          const invalidFields = Array.isArray(responseBody?.detail)
            ? responseBody.detail.map((issue: { loc?: unknown[] }) => {
              const fieldKey = [...(issue.loc || [])].reverse().find((part) => typeof part === 'string')
              return visibleNoteFields.find((field) => field.field === fieldKey)?.label
            }).filter((label: string | undefined): label is string => Boolean(label))
            : []
          const uniqueInvalidFields = [...new Set(invalidFields)]
          setNoteSaveError(uniqueInvalidFields.length > 0
            ? `No se pudo guardar la nota. Revisa: ${uniqueInvalidFields.join(', ')}.`
            : 'No se pudo guardar la nota. Revisa los campos obligatorios y vuelve a intentarlo.')
        } else if (res.status === 403 && typeof responseBody?.detail === 'string') {
          setNoteSaveError(responseBody.detail)
        } else {
          setNoteSaveError('No se pudo guardar la nota. Inténtalo de nuevo.')
        }
        return
      }
      const createdRecord = responseBody
      setSelectedNoteId(typeof createdRecord?.id === 'number' ? createdRecord.id : null)
      await loadHistory()
      setAmending(null)
      setShowNewNote(false)
      setCustomFieldValues({})
      setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
      setNoteSaveError(null)
      setNoteValidationAttempted(false)
    } catch {
      setNoteSaveError('No se pudo conectar. El borrador sigue disponible; comprueba la conexión e inténtalo de nuevo.')
    }
    finally { setSaving(false) }
  }

  // Clinical notes are append-only: a mistake is fixed by a NEW note that points at the original
  const startCorrection = (record: ClinicalRecord) => {
    setAmending(record)
    setCreateForm({
      chief_complaint: record.chief_complaint || '', background: record.background || '', assessment: record.assessment || '',
      plan: record.plan || '', allergies: record.allergies || '', medications: record.medications || '', icd9: '', vitals: '',
    })
    setCustomFieldValues(record.custom_fields || {})
    setNoteSaveError(null)
    setNoteValidationAttempted(false)
    setShowNewNote(true)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const cancelNoteForm = () => {
    setShowNewNote(false)
    setAmending(null)
    setCustomFieldValues({})
    setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
    setNoteSaveError(null)
    setNoteValidationAttempted(false)
  }

  const verifyIntegrity = async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history/verify`, { headers: { Authorization: `Bearer ${token}` } })
      if (res.ok) setIntegrity(await res.json())
    } catch { /* ignore */ }
  }

  const exportHistory = async () => {
    if (!patient) return
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/pdf/patients/${patientId}/history/pdf`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) throw new Error(await res.text())
      const blob = await res.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `historia_${patient.full_name || patient.email}_${new Date().toISOString().split('T')[0]}.pdf`
      a.click()
      URL.revokeObjectURL(url)
    } catch (e: any) { setError(e?.message || 'Error exportando historia') }
  }

  const handleStopImpersonation = async () => {
    const token = getToken()
    if (!token) return
    try {
      await fetch(`${apiBase}/impersonation/stop-impersonation`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    } catch { /* ignore */ }
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    setImpersonationInfo(null)
    window.location.href = '/superadmin'
  }

  const logout = () => {
    if (impersonationInfo) {
      handleStopImpersonation()
    } else {
      localStorage.removeItem('doctor_token')
      localStorage.removeItem('impersonation_token')
      localStorage.removeItem('impersonation_info')
      router.push('/login')
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/doctor', icon: IconHome },
    { label: 'Agenda', href: '/doctor/agenda', icon: IconCalendar },
    { label: 'Pacientes', href: '/doctor/patients', icon: IconUsers, active: true },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
  ]

  const isLoading = loadingPatient || loadingHistory
  if (isLoading) {
    return (
      <SidebarLayout title="Historia Clínica" subtitle="Cargando..." navItems={navItems} onLogout={logout}>
        <div className="flex items-center justify-center py-12">
          <div className="animate-spin rounded-full h-8 w-8 border-2 border-brand-600 border-t-transparent"></div>
        </div>
      </SidebarLayout>
    )
  }

  if (!patient) {
    return (
      <SidebarLayout title="Historia Clínica" subtitle="Paciente no encontrado" navItems={navItems} onLogout={logout}>
        <EmptyState title="Paciente no encontrado" description="No se ha podido cargar la información del paciente." />
      </SidebarLayout>
    )
  }

  return (
    <SidebarLayout
      title="Historia Clínica"
      subtitle={patient.full_name || patient.email}
      navItems={navItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
    >
      {error && (
        <div className="rounded-lg bg-danger-50 border border-danger-200 px-4 py-3 text-sm text-danger-700 mb-4">
          {error}
        </div>
      )}

      {/* Patient Filiation Bar */}
      <Card className="mb-6">
        <div className="flex items-center gap-6">
          <div className="w-16 h-16 rounded-xl bg-brand-100 flex items-center justify-center text-brand-700 text-xl font-bold">
            {(patient.full_name || patient.email)[0]?.toUpperCase()}
          </div>
          <div className="flex-1">
            <h2 className="text-lg font-semibold text-surface-900">{patient.full_name || 'Sin nombre'}</h2>
            <div className="flex flex-wrap gap-4 mt-2 text-sm text-surface-500">
              <span className="flex items-center gap-1.5">
                <IconMail className="w-4 h-4" /> {patient.email}
              </span>
              {patient.phone && (
                <span className="flex items-center gap-1.5">
                  <IconPhone className="w-4 h-4" /> {patient.phone}
                </span>
              )}
              {patient.phone_secondary && (
                <span className="flex items-center gap-1.5">
                  <IconPhone className="w-4 h-4" /> Secundario: {patient.phone_secondary}
                </span>
              )}
              <span className="flex items-center gap-1.5">
                <IconCalendar className="w-4 h-4" /> Registrado {new Date(patient.created_at).toLocaleDateString(getIntlLocale())}
              </span>
            </div>
            {patient.email_is_suppressed && (
              <Alert variant="error" className="mt-4">
                {patient.email_suppression_reason === 'spam_complaint'
                  ? 'El paciente marcó este correo como no deseado. No vuelvas a enviar a esa dirección sin consentimiento renovado.'
                  : 'El email actual rebotó permanentemente. Confirma o corrige la dirección con el paciente antes de solicitar otro envío.'}
              </Alert>
            )}
          </div>
          <div className="flex items-center gap-3">
            <Badge variant="info">{history.length} notas</Badge>
          </div>
        </div>
      </Card>

      <section
        data-testid="patient-clinical-priority"
        aria-labelledby="patient-clinical-priority-heading"
        className="w-full mb-6 rounded-xl border border-danger-200 bg-danger-50/60 p-4 dark:border-danger-900 dark:bg-danger-950/20"
      >
        <div className="flex items-start gap-3">
          <div className="mt-0.5 rounded-lg bg-danger-100 p-2 text-danger-700 dark:bg-danger-900/50 dark:text-danger-200">
            <IconAlertTriangle className="h-5 w-5" />
          </div>
          <div className="min-w-0 flex-1">
            <h2 id="patient-clinical-priority-heading" className="text-base font-semibold text-surface-900 dark:text-surface-100">
              Alergias y alertas clínicas
            </h2>
            <p className="mt-1 text-sm text-surface-600 dark:text-surface-300">
              {allergyTerms.length > 0
                ? 'Alergias recopiladas de las notas clínicas registradas. Confirma su vigencia antes de prescribir.'
                : 'No constan alergias en las notas disponibles. Confirma esta información con el paciente antes de prescribir.'}
            </p>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-1 gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(16rem,0.65fr)]">
          <div className="min-w-0 rounded-lg border border-danger-100 bg-white/80 p-3 dark:border-danger-900/70 dark:bg-surface-900/50">
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-surface-600 dark:text-surface-300">Alergias documentadas</h3>
            {allergyTerms.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {allergyTerms.map((allergy) => (
                  <Badge key={allergy} variant="danger">{allergy}</Badge>
                ))}
              </div>
            ) : (
              <p className="text-sm text-surface-500 dark:text-surface-400">Sin alergias documentadas.</p>
            )}
          </div>
          <aside className="rounded-lg border border-warning-200 bg-warning-50/70 p-3 dark:border-warning-900/70 dark:bg-warning-950/20">
            <h3 className="text-sm font-semibold text-warning-900 dark:text-warning-200">Antes de atender</h3>
            <p className="mt-1 text-sm text-warning-800 dark:text-warning-300">
              Confirma alergias y alertas con el paciente; esta vista resume únicamente lo registrado en sus notas.
            </p>
          </aside>
        </div>
      </section>

      {/* Tabs + Quick Actions */}
      <div className="flex items-center justify-between gap-4 mb-6 border-b border-surface-200">
        <div className="flex items-center gap-1 overflow-x-auto">
          {tabs.filter((tab) => tabIsEnabled(tab.key)).map((tab) => {
            const Icon = tab.icon
            const isActive = activeTab === tab.key
            return (
              <button
                data-testid={tab.key === 'notes' ? 'patient-detail-tabs' : undefined}
                key={tab.key}
                onClick={() => setActiveTab(tab.key)}
                className={`flex items-center gap-2 px-4 py-3 text-sm font-medium border-b-2 transition-colors whitespace-nowrap ${
                  isActive
                    ? 'border-brand-600 text-brand-600'
                    : 'border-transparent text-surface-500 hover:text-surface-700'
                }`}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            )
          })}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          {hasClinicalNotes && <Button variant="secondary" size="sm" onClick={() => { setLayoutEditorOpen(true); setLayoutSaveMessage('') }}>
            <IconSettings className="w-4 h-4" />
            Personalizar vista
          </Button>}
          {hasClinicalNotes && <Button variant="secondary" size="sm" onClick={() => setActiveTab('notes')}>
            <IconClipboard className="w-4 h-4" />
            Historial
          </Button>}
          {hasClinicalNotes && <Button variant="secondary" size="sm" onClick={exportHistory}>
            <IconFileText className="w-4 h-4" />
            PDF
          </Button>}
        </div>
      </div>
      {layoutSaveMessage && (
        <p role="status" className="mb-4 text-sm text-surface-600 dark:text-surface-300">{layoutSaveMessage}</p>
      )}

      <Modal
        open={layoutEditorOpen}
        onClose={() => setLayoutEditorOpen(false)}
        title="Personalizar ficha clínica"
        size="xl"
      >
        <p className="mb-4 text-sm text-surface-600 dark:text-surface-300">
          Ordena las cajas, ajusta su anchura y oculta las secciones opcionales. La configuración se guarda solo para ti en esta clínica.
          Las alertas de alergias y los campos obligatorios permanecen visibles.
        </p>
        <div role="tablist" aria-label="Secciones de la ficha" className="mb-4 flex gap-2 border-b border-surface-200 dark:border-surface-700">
          {layoutTabs.map((tab) => (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={layoutEditorTab === tab.key}
              onClick={() => setLayoutEditorTab(tab.key)}
              className={`border-b-2 px-3 py-2 text-sm font-medium ${layoutEditorTab === tab.key ? 'border-brand-600 text-brand-700 dark:text-brand-300' : 'border-transparent text-surface-500 hover:text-surface-700 dark:hover:text-surface-200'}`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {layoutEditorTab === 'summary' ? (
          <div className="space-y-3" data-testid="layout-preferences-summary">
            {layoutConfig.summary_sections.map((section, index) => {
              const visibleCount = layoutConfig.summary_sections.filter((item) => item.visible !== false).length
              return (
                <div key={section.type} data-testid={`layout-item-${section.type}`} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-surface-200 p-3 dark:border-surface-700">
                  <div className="min-w-36 flex-1">
                    <span className="text-sm font-medium text-surface-800 dark:text-surface-100">{section.label}</span>
                    <span className="ml-2 text-xs text-surface-500">Posición {index + 1}</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button type="button" aria-label={`Subir ${section.label}`} disabled={index === 0} onClick={() => moveLayoutItem('summary_sections', index, -1)} className="rounded border border-surface-300 px-2 py-1 text-sm disabled:opacity-40 dark:border-surface-600">↑</button>
                    <button type="button" aria-label={`Bajar ${section.label}`} disabled={index === layoutConfig.summary_sections.length - 1} onClick={() => moveLayoutItem('summary_sections', index, 1)} className="rounded border border-surface-300 px-2 py-1 text-sm disabled:opacity-40 dark:border-surface-600">↓</button>
                    <label className="flex items-center gap-2 text-xs text-surface-600 dark:text-surface-300">
                      Visible
                      <Toggle
                        checked={section.visible !== false}
                        onChange={(value) => setLayoutItemVisibility('summary_sections', section.type, value)}
                        disabled={section.visible !== false && visibleCount <= 1}
                        label={`Mostrar ${section.label}`}
                      />
                    </label>
                    <select
                      aria-label={`Anchura ${section.label}`}
                      value={section.width || 'half'}
                      onChange={(event) => setLayoutItemWidth('summary_sections', section.type, event.target.value as 'full' | 'half')}
                      className="rounded-lg border border-surface-300 bg-white px-2 py-1.5 text-xs text-surface-700 dark:border-surface-600 dark:bg-surface-800 dark:text-surface-200"
                    >
                      <option value="half">Media anchura</option>
                      <option value="full">Todo el ancho</option>
                    </select>
                  </div>
                </div>
              )
            })}
            {layoutConfig.summary_sections.length === 0 && <p className="text-sm text-surface-500">No hay cajas de resumen configuradas para esta especialidad.</p>}
          </div>
        ) : (
          <div className="space-y-3" data-testid="layout-preferences-notes">
            {layoutConfig.note_fields.map((field, index) => {
              const isRequired = field.required || field.field === 'chief_complaint' || field.field === 'allergies'
              return (
                <div key={field.field} data-testid={`layout-item-${field.field}`} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-surface-200 p-3 dark:border-surface-700">
                  <div className="min-w-36 flex-1">
                    <span className="text-sm font-medium text-surface-800 dark:text-surface-100">{field.label}</span>
                    {isRequired && <span className="ml-2 text-xs text-warning-700 dark:text-warning-300">Siempre visible</span>}
                    {!isRequired && <span className="ml-2 text-xs text-surface-500">Posición {index + 1}</span>}
                  </div>
                  <div className="flex items-center gap-2">
                    <button type="button" aria-label={`Subir ${field.label}`} disabled={index === 0} onClick={() => moveLayoutItem('note_fields', index, -1)} className="rounded border border-surface-300 px-2 py-1 text-sm disabled:opacity-40 dark:border-surface-600">↑</button>
                    <button type="button" aria-label={`Bajar ${field.label}`} disabled={index === layoutConfig.note_fields.length - 1} onClick={() => moveLayoutItem('note_fields', index, 1)} className="rounded border border-surface-300 px-2 py-1 text-sm disabled:opacity-40 dark:border-surface-600">↓</button>
                    <label className="flex items-center gap-2 text-xs text-surface-600 dark:text-surface-300">
                      Visible
                      <Toggle
                        checked={field.visible !== false}
                        onChange={(value) => setLayoutItemVisibility('note_fields', field.field, value)}
                        disabled={isRequired}
                        label={`Mostrar ${field.label}`}
                      />
                    </label>
                    <select
                      aria-label={`Anchura ${field.label}`}
                      value={field.width || field.layout || 'full'}
                      disabled={field.field === 'allergies'}
                      onChange={(event) => setLayoutItemWidth('note_fields', field.field, event.target.value as 'full' | 'half' | 'third')}
                      className="rounded-lg border border-surface-300 bg-white px-2 py-1.5 text-xs text-surface-700 disabled:opacity-50 dark:border-surface-600 dark:bg-surface-800 dark:text-surface-200"
                    >
                      <option value="full">Todo el ancho</option>
                      <option value="half">Media anchura</option>
                      <option value="third">Un tercio</option>
                    </select>
                  </div>
                </div>
              )
            })}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-surface-200 pt-4 dark:border-surface-700">
          <Button variant="secondary" size="sm" onClick={resetLayoutPreferences} disabled={savingLayout}>
            Restablecer perfil de especialidad
          </Button>
          <div className="flex gap-2">
            <Button variant="secondary" size="sm" onClick={() => setLayoutEditorOpen(false)} disabled={savingLayout}>Cancelar</Button>
            <Button variant="primary" size="sm" onClick={saveLayoutPreferences} disabled={savingLayout}>
              {savingLayout ? 'Guardando…' : 'Guardar disposición'}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Tab Content */}
      {activeTab === 'summary' && (
        <div className="space-y-6">
          {/* Grid layout for summary sections */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6" style={{ gridAutoFlow: 'dense', gridAutoRows: 'minmax(0, auto)' }}>
            {visibleSummarySections.length === 0 ? (
              <p data-testid="patient-summary-empty" className="col-span-full rounded-lg border border-dashed border-surface-300 p-6 text-center text-sm text-surface-500">
                No hay cajas visibles. Usa «Personalizar vista» para volver a mostrar una sección.
              </p>
            ) : visibleSummarySections.map((section) => {
              const type = section.type
              const rowSpan = (section as any).row_span || 1

              const gridStyle: React.CSSProperties = {
                gridRow: `span ${rowSpan}`,
                gridColumn: section.width === 'full' ? '1 / -1' : 'span 1',
              }


              // Antecedentes
              if (type === 'antecedentes') {
                return (
                  <div key="antecedentes" data-testid="summary-section-antecedentes" style={gridStyle}>
                    <Card className="h-full border-surface-200 shadow-sm dark:border-surface-700">
                      <h3 className="mb-4 border-b border-surface-100 pb-3 text-sm font-semibold tracking-wide text-surface-900 dark:border-surface-700 dark:text-surface-100">{section.label}</h3>
                      {history.filter((r) => r.background?.trim()).length === 0 ? (
                        <p className="text-sm text-surface-500">No se han registrado antecedentes clínicos para este paciente.</p>
                      ) : (
                        <div className="space-y-3">
                          {history.filter((r) => r.background?.trim()).map((r) => (
                            <div key={r.id} className="border border-surface-200 rounded-lg p-4">
                              <div className="flex items-center justify-between mb-2">
                                <span className="text-sm font-medium text-surface-700">{formatDateTime(r.created_at)}</span>
                                <Badge variant="neutral">{r.chief_complaint || 'Sin motivo'}</Badge>
                              </div>
                              <p className="text-sm text-surface-600 whitespace-pre-wrap">{r.background}</p>
                            </div>
                          ))}
                        </div>
                      )}
                    </Card>
                  </div>
                )
              }

              // Medications
              if (type === 'medications') {
                return (
                  <div key="medications" data-testid="summary-section-medications" style={gridStyle}>
                    <Card className="h-full border-surface-200 shadow-sm dark:border-surface-700">
                      <h3 className="mb-4 border-b border-surface-100 pb-3 text-sm font-semibold tracking-wide text-surface-900 dark:border-surface-700 dark:text-surface-100">{section.label}</h3>
                      {history.filter((r) => r.medications?.trim()).length === 0 ? (
                        <p className="text-sm text-surface-500">No se ha registrado medicación para este paciente.</p>
                      ) : (
                        <div className="space-y-2">
                          {history.filter((r) => r.medications?.trim()).map((r) => (
                            <div key={r.id} className="text-sm text-surface-700">
                              <span className="text-surface-500 text-xs">{formatDateTime(r.created_at)}: </span>
                              {r.medications}
                            </div>
                          ))}
                        </div>
                      )}
                    </Card>
                  </div>
                )
              }

              // Stats
              if (type === 'stats') {
                return (
                  <div key="stats" data-testid="summary-section-stats" style={gridStyle}>
                    <Card className="h-full border-surface-200 shadow-sm dark:border-surface-700">
                      <h3 className="mb-4 border-b border-surface-100 pb-3 text-sm font-semibold tracking-wide text-surface-900 dark:border-surface-700 dark:text-surface-100">{section.label}</h3>
                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                        <div className="rounded-lg bg-brand-50 p-4">
                          <div className="text-2xl font-bold text-brand-700">{history.length}</div>
                          <div className="text-sm text-surface-600">Total notas</div>
                        </div>
                        <div className="rounded-lg bg-surface-50 p-4">
                          <div className="text-2xl font-bold text-surface-700">
                            {history.length > 0 ? formatDateTime(history[0].created_at) : '—'}
                          </div>
                          <div className="text-sm text-surface-600">Última visita</div>
                        </div>
                        <div className="rounded-lg bg-surface-50 p-4">
                          <div className="text-2xl font-bold text-surface-700">
                            {history.filter((record) => record.medications?.trim()).length}
                          </div>
                          <div className="text-sm text-surface-600">Notas con tratamiento</div>
                        </div>
                      </div>
                    </Card>
                  </div>
                )
              }

              // Vitals
              if (type === 'vitals') {
                const lastRecord = history[0]
                return (
                  <div key="vitals" data-testid="summary-section-vitals" style={gridStyle}>
                    <Card className="h-full border-surface-200 shadow-sm dark:border-surface-700">
                      <h3 className="mb-4 border-b border-surface-100 pb-3 text-sm font-semibold tracking-wide text-surface-900 dark:border-surface-700 dark:text-surface-100">{section.label}</h3>
                      {!lastRecord ? (
                        <p className="text-sm text-surface-500">Sin datos de signos vitales.</p>
                      ) : (
                        <p className="text-sm text-surface-700">
                          <span className="text-surface-500 text-xs">{formatDateTime(lastRecord.created_at)}: </span>
                          {lastRecord.chief_complaint || 'Sin datos'}
                        </p>
                      )}
                    </Card>
                  </div>
                )
              }

              // Unknown section type — render a placeholder
              return (
                <div key={type} data-testid={`summary-section-${type}`} style={gridStyle}>
                  <Card className="h-full border-surface-200 shadow-sm dark:border-surface-700">
                    <h3 className="mb-4 border-b border-surface-100 pb-3 text-sm font-semibold tracking-wide text-surface-900 dark:border-surface-700 dark:text-surface-100">{section.label}</h3>
                    <p className="text-sm text-surface-500">Sección no implementada aún.</p>
                  </Card>
                </div>
              )
            })}
          </div>

          {/* Recent Visits — always shown */}
          <RecentVisits patientId={patientId} apiBase={apiBase} />

        </div>
      )}

      {activeTab === 'tanita' && tabIsEnabled('tanita') && (
        <TanitaMeasurements
          key={patientId}
          patientId={Number(patientId)}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          hasDataProcessingConsent={patient?.has_data_processing_consent === true}
          onDataProcessingConsentChange={(consented) => setPatient((current) => current
            ? { ...current, has_data_processing_consent: consented }
            : current)}
        />
      )}

      {activeTab === 'nutrition' && tabIsEnabled('nutrition') && (
        <NutritionAssessments
          key={patientId}
          patientId={Number(patientId)}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          hasDataProcessingConsent={patient?.has_data_processing_consent === true}
          onDataProcessingConsentChange={(consented) => setPatient((current) => current
            ? { ...current, has_data_processing_consent: consented }
            : current)}
        />
      )}

      {activeTab === 'therapy' && tabIsEnabled('therapy') && (
        <TherapyEpisodes
          key={patientId}
          patientId={Number(patientId)}
          clinicSpecialties={clinicConfig.clinicSpecialties}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          hasDataProcessingConsent={patient?.has_data_processing_consent === true}
          onDataProcessingConsentChange={(consented) => setPatient((current) => current
            ? { ...current, has_data_processing_consent: consented }
            : current)}
        />
      )}

      {activeTab === 'audiology' && tabIsEnabled('audiology') && (
        <AudiologyAssessments
          key={patientId}
          patientId={Number(patientId)}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          hasDataProcessingConsent={patient?.has_data_processing_consent === true}
          onDataProcessingConsentChange={(consented) => setPatient((current) => current
            ? { ...current, has_data_processing_consent: consented }
            : current)}
        />
      )}

      {activeTab === 'diagnostics' && tabIsEnabled('diagnostics') && (
        <DiagnosticWorkflow
          key={patientId}
          patientId={Number(patientId)}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          hasDataProcessingConsent={patient?.has_data_processing_consent === true}
          onDataProcessingConsentChange={(consented) => setPatient((current) => current
            ? { ...current, has_data_processing_consent: consented }
            : current)}
        />
      )}

      {activeTab === 'dental' && clinicConfig.isEnabled('odontogram') && (
        <DentalPatient
          key={patientId}
          patientId={Number(patientId)}
          canRead={canReadClinical}
          canWrite={canWriteClinical}
          canManageBilling={canManageBilling}
        />
      )}

      {activeTab === 'notes' && hasClinicalNotes && (
        <div className="space-y-4">
          {!showNewNote && !selectedNote && (
            <div className="space-y-3" data-testid="clinical-note-list-controls">
              <div>
                <h3 className="text-base font-semibold text-surface-900 dark:text-surface-100">Listado de notas</h3>
                <p className="text-sm text-surface-500">Selecciona una nota para consultar su detalle completo.</p>
              </div>
              <div className="flex flex-col gap-3 md:flex-row">
                <div className="relative flex-1">
                  <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-500 dark:text-surface-400" />
                  <Input
                    placeholder="Buscar en notas clínicas..."
                    value={q}
                    onChange={(e) => setQ(e.target.value)}
                    className="pl-10"
                  />
                </div>
                <Button variant="secondary" size="sm" onClick={verifyIntegrity}>Verificar integridad</Button>
                <Button
                  variant="primary"
                  size="sm"
                  onClick={() => {
                    setAmending(null)
                    setSelectedNoteId(null)
                    setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
                    setCustomFieldValues({})
                    setShowNewNote(true)
                  }}
                >
                  <IconPlus className="w-4 h-4" />
                  Nueva nota
                </Button>
              </div>
            </div>
          )}

          {integrity && (
            <div className={`rounded-lg border px-4 py-3 text-sm ${integrity.valid ? 'bg-success-50 border-success-200 text-success-800' : 'bg-danger-50 border-danger-200 text-danger-800'}`}>
              {integrity.valid
                ? `Historia íntegra: ${integrity.checked} notas selladas verificadas, ninguna alterada.${integrity.legacy_unsigned ? ` (${integrity.legacy_unsigned} nota(s) antiguas sin sello.)` : ''}`
                : `¡Atención! Se han detectado notas alteradas o eliminadas: #${integrity.broken.join(', #')}.`}
            </div>
          )}
          <p className="text-xs text-surface-500">Las notas clínicas no se pueden editar ni borrar: cada una queda firmada con su autor, fecha y huella. Para rectificar, usa «Corregir» y se añadirá una nota nueva enlazada a la original.</p>

          {!showNewNote && selectedNote && (
            <div data-testid="clinical-note-detail">
              <Card className="border-brand-200 shadow-sm dark:border-brand-900">
                <div className="mb-5 flex flex-wrap items-start justify-between gap-3 border-b border-surface-100 pb-4 dark:border-surface-700">
                  <div>
                    <Button variant="ghost" size="sm" onClick={() => setSelectedNoteId(null)}>
                      ← Volver al listado
                    </Button>
                    <div className="mt-3 flex flex-wrap items-center gap-2">
                      <Badge variant="info">Nota #{selectedNote.id}</Badge>
                      {selectedNote.amends_id && <Badge variant="warning">Corrige la nota #{selectedNote.amends_id}</Badge>}
                      {selectedNote.amended_by && selectedNote.amended_by.length > 0 && <Badge variant="neutral">Corregida en #{selectedNote.amended_by.join(', #')}</Badge>}
                      <span className="text-xs text-surface-500 dark:text-surface-400">{formatDateTime(selectedNote.created_at)}</span>
                    </div>
                    <p className="mt-2 text-sm text-surface-500">
                      {selectedNote.author_name ? `Escrita por ${selectedNote.author_name}` : 'Autor no registrado (anterior al control de autoría)'}
                      {selectedNote.short_hash && <span title="Huella de integridad de la nota"> · 🔒 {selectedNote.short_hash}</span>}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <Button variant="secondary" size="sm" onClick={() => startCorrection(selectedNote)}>Corregir</Button>
                    <Button
                      variant="primary"
                      size="sm"
                      onClick={() => {
                        setAmending(null)
                        setSelectedNoteId(null)
                        setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
                        setCustomFieldValues({})
                        setShowNewNote(true)
                      }}
                    >
                      <IconPlus className="w-4 h-4" />
                      Nueva nota
                    </Button>
                  </div>
                </div>
                <h3 className="mb-4 text-xl font-semibold text-surface-900 dark:text-surface-100">
                  {selectedNote.chief_complaint || 'Nota clínica sin motivo especificado'}
                </h3>
                {selectedNoteFields.length === 0 ? (
                  <p className="text-sm text-surface-500">Esta nota no contiene más detalles.</p>
                ) : (
                  <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                    {selectedNoteFields.map((field) => (
                      <section
                        key={field.label}
                        className={`rounded-lg border p-4 ${field.alert
                          ? 'border-danger-200 bg-danger-50/60 dark:border-danger-900 dark:bg-danger-950/20'
                          : 'border-surface-200 bg-surface-50/70 dark:border-surface-700 dark:bg-surface-800/50'}`}
                      >
                        <h4 className={`mb-1 text-xs font-semibold uppercase tracking-wide ${field.alert ? 'text-danger-700 dark:text-danger-300' : 'text-surface-500'}`}>
                          {field.label}
                        </h4>
                        <p className="whitespace-pre-wrap text-sm text-surface-800 dark:text-surface-100">{field.value}</p>
                      </section>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}

          {showNewNote && (
            <div data-testid="clinical-consent" className="space-y-2">
              <p className="text-sm text-surface-600">Antes de guardar una nota, confirma que el paciente ha otorgado consentimiento para el tratamiento de datos. Puedes consultarlo o registrarlo aquí.</p>
              <ConsentCard patientId={patient.id} />
            </div>
          )}

          {/* New Note Form */}
          {showNewNote && (
            <div data-testid="clinical-note-form">
              <Card className="border-brand-200 bg-brand-50/30">
                <h3 className="mb-3 text-base font-semibold text-surface-900 dark:text-surface-100">
                  {amending ? `Corrección de la nota #${amending.id}` : 'Nueva nota clínica'}
                </h3>
                <p data-testid="clinical-required-guidance" className="mb-3 text-sm text-surface-600 dark:text-surface-300">
                  Completa los campos marcados con *. El motivo de consulta es obligatorio.
                </p>
                {noteSaveError && (
                  <div
                    role="alert"
                    data-testid="clinical-note-save-error"
                    className="mb-3 rounded-lg border border-danger-200 bg-danger-50 px-3 py-2 text-sm text-danger-700"
                  >
                    {noteSaveError}
                  </div>
                )}
                <div data-testid="clinical-note-form-actions" className="sticky top-2 z-10 mb-4 flex flex-wrap items-center gap-3 rounded-lg border border-brand-200 bg-white/95 p-3 shadow-sm backdrop-blur dark:border-surface-700 dark:bg-surface-900/95">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleCreate}
                    disabled={saving}
                  >
                    {saving ? (
                      <>
                        <div className="mr-2 h-4 w-4 animate-spin rounded-full border-2 border-white border-t-transparent"></div>
                        Guardando...
                      </>
                    ) : (
                      <>
                        <IconCheck className="h-4 w-4" />
                        {amending ? 'Guardar corrección' : 'Guardar nota'}
                      </>
                    )}
                  </Button>
                  <Button variant="ghost" size="sm" onClick={cancelNoteForm}>Cancelar</Button>
                </div>

                {amending && (
                  <div className="mb-4 rounded-lg bg-warning-50 border border-warning-200 px-3 py-2 text-sm text-warning-800">
                    Se guardará como una <strong>nueva nota</strong> firmada por ti que corrige la #{amending.id}; la original se conserva intacta. Modifica solo lo que haya que rectificar.
                  </div>
                )}

                {/* Template Selector */}
                {templates.length > 0 && (
                  <div className="mb-4">
                    <label className="block text-sm font-medium text-surface-700 mb-1">Plantilla</label>
                    <select
                      className="w-full px-3 py-2 border border-surface-200 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                      value=""
                      onChange={(e) => {
                        if (e.target.value) {
                          const t = templates.find((tpl) => tpl.id === Number(e.target.value))
                          if (t) applyTemplate(t)
                        }
                      }}
                    >
                      <option value="">Seleccionar plantilla...</option>
                      {templates.map((t) => (
                        <option key={t.id} value={t.id}>{t.name}</option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="space-y-4">
                {/* Dynamic form fields in CSS grid with row_span/col_span */}
                <div className="grid grid-cols-1 lg:grid-cols-6 gap-4" style={{ gridAutoFlow: 'dense', gridAutoRows: 'minmax(0, auto)' }}>
                  {visibleNoteFields.map((field) => {
                    const rowSpan = field.row_span || 1
                    const isAllergyField = field.field === 'allergies'
                    const configuredWidth = field.width || field.layout || 'full'
                    const colSpan = isAllergyField ? 6 : configuredWidth === 'full' ? 6 : configuredWidth === 'third' ? 2 : 3
                    const widthClass = colSpan >= 6 ? 'col-span-full' : colSpan === 3 ? 'col-span-full lg:col-span-3' : 'col-span-full lg:col-span-2'
                    const gridStyle: React.CSSProperties = {
                      gridRow: `span ${rowSpan}`,
                    }
                    // For custom fields, use customFieldValues; for standard fields, use createForm
                    const isCustom = field.is_custom || !Object.prototype.hasOwnProperty.call(createForm, field.field)
                    const value = isCustom
                      ? (customFieldValues[field.field] || '')
                      : (createForm[field.field as keyof typeof createForm] as string || '')
                    const fieldId = `clinical-note-field-${field.field}`
                    const fieldErrorId = `${fieldId}-error`
                    const missingRequired = noteValidationAttempted && field.required && !value.trim()
                    const onChange = (e: React.ChangeEvent<HTMLInputElement | HTMLTextAreaElement>) => {
                      setNoteSaveError(null)
                      if (isCustom) {
                        setCustomFieldValues({ ...customFieldValues, [field.field]: e.target.value })
                      } else {
                        setCreateForm({ ...createForm, [field.field]: e.target.value })
                      }
                    }
                    return (
                      <div
                        key={field.field}
                        data-testid={isAllergyField ? 'clinical-field-allergies' : undefined}
                        data-layout={isAllergyField ? 'full' : configuredWidth}
                        className={`${widthClass} min-w-0 rounded-xl border border-surface-200 bg-white p-3 dark:border-surface-700 dark:bg-surface-900/40`}
                        style={gridStyle}
                      >
                        <label htmlFor={fieldId} className="mb-2 block text-sm font-semibold text-surface-700 dark:text-surface-200">
                          {field.label} {field.required && <span className="text-danger-500">*</span>}
                          {isCustom && <span className="text-xs text-purple-500 ml-1">(personalizado)</span>}
                        </label>
                        {field.type === 'textarea' || isAllergyField ? (
                          <Textarea
                            id={fieldId}
                            placeholder={`Describe ${field.label.toLowerCase()}...`}
                            value={value}
                            onChange={onChange}
                            required={field.required}
                            aria-invalid={missingRequired}
                            aria-describedby={missingRequired ? fieldErrorId : undefined}
                            rows={isAllergyField ? 3 : rowSpan >= 3 ? 4 : rowSpan >= 2 ? 3 : 2}
                          />
                        ) : (
                          <Input
                            id={fieldId}
                            placeholder={field.field === 'vitals' ? 'TA: 120/80, FC: 72, T: 36.5°C...' : `Ej: ${field.label}...`}
                            value={value}
                            onChange={onChange}
                            required={field.required}
                            aria-invalid={missingRequired}
                            aria-describedby={missingRequired ? fieldErrorId : undefined}
                          />
                        )}
                        {missingRequired && (
                          <p id={fieldErrorId} className="mt-2 text-xs text-danger-700" role="status">
                            Completa este campo antes de guardar la nota.
                          </p>
                        )}
                      </div>
                    )
                  })}
                </div>
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Código ICD-9</label>
                  <Input
                    placeholder="Ej: 401.1, 493.00..."
                    value={createForm.icd9}
                    onChange={(e) => {
                      setNoteSaveError(null)
                      setCreateForm({ ...createForm, icd9: e.target.value })
                    }}
                  />
                </div>
                </div>
              </Card>
            </div>
          )}

          {!showNewNote && !selectedNote && (
            <div className="space-y-3" data-testid="clinical-note-list">
              {filteredHistory.length === 0 ? (
                <EmptyState
                  title={history.length === 0 ? 'Sin notas clínicas' : 'No hay coincidencias'}
                  description={history.length === 0 ? 'No se han registrado notas para este paciente.' : 'Prueba con otro término de búsqueda.'}
                />
              ) : (
                filteredHistory.map((record) => (
                  <div key={record.id} data-testid={`clinical-note-summary-${record.id}`}>
                    <Card className="border-surface-200 shadow-sm transition-shadow hover:shadow-md dark:border-surface-700">
                      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                        <div className="min-w-0 flex-1">
                          <div className="mb-2 flex flex-wrap items-center gap-2">
                            <Badge variant="info">Nota #{record.id}</Badge>
                            {record.amends_id && <Badge variant="warning">Corrige la nota #{record.amends_id}</Badge>}
                            {record.amended_by && record.amended_by.length > 0 && <Badge variant="neutral">Corregida en #{record.amended_by.join(', #')}</Badge>}
                            <span className="text-xs text-surface-500 dark:text-surface-400">{formatDateTime(record.created_at)}</span>
                          </div>
                          <h4 className="truncate text-base font-semibold text-surface-900 dark:text-surface-100">
                            {record.chief_complaint || 'Nota clínica sin motivo especificado'}
                          </h4>
                          <p className="mt-1 text-xs text-surface-500">
                            {record.author_name ? `Escrita por ${record.author_name}` : 'Autor no registrado (anterior al control de autoría)'}
                          </p>
                        </div>
                        <div className="flex shrink-0 items-center gap-2">
                          <Button size="sm" variant="secondary" onClick={() => setSelectedNoteId(record.id)}>Ver detalle</Button>
                          <Button size="sm" variant="ghost" onClick={() => startCorrection(record)}>Corregir</Button>
                        </div>
                      </div>
                    </Card>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      )}

    </SidebarLayout>
  )
}
