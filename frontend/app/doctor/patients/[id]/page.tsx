'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { getApiBase, getToken, fmtDateTime } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { SummaryAlerts } from '@/components/patient/PatientClinical'
import { Card, Badge, Button, Input, Textarea, EmptyState, StatusBadge } from '@/components/ui/components'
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
  IconX,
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
  created_at: string
}

type TabKey = 'summary' | 'notes'

const tabs: { key: TabKey; label: string; icon: any }[] = [
  { key: 'summary', label: 'Resumen', icon: IconActivity },
  { key: 'notes', label: 'Notas clínicas', icon: IconClipboard },
]

// ─── Specialty layout types ──────────────────────────────────────────────────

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

const DEFAULT_LAYOUT: LayoutConfig = {
  summary_sections: [
    { type: 'alerts', label: 'Alertas' },
    { type: 'antecedentes', label: 'Antecedentes clínicos' },
    { type: 'allergies', label: 'Alergias' },
    { type: 'medications', label: 'Medicación actual' },
    { type: 'stats', label: 'Estadísticas' },
  ],
  note_fields: [
    { field: 'chief_complaint', label: 'Motivo de consulta', required: true, type: 'textarea' },
    { field: 'vitals', label: 'Signos vitales', required: false, type: 'input' },
    { field: 'background', label: 'Antecedentes', required: false, type: 'textarea' },
    { field: 'assessment', label: 'Valoración', required: false, type: 'textarea' },
    { field: 'plan', label: 'Plan de tratamiento', required: false, type: 'textarea' },
    { field: 'allergies', label: 'Alergias', required: false, type: 'input' },
    { field: 'medications', label: 'Medicación', required: false, type: 'input' },
  ],
}

function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('es-ES')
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

function getTimeAgo(iso: string) {
  const now = new Date()
  const date = new Date(iso)
  const seconds = Math.floor((now.getTime() - date.getTime()) / 1000)
  if (seconds < 60) return 'hace unos segundos'
  if (seconds < 3600) return `hace ${Math.floor(seconds / 60)} min`
  if (seconds < 86400) return `hace ${Math.floor(seconds / 3600)}h`
  return `hace ${Math.floor(seconds / 86400)} días`
}

export default function DoctorPatientDetailPage() {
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
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get('tab') as TabKey | null
    if (t && ['summary', 'notes'].includes(t)) setActiveTab(t)
  }, [])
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
  const [saving, setSaving] = useState(false)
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

  const loadLayoutConfig = async (specialty: string) => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/templates/specialty-profiles/${encodeURIComponent(specialty)}`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        if (data.layout_config) {
          setLayoutConfig(data.layout_config)
        }
      }
    } catch { /* fallback to DEFAULT_LAYOUT */ }
  }

  useEffect(() => {
    if (!patientId) return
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
    loadHistory()

    // Load doctor's specialty and layout config
    const token = getToken()
    if (token) {
      fetch(`${apiBase}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
        .then(r => r.ok ? r.json() : null)
        .then(data => {
          if (data?.specialty) {
            setDoctorSpecialty(data.specialty)
            loadLayoutConfig(data.specialty)
            loadTemplates(data.specialty)
          } else {
            loadTemplates()
          }
        })
        .catch(() => loadTemplates())
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [patientId])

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

  const applyTemplate = (t: ClinicalTemplate) => {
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
    setSaving(true); setError(null)
    const token = getToken()
    if (!token) { router.push('/login'); return }
    try {
      const payload = Object.fromEntries(
        Object.entries(createForm).filter(([_, v]) => v.trim() !== '')
      )
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(amending ? { ...payload, amends_id: amending.id } : payload),
      })
      if (!res.ok) throw new Error((await res.json().catch(() => null))?.detail || 'No se pudo guardar la nota')
      await loadHistory()
      setAmending(null)
      setShowNewNote(false)
      setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
    } catch (e: any) { setError(e?.message || 'Error creando nota') }
    finally { setSaving(false) }
  }

  // Clinical notes are append-only: a mistake is fixed by a NEW note that points at the original
  const startCorrection = (record: ClinicalRecord) => {
    setAmending(record)
    setCreateForm({
      chief_complaint: record.chief_complaint || '', background: record.background || '', assessment: record.assessment || '',
      plan: record.plan || '', allergies: record.allergies || '', medications: record.medications || '', icd9: '', vitals: '',
    })
    setShowNewNote(true)
    window.scrollTo({ top: 0, behavior: 'smooth' })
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
      rightActions={
        <div className="flex items-center gap-3">
          <Button variant="secondary" size="sm" onClick={exportHistory}>
            <IconFileText className="w-4 h-4" />
            Exportar PDF
          </Button>
        </div>
      }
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
              <span className="flex items-center gap-1.5">
                <IconCalendar className="w-4 h-4" /> Registrado {new Date(patient.created_at).toLocaleDateString('es-ES')}
              </span>
            </div>
          </div>
          <div className="flex items-center gap-3">
            <Badge variant="info">{history.length} notas</Badge>
          </div>
        </div>
      </Card>

      {/* Tabs */}
      <div className="flex items-center gap-1 mb-6 overflow-x-auto border-b border-surface-200">
        {tabs.map((tab) => {
          const Icon = tab.icon
          const isActive = activeTab === tab.key
          return (
            <button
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

      {/* Tab Content */}
      {activeTab === 'summary' && (
        <div className="space-y-6">
          {/* Alerts (always first) */}
          {layoutConfig.summary_sections.find((s) => s.type === 'alerts') && <SummaryAlerts patientId={Number(patientId)} />}

          {/* Allergies FIRST — unique values only, no duplicates */}
          {(() => {
            const section = layoutConfig.summary_sections.find((s) => s.type === 'allergies')
            if (!section) return null
            const allergySet = new Set<string>()
            history.forEach((r) => {
              if (r.allergies?.trim()) {
                r.allergies.split(',').forEach((a) => {
                  const trimmed = a.trim()
                  if (trimmed) allergySet.add(trimmed)
                })
              }
            })
            const uniqueAllergies = Array.from(allergySet)
            return (
              <Card key="allergies">
                <h3 className="text-base font-semibold text-surface-900 mb-4">{section.label}</h3>
                {uniqueAllergies.length === 0 ? (
                  <p className="text-sm text-surface-500">No se han registrado alergias para este paciente.</p>
                ) : (
                  <div className="flex flex-wrap gap-2">
                    {uniqueAllergies.map((a, i) => (
                      <Badge key={i} variant="danger">{a}</Badge>
                    ))}
                  </div>
                )}
              </Card>
            )
          })()}

          {/* Antecedentes + Medicación side by side */}
          {layoutConfig.summary_sections.some((s) => s.type === 'antecedentes' || s.type === 'medications') && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {layoutConfig.summary_sections.find((s) => s.type === 'antecedentes') && (
                <Card>
                  <h3 className="text-base font-semibold text-surface-900 mb-4">Antecedentes clínicos</h3>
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
              )}
              {layoutConfig.summary_sections.find((s) => s.type === 'medications') && (
                <Card>
                  <h3 className="text-base font-semibold text-surface-900 mb-4">Medicación actual</h3>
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
              )}
            </div>
          )}

          {/* Recent Visits */}
          <RecentVisits patientId={patientId} apiBase={apiBase} />

          {/* Vitals */}
          {(() => {
            const section = layoutConfig.summary_sections.find((s) => s.type === 'vitals')
            if (!section) return null
            const lastRecord = history[0]
            return (
              <Card key="vitals">
                <h3 className="text-base font-semibold text-surface-900 mb-4">{section.label}</h3>
                {!lastRecord ? (
                  <p className="text-sm text-surface-500">Sin datos de signos vitales.</p>
                ) : (
                  <p className="text-sm text-surface-700">
                    <span className="text-surface-500 text-xs">{formatDateTime(lastRecord.created_at)}: </span>
                    {lastRecord.chief_complaint || 'Sin datos'}
                  </p>
                )}
              </Card>
            )
          })()}

          {/* Stats */}
          {layoutConfig.summary_sections.find((s) => s.type === 'stats') && (
            <div key="stats" className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <Card>
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-brand-50 flex items-center justify-center">
                    <IconClipboard className="w-5 h-5 text-brand-600" />
                  </div>
                  <div>
                    <p className="text-sm text-surface-500">Total notas</p>
                    <p className="text-xl font-bold text-surface-900">{history.length}</p>
                  </div>
                </div>
              </Card>
              <Card>
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-success-50 flex items-center justify-center">
                    <IconCalendar className="w-5 h-5 text-success-600" />
                  </div>
                  <div>
                    <p className="text-sm text-surface-500">Última visita</p>
                    <p className="text-sm font-medium text-surface-900">
                      {history.length > 0 ? getTimeAgo(history[0].created_at) : 'Sin visitas'}
                    </p>
                  </div>
                </div>
              </Card>
              <Card>
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-warning-50 flex items-center justify-center">
                    <IconFileText className="w-5 h-5 text-warning-600" />
                  </div>
                  <div>
                    <p className="text-sm text-surface-500">Alergias</p>
                    <p className="text-sm font-medium text-surface-900">
                      {history.some((r) => r.allergies?.trim()) ? 'Registradas' : 'Sin registrar'}
                    </p>
                  </div>
                </div>
              </Card>
            </div>
          )}

          {/* Quick Actions (always shown) */}
          <Card>
            <h3 className="text-sm font-medium text-surface-700 mb-3">Acciones rápidas</h3>
            <div className="space-y-2">
              <Button variant="primary" size="sm" className="w-full justify-start" onClick={() => setShowNewNote(true)}>
                <IconPlus className="w-4 h-4" />
                Nueva nota clínica
              </Button>
              <Button variant="secondary" size="sm" className="w-full justify-start" onClick={() => setActiveTab('notes')}>
                <IconClipboard className="w-4 h-4" />
                Ver historial
              </Button>
              <Button variant="secondary" size="sm" className="w-full justify-start" onClick={exportHistory}>
                <IconFileText className="w-4 h-4" />
                Exportar PDF
              </Button>
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'notes' && (
        <div className="space-y-4">
          {/* Search & New Note */}
          <div className="flex flex-col md:flex-row gap-3">
            <div className="flex-1 relative">
              <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-400" />
              <Input
                placeholder="Buscar en notas clínicas..."
                value={q}
                onChange={(e) => setQ(e.target.value)}
                className="pl-10"
              />
            </div>
            <Button variant="secondary" size="sm" onClick={verifyIntegrity}>Verificar integridad</Button>
            <Button variant="primary" size="sm" onClick={() => { setAmending(null); setShowNewNote(true) }}>
              <IconPlus className="w-4 h-4" />
              Nueva nota
            </Button>
          </div>

          {integrity && (
            <div className={`rounded-lg border px-4 py-3 text-sm ${integrity.valid ? 'bg-success-50 border-success-200 text-success-800' : 'bg-danger-50 border-danger-200 text-danger-800'}`}>
              {integrity.valid
                ? `Historia íntegra: ${integrity.checked} notas selladas verificadas, ninguna alterada.${integrity.legacy_unsigned ? ` (${integrity.legacy_unsigned} nota(s) antiguas sin sello.)` : ''}`
                : `¡Atención! Se han detectado notas alteradas o eliminadas: #${integrity.broken.join(', #')}.`}
            </div>
          )}
          <p className="text-xs text-surface-500">Las notas clínicas no se pueden editar ni borrar: cada una queda firmada con su autor, fecha y huella. Para rectificar, usa «Corregir» y se añadirá una nota nueva enlazada a la original.</p>

          {/* New Note Form */}
          {showNewNote && (
            <Card className="border-brand-200 bg-brand-50/30">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-base font-semibold text-surface-900">{amending ? `Corrección de la nota #${amending.id}` : 'Nueva nota clínica'}</h3>
                <button onClick={() => { setShowNewNote(false); setAmending(null) }} className="text-surface-400 hover:text-surface-600">
                  <IconX className="w-5 h-5" />
                </button>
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
                {/* Dynamic form fields based on layout_config */}
                {layoutConfig.note_fields.map((field) => {
                  const value = createForm[field.field as keyof typeof createForm] as string || ''
                  const isTextarea = field.type === 'textarea'
                  return (
                    <div key={field.field}>
                      <label className="block text-sm font-medium text-surface-700 mb-1">
                        {field.label} {field.required && <span className="text-danger-500">*</span>}
                      </label>
                      {isTextarea ? (
                        <Textarea
                          placeholder={`Describe ${field.label.toLowerCase()}...`}
                          value={value}
                          onChange={(e) => setCreateForm({ ...createForm, [field.field]: e.target.value })}
                          rows={field.field === 'chief_complaint' ? 2 : 3}
                        />
                      ) : (
                        <Input
                          placeholder={field.field === 'vitals' ? 'TA: 120/80, FC: 72, T: 36.5°C...' : `Ej: ${field.label}...`}
                          value={value}
                          onChange={(e) => setCreateForm({ ...createForm, [field.field]: e.target.value })}
                        />
                      )}
                    </div>
                  )
                })}
                {/* ICD-9 always available */}
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Código ICD-9</label>
                  <Input
                    placeholder="Ej: 401.1 - Hipertensión esencial benigna"
                    value={createForm.icd9}
                    onChange={(e) => setCreateForm({ ...createForm, icd9: e.target.value })}
                  />
                </div>
                <div className="flex items-center gap-3 pt-2">
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleCreate}
                    disabled={saving || !createForm.chief_complaint.trim()}
                  >
                    {saving ? (
                      <>
                        <div className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent mr-2"></div>
                        Guardando...
                      </>
                    ) : (
                      <>
                        <IconCheck className="w-4 h-4" />
                        {amending ? 'Guardar corrección' : 'Guardar nota'}
                      </>
                    )}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setShowNewNote(false)
                      setAmending(null)
                      setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
                    }}
                  >
                    Cancelar
                  </Button>
                </div>
              </div>
            </Card>
          )}

          {/* Notes List */}
          {filteredHistory.length === 0 ? (
            <EmptyState title="Sin notas clínicas" description="No se han registrado notas para este paciente." />
          ) : (
            <div className="space-y-3">
              {filteredHistory.map((record) => (
                <Card key={record.id} className="hover:shadow-md transition-shadow">
                  <div className="flex items-start justify-between mb-3">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <Badge variant="info">Nota #{record.id}</Badge>
                        {record.amends_id && <Badge variant="warning">Corrige la nota #{record.amends_id}</Badge>}
                        {record.amended_by && record.amended_by.length > 0 && <Badge variant="neutral">Corregida en #{record.amended_by.join(', #')}</Badge>}
                        <span className="text-xs text-surface-400">{formatDateTime(record.created_at)}</span>
                        <span className="text-xs text-surface-400">· {getTimeAgo(record.created_at)}</span>
                      </div>
                      <h4 className="font-medium text-surface-900">
                        {record.chief_complaint || 'Sin motivo'}
                      </h4>
                      <p className="text-xs text-surface-500 mt-0.5">
                        {record.author_name ? `Escrita por ${record.author_name}` : 'Autor no registrado (anterior al control de autoría)'}
                        {record.short_hash && <span title="Huella de integridad de la nota"> · 🔒 {record.short_hash}</span>}
                      </p>
                    </div>
                    <div className="flex items-center gap-1">
                      <Button size="sm" variant="ghost" onClick={() => startCorrection(record)}>Corregir</Button>
                    </div>
                  </div>

                  {/* Expandable content */}
                  <details className="group">
                    <summary className="cursor-pointer text-sm text-brand-600 hover:text-brand-700 mb-2 list-none">
                      Ver contenido completo
                    </summary>
                    <div className="space-y-3 pt-2 border-t border-surface-100">
                      {record.background && (
                        <div>
                          <p className="text-xs font-medium text-surface-500 mb-1">Antecedentes</p>
                          <p className="text-sm text-surface-700 whitespace-pre-wrap">{record.background}</p>
                        </div>
                      )}
                      {record.assessment && (
                        <div>
                          <p className="text-xs font-medium text-surface-500 mb-1">Valoración</p>
                          <p className="text-sm text-surface-700 whitespace-pre-wrap">{record.assessment}</p>
                        </div>
                      )}
                      {record.plan && (
                        <div>
                          <p className="text-xs font-medium text-surface-500 mb-1">Plan</p>
                          <p className="text-sm text-surface-700 whitespace-pre-wrap">{record.plan}</p>
                        </div>
                      )}
                      {record.allergies && (
                        <div>
                          <p className="text-xs font-medium text-danger-600 mb-1">Alergias</p>
                          <p className="text-sm text-surface-700">{record.allergies}</p>
                        </div>
                      )}
                      {record.medications && (
                        <div>
                          <p className="text-xs font-medium text-surface-500 mb-1">Medicación</p>
                          <p className="text-sm text-surface-700">{record.medications}</p>
                        </div>
                      )}
                    </div>
                  </details>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

    </SidebarLayout>
  )
}
