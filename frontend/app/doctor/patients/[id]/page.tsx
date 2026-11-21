'use client'

import { useEffect, useMemo, useState } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { PatientLabs, PatientImaging } from '@/components/patient/PatientAddons'
import { useSession } from '@/lib/session'
import { PatientDocuments, PatientPrescriptions, SummaryAlerts } from '@/components/patient/PatientClinical'
import { ConsentCard, InsuranceCard, PrivacyCard } from '@/components/patient/PatientAdmin'
import { Card, Badge, Button, Input, Textarea, EmptyState } from '@/components/ui/components'
import {
  IconUser,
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
  IconEdit,
  IconTrash,
  IconArrowLeft,
  IconShield,
  IconDollarSign,
  IconBarChart,
  IconVideo,
  IconClock,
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

type ClinicalTemplate = {
  id: number
  name: string
  description?: string | null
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

type TabKey = 'summary' | 'antecedentes' | 'notes' | 'prescriptions' | 'documents' | 'labs' | 'imaging' | 'admin'

const tabs: { key: TabKey; label: string; icon: any }[] = [
  { key: 'summary', label: 'Resumen', icon: IconActivity },
  { key: 'antecedentes', label: 'Antecedentes', icon: IconFileText },
  { key: 'notes', label: 'Notas clínicas', icon: IconClipboard },
  { key: 'prescriptions', label: 'Recetas', icon: IconFileText },
  { key: 'documents', label: 'Documentos', icon: IconFileText },
  { key: 'labs', label: 'Analíticas', icon: IconBarChart },
  { key: 'imaging', label: 'Imágenes', icon: IconVideo },
  { key: 'admin', label: 'Seguro y consentimientos', icon: IconShield },
]

function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('es-ES')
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
  const { session: sess } = useSession()
  const [activeTab, setActiveTab] = useState<TabKey>('summary')
  useEffect(() => {
    const t = new URLSearchParams(window.location.search).get('tab') as TabKey | null
    if (t && ['summary', 'antecedentes', 'notes', 'prescriptions', 'documents', 'labs', 'imaging', 'admin'].includes(t)) setActiveTab(t)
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
  const [selectedRecord, setSelectedRecord] = useState<ClinicalRecord | null>(null)
  const [showModal, setShowModal] = useState(false)
  const [editForm, setEditForm] = useState({
    chief_complaint: '',
    background: '',
    assessment: '',
    plan: '',
    allergies: '',
    medications: '',
  })
  const [impersonationInfo, setImpersonationInfo] = useState<{
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
  } | null>(null)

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

  const loadTemplates = async () => {
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/templates`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) setTemplates((await res.json()) as ClinicalTemplate[])
    } catch { /* ignore */ }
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
    loadTemplates()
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
        body: JSON.stringify(payload),
      })
      if (!res.ok) throw new Error(await res.text())
      await loadHistory()
      setShowNewNote(false)
      setCreateForm({ chief_complaint: '', background: '', assessment: '', plan: '', allergies: '', medications: '', icd9: '', vitals: '' })
    } catch (e: any) { setError(e?.message || 'Error creando nota') }
    finally { setSaving(false) }
  }

  const handleDelete = async (recordId: number) => {
    if (!confirm('¿Seguro que quieres eliminar esta nota?')) return
    const token = getToken()
    if (!token) return
    try {
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history/${recordId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (!res.ok) throw new Error(await res.text())
      await loadHistory()
    } catch (e: any) { setError(e?.message || 'Error eliminando nota') }
  }

  const openRecordModal = (record: ClinicalRecord) => {
    setSelectedRecord(record)
    setEditForm({
      chief_complaint: record.chief_complaint || '',
      background: record.background || '',
      assessment: record.assessment || '',
      plan: record.plan || '',
      allergies: record.allergies || '',
      medications: record.medications || '',
    })
    setShowModal(true)
  }

  const handleUpdateRecord = async () => {
    if (!selectedRecord) return
    setSaving(true); setError(null)
    const token = getToken()
    if (!token) return
    try {
      const payload = Object.fromEntries(
        Object.entries(editForm).filter(([_, v]) => v.trim() !== '')
      )
      const res = await fetch(`${apiBase}/doctor/patients/${patientId}/history/${selectedRecord.id}`, {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
        body: JSON.stringify(payload),
      })
      if (!res.ok) throw new Error(await res.text())
      await loadHistory()
      setShowModal(false); setSelectedRecord(null)
    } catch (e: any) { setError(e?.message || 'Error actualizando nota') }
    finally { setSaving(false) }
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
        {tabs.filter((t) => !({ labs: 'lab_integration', imaging: 'medical_imaging' } as Record<string, string>)[t.key] || sess?.addons.includes(({ labs: 'lab_integration', imaging: 'medical_imaging' } as Record<string, string>)[t.key])).map((tab) => {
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
      {activeTab === 'summary' && <SummaryAlerts patientId={Number(patientId)} />}
      {activeTab === 'summary' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Quick Stats */}
          <div className="lg:col-span-2 grid grid-cols-1 md:grid-cols-3 gap-4">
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
                  <IconShield className="w-5 h-5 text-warning-600" />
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

          {/* Quick Actions */}
          <Card>
            <h3 className="text-sm font-medium text-surface-700 mb-3">Acciones rápidas</h3>
            <div className="space-y-2">
              <Button
                variant="primary"
                size="sm"
                className="w-full justify-start"
                onClick={() => setShowNewNote(true)}
              >
                <IconPlus className="w-4 h-4" />
                Nueva nota clínica
              </Button>
              <Button
                variant="secondary"
                size="sm"
                className="w-full justify-start"
                onClick={() => setActiveTab('notes')}
              >
                <IconClipboard className="w-4 h-4" />
                Ver historial
              </Button>
              <Button
                variant="secondary"
                size="sm"
                className="w-full justify-start"
                onClick={exportHistory}
              >
                <IconFileText className="w-4 h-4" />
                Exportar PDF
              </Button>
            </div>
          </Card>
        </div>
      )}

      {activeTab === 'antecedentes' && (
        <Card>
          <h3 className="text-base font-semibold text-surface-900 mb-4">Antecedentes clínicos</h3>
          {history.filter((r) => r.background?.trim()).length === 0 ? (
            <EmptyState title="Sin antecedentes" description="No se han registrado antecedentes clínicos para este paciente." />
          ) : (
            <div className="space-y-4">
              {history
                .filter((r) => r.background?.trim())
                .map((r) => (
                  <div key={r.id} className="border border-surface-200 rounded-lg p-4">
                    <div className="flex items-center justify-between mb-2">
                      <span className="text-sm font-medium text-surface-700">
                        {formatDateTime(r.created_at)}
                      </span>
                      <Badge variant="neutral">{r.chief_complaint || 'Sin motivo'}</Badge>
                    </div>
                    <p className="text-sm text-surface-600 whitespace-pre-wrap">{r.background}</p>
                  </div>
                ))}
            </div>
          )}
        </Card>
      )}

      {activeTab === 'prescriptions' && <PatientPrescriptions patientId={Number(patientId)} />}
      {activeTab === 'documents' && <PatientDocuments patientId={Number(patientId)} />}
      {activeTab === 'labs' && <PatientLabs patientId={Number(patientId)} />}
      {activeTab === 'imaging' && <PatientImaging patientId={Number(patientId)} />}

      {activeTab === 'admin' && (
        <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
          <InsuranceCard patientId={Number(patientId)} />
          <ConsentCard patientId={Number(patientId)} />
          <PrivacyCard patientId={Number(patientId)} patientName={patient.full_name || ''} />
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
            <Button variant="primary" size="sm" onClick={() => setShowNewNote(true)}>
              <IconPlus className="w-4 h-4" />
              Nueva nota
            </Button>
          </div>

          {/* New Note Form */}
          {showNewNote && (
            <Card className="border-brand-200 bg-brand-50/30">
              <div className="flex items-center justify-between mb-4">
                <h3 className="text-base font-semibold text-surface-900">Nueva nota clínica</h3>
                <button onClick={() => setShowNewNote(false)} className="text-surface-400 hover:text-surface-600">
                  <IconX className="w-5 h-5" />
                </button>
              </div>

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
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Motivo de consulta <span className="text-danger-500">*</span>
                  </label>
                  <Textarea
                    placeholder="Describe el motivo principal de la consulta..."
                    value={createForm.chief_complaint}
                    onChange={(e) => setCreateForm({ ...createForm, chief_complaint: e.target.value })}
                    rows={2}
                  />
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">Signos vitales</label>
                    <Input
                      placeholder="TA: 120/80, FC: 72, T: 36.5°C..."
                      value={createForm.vitals}
                      onChange={(e) => setCreateForm({ ...createForm, vitals: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">Código ICD-9</label>
                    <Input
                      placeholder="Ej: 401.1 - Hipertensión esencial benigna"
                      value={createForm.icd9}
                      onChange={(e) => setCreateForm({ ...createForm, icd9: e.target.value })}
                    />
                  </div>
                </div>
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Antecedentes</label>
                  <Textarea
                    placeholder="Antecedentes relevantes del paciente..."
                    value={createForm.background}
                    onChange={(e) => setCreateForm({ ...createForm, background: e.target.value })}
                    rows={3}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Valoración</label>
                  <Textarea
                    placeholder="Valoración clínica del caso..."
                    value={createForm.assessment}
                    onChange={(e) => setCreateForm({ ...createForm, assessment: e.target.value })}
                    rows={3}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Plan de tratamiento</label>
                  <Textarea
                    placeholder="Plan de tratamiento y seguimiento..."
                    value={createForm.plan}
                    onChange={(e) => setCreateForm({ ...createForm, plan: e.target.value })}
                    rows={3}
                  />
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">Alergias</label>
                    <Input
                      placeholder="Alergias conocidas..."
                      value={createForm.allergies}
                      onChange={(e) => setCreateForm({ ...createForm, allergies: e.target.value })}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">Medicación</label>
                    <Input
                      placeholder="Medicación actual..."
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
                        Guardar nota
                      </>
                    )}
                  </Button>
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setShowNewNote(false)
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
                        <span className="text-xs text-surface-400">{formatDateTime(record.created_at)}</span>
                        <span className="text-xs text-surface-400">· {getTimeAgo(record.created_at)}</span>
                      </div>
                      <h4 className="font-medium text-surface-900">
                        {record.chief_complaint || 'Sin motivo'}
                      </h4>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        onClick={() => openRecordModal(record)}
                        className="p-1.5 rounded-md text-surface-400 hover:text-brand-600 hover:bg-brand-50 transition-colors"
                        title="Ver / Editar"
                      >
                        <IconEdit className="w-4 h-4" />
                      </button>
                      <button
                        onClick={() => handleDelete(record.id)}
                        className="p-1.5 rounded-md text-surface-400 hover:text-danger-600 hover:bg-danger-50 transition-colors"
                        title="Eliminar"
                      >
                        <IconTrash className="w-4 h-4" />
                      </button>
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

      {/* Edit Modal */}
      {showModal && selectedRecord && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <Card className="w-full max-w-2xl max-h-[85vh] overflow-y-auto">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-surface-900">
                Editar nota #{selectedRecord.id}
              </h3>
              <button onClick={() => setShowModal(false)} className="text-surface-400 hover:text-surface-600">
                <IconX className="w-5 h-5" />
              </button>
            </div>

            <div className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">Motivo de consulta</label>
                <Textarea
                  rows={2}
                  value={editForm.chief_complaint}
                  onChange={(e) => setEditForm({ ...editForm, chief_complaint: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">Antecedentes</label>
                <Textarea
                  rows={3}
                  value={editForm.background}
                  onChange={(e) => setEditForm({ ...editForm, background: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">Valoración</label>
                <Textarea
                  rows={3}
                  value={editForm.assessment}
                  onChange={(e) => setEditForm({ ...editForm, assessment: e.target.value })}
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 mb-1">Plan</label>
                <Textarea
                  rows={3}
                  value={editForm.plan}
                  onChange={(e) => setEditForm({ ...editForm, plan: e.target.value })}
                />
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Alergias</label>
                  <Input
                    value={editForm.allergies}
                    onChange={(e) => setEditForm({ ...editForm, allergies: e.target.value })}
                  />
                </div>
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">Medicación</label>
                  <Input
                    value={editForm.medications}
                    onChange={(e) => setEditForm({ ...editForm, medications: e.target.value })}
                  />
                </div>
              </div>
            </div>

            <div className="flex items-center justify-between mt-6 pt-4 border-t border-surface-200">
              <div className="flex items-center gap-2">
                <Button variant="primary" size="sm" onClick={handleUpdateRecord} disabled={saving}>
                  {saving ? 'Guardando...' : 'Actualizar'}
                </Button>
                <Button variant="secondary" size="sm" onClick={() => { handleDelete(selectedRecord.id); setShowModal(false) }}>
                  Eliminar
                </Button>
              </div>
              <Button variant="ghost" size="sm" onClick={() => setShowModal(false)}>
                Cerrar
              </Button>
            </div>
          </Card>
        </div>
      )}
    </SidebarLayout>
  )
}
