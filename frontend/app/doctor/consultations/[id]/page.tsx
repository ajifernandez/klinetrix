'use client'

import Link from 'next/link'
import { useEffect, useMemo, useState } from 'react'
import { useRouter, useParams } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Button } from '@/components/ui/components'

type Consultation = {
  id: number
  patient_id: number
  doctor_id: number
  consultation_type: string
  specialty: string
  reason_for_visit?: string | null
  scheduled_at: string
  duration_minutes: number
  status: string
  notes?: string | null
  jitsi_room_name?: string | null
  jitsi_room_url?: string | null
  created_at: string
  updated_at: string
  started_at?: string | null
  ended_at?: string | null
  patient?: {
    id: number
    full_name?: string | null
    email: string
    phone?: string | null
  }
}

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

function formatDateTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

function formatDate(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleDateString('es-ES')
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleTimeString('es-ES', { hour: '2-digit', minute: '2-digit' })
}

function getStatusColor(status: string) {
  switch (status) {
    case 'pending': return 'bg-warning-100 text-warning-800'
    case 'confirmed': return 'bg-success-100 text-success-800'
    case 'in_progress': return 'bg-brand-100 text-brand-800'
    case 'completed': return 'bg-surface-100 text-surface-800'
    case 'cancelled': return 'bg-danger-100 text-danger-800'
    default: return 'bg-surface-100 text-surface-800'
  }
}

function getStatusText(status: string) {
  switch (status) {
    case 'pending': return 'Pendiente'
    case 'confirmed': return 'Confirmada'
    case 'in_progress': return 'En Progreso'
    case 'completed': return 'Completada'
    case 'cancelled': return 'Cancelada'
    default: return status
  }
}

export default function DoctorConsultationDetailPage() {
  const router = useRouter()
  const params = useParams()
  const consultationId = params.id as string

  const apiBase = getApiBase()

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [consultation, setConsultation] = useState<Consultation | null>(null)
  const [patientHistory, setPatientHistory] = useState<ClinicalRecord[]>([])
  const [showHistoryModal, setShowHistoryModal] = useState(false)
  const [videoStarted, setVideoStarted] = useState(false)
  
  // Form for current consultation notes
  const [consultationNotes, setConsultationNotes] = useState({
    chief_complaint: '',
    background: '',
    assessment: '',
    plan: '',
    allergies: '',
    medications: ''
  })
  const [savingNotes, setSavingNotes] = useState(false)

  const loadConsultation = async () => {
    setError(null)
    setLoading(true)

    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }

    try {
      const res = await fetch(`${apiBase}/doctor/consultations`, {
        headers: { Authorization: `Bearer ${token}` },
      })

      if (res.status === 401) {
        localStorage.removeItem('doctor_token')
        router.push('/login')
        return
      }

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Error cargando consulta')
      }

      const consultations = (await res.json()) as Consultation[]
      const foundConsultation = consultations.find(c => c.id === parseInt(consultationId))
      
      if (!foundConsultation) {
        throw new Error('Consulta no encontrada')
      }

      setConsultation(foundConsultation)
      
      // Load patient history
      if (foundConsultation.patient?.id) {
        const historyRes = await fetch(`${apiBase}/doctor/patients/${foundConsultation.patient.id}/history`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        
        if (historyRes.ok) {
          const history = (await historyRes.json()) as ClinicalRecord[]
          setPatientHistory(history)
        }
      }
      
      // Pre-fill with consultation reason
      if (foundConsultation.reason_for_visit) {
        setConsultationNotes(prev => ({
          ...prev,
          chief_complaint: foundConsultation.reason_for_visit || ''
        }))
      }
      
    } catch (e: any) {
      setError(e?.message || 'Error cargando consulta')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadConsultation()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [consultationId])

  const logout = () => {
    localStorage.removeItem('doctor_token')
    router.push('/login')
  }

  const handleStartVideo = () => {
    if (consultation?.jitsi_room_url) {
      setVideoStarted(true)
      window.open(consultation.jitsi_room_url, '_blank')
    }
  }

  const handleSaveNotes = async () => {
    if (!consultation?.patient?.id) return
    
    setSavingNotes(true)
    const token = getToken()
    
    try {
      const res = await fetch(`${apiBase}/doctor/patients/${consultation.patient.id}/history`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(consultationNotes),
      })
      
      if (res.ok) {
        // Reload history
        const historyRes = await fetch(`${apiBase}/doctor/patients/${consultation.patient.id}/history`, {
          headers: { Authorization: `Bearer ${token}` },
        })
        
        if (historyRes.ok) {
          const history = (await historyRes.json()) as ClinicalRecord[]
          setPatientHistory(history)
        }
        
        // Clear form
        setConsultationNotes({
          chief_complaint: '',
          background: '',
          assessment: '',
          plan: '',
          allergies: '',
          medications: ''
        })
        
        alert('✅ Notas guardadas exitosamente')
      } else {
        throw new Error('Error guardando notas')
      }
    } catch (e: any) {
      alert('❌ Error: ' + (e?.message || 'Error guardando notas'))
    } finally {
      setSavingNotes(false)
    }
  }

  if (loading) {
    return (
      <SidebarLayout title="Consulta" subtitle="Cargando detalles...">
          <div className="bg-white rounded-lg shadow-md p-8 text-center">
            <div className="inline-flex items-center">
              <div className="animate-spin rounded-full h-8 w-8 border-b-2 border-brand-600"></div>
              <span className="ml-3 text-surface-600">Cargando consulta...</span>
            </div>
          </div>
        </SidebarLayout>
    )
  }

  if (error) {
    return (
      <SidebarLayout title="Consulta" subtitle="Error">
          <div className="bg-white rounded-lg shadow-md p-8 text-center">
            <div className="text-6xl mb-4">❌</div>
            <div className="text-lg font-medium text-surface-900 mb-2">Error</div>
            <p className="text-sm text-surface-600 mb-4">{error}</p>
            <button
              onClick={loadConsultation}
              className="px-4 py-2 bg-brand-600 text-white rounded-md hover:bg-brand-700 transition-colors"
            >
              Reintentar
            </button>
          </div>
        </SidebarLayout>
    )
  }

  if (!consultation) {
    return (
      <SidebarLayout title="Consulta" subtitle="No encontrada">
          <div className="bg-white rounded-lg shadow-md p-8 text-center">
            <div className="text-6xl mb-4">🔍</div>
            <div className="text-lg font-medium text-surface-900 mb-2">Consulta no encontrada</div>
            <p className="text-sm text-surface-600 mb-4">La consulta solicitada no existe o no tienes acceso a ella.</p>
            <Link
              href="/doctor"
              className="inline-block px-4 py-2 bg-brand-600 text-white rounded-md hover:bg-brand-700 transition-colors"
            >
              Volver al Dashboard
            </Link>
          </div>
        </SidebarLayout>
    )
  }

  return (
    <SidebarLayout title={`Consulta #${consultation.id}`} subtitle={`${consultation.specialty} - ${formatDate(consultation.scheduled_at)}`}
      rightActions={consultation.patient ? <div className="flex gap-2"><Link href={`/doctor/patients/${consultation.patient.id}?tab=documents`}><Button size="sm" variant="secondary">Crear documento</Button></Link><Link href={`/doctor/patients/${consultation.patient.id}?tab=prescriptions`}><Button size="sm" variant="secondary">Nueva receta</Button></Link></div> : undefined}>
      <div>
        {error && (
          <div className="rounded-md bg-danger-50 border border-danger-200 px-4 py-3 text-sm text-danger-700 mb-6">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left Column - Patient Info & Video */}
          <div className="lg:col-span-1 space-y-6">
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-lg font-semibold text-surface-900 mb-4">👤 Paciente</h2>
              <div className="space-y-3">
                <div>
                  <div className="text-sm font-medium text-surface-900">
                    {consultation.patient?.full_name || 'Sin nombre'}
                  </div>
                  <div className="text-xs text-surface-500">{consultation.patient?.email}</div>
                </div>
                <div className="text-sm text-surface-600">
                  <div>📞 {consultation.patient?.phone || 'No registrado'}</div>
                  <div>🆔 ID: {consultation.patient?.id}</div>
                </div>
              </div>
              <div className="mt-4 pt-4 border-t space-y-2">
                <button
                  onClick={() => setShowHistoryModal(true)}
                  className="w-full text-sm px-3 py-2 bg-brand-100 text-brand-700 rounded hover:bg-brand-200 transition-colors"
                >
                  📋 Ver Historia Clínica
                </button>
              </div>
            </div>

            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-lg font-semibold text-surface-900 mb-4">🎥 Videoconsulta</h2>
              {consultation.jitsi_room_url ? (
                <div className="space-y-4">
                  <div>
                    <div className="text-sm font-medium text-surface-900">Sala Jitsi</div>
                    <div className="text-sm text-surface-600 font-mono">
                      {consultation.jitsi_room_name}
                    </div>
                  </div>
                  <div>
                    <div className="text-sm font-medium text-surface-900">Enlace</div>
                    <div className="text-xs text-brand-600 break-all">
                      {consultation.jitsi_room_url}
                    </div>
                  </div>
                  <button
                    onClick={handleStartVideo}
                    className={`w-full px-4 py-3 rounded-md transition-colors font-medium ${
                      videoStarted 
                        ? 'bg-surface-600 text-white hover:bg-surface-700' 
                        : 'bg-success-600 text-white hover:bg-success-700'
                    }`}
                  >
                    {videoStarted ? '🎥 Video en Progreso' : '🎥 Iniciar Videoconsulta'}
                  </button>
                  {videoStarted && (
                    <p className="text-xs text-surface-500 text-center">
                      La videoconsulta se abrió en una nueva pestaña
                    </p>
                  )}
                </div>
              ) : (
                <div className="text-center py-4">
                  <div className="text-surface-500">No hay sala de video configurada</div>
                </div>
              )}
            </div>

            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-lg font-semibold text-surface-900 mb-4">📅 Detalles</h2>
              <div className="space-y-3">
                <div>
                  <div className="text-sm font-medium text-surface-900">Fecha y Hora</div>
                  <div className="text-sm text-surface-600">
                    {formatDateTime(consultation.scheduled_at)}
                  </div>
                </div>
                <div>
                  <div className="text-sm font-medium text-surface-900">Duración</div>
                  <div className="text-sm text-surface-600">{consultation.duration_minutes} minutos</div>
                </div>
                <div>
                  <div className="text-sm font-medium text-surface-900">Estado</div>
                  <span className={`px-2 py-1 rounded-full text-xs font-medium ${getStatusColor(consultation.status)}`}>
                    {getStatusText(consultation.status)}
                  </span>
                </div>
              </div>
            </div>
          </div>

          {/* Right Column - Notes & History */}
          <div className="lg:col-span-2 space-y-6">
            <div className="bg-white rounded-lg shadow-md p-6">
              <h2 className="text-lg font-semibold text-surface-900 mb-4">📝 Notas de Consulta</h2>
              <div className="space-y-4">
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Motivo Principal
                  </label>
                  <textarea
                    className="w-full border rounded-md px-3 py-2 text-sm"
                    rows={2}
                    value={consultationNotes.chief_complaint}
                    onChange={(e) => setConsultationNotes(prev => ({ ...prev, chief_complaint: e.target.value }))}
                    placeholder="Motivo de la consulta actual..."
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Antecedentes
                  </label>
                  <textarea
                    className="w-full border rounded-md px-3 py-2 text-sm"
                    rows={3}
                    value={consultationNotes.background}
                    onChange={(e) => setConsultationNotes(prev => ({ ...prev, background: e.target.value }))}
                    placeholder="Antecedentes relevantes..."
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Evaluación
                  </label>
                  <textarea
                    className="w-full border rounded-md px-3 py-2 text-sm"
                    rows={3}
                    value={consultationNotes.assessment}
                    onChange={(e) => setConsultationNotes(prev => ({ ...prev, assessment: e.target.value }))}
                    placeholder="Evaluación del paciente..."
                  />
                </div>
                
                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Plan
                  </label>
                  <textarea
                    className="w-full border rounded-md px-3 py-2 text-sm"
                    rows={2}
                    value={consultationNotes.plan}
                    onChange={(e) => setConsultationNotes(prev => ({ ...prev, plan: e.target.value }))}
                    placeholder="Plan de tratamiento..."
                  />
                </div>
                
                <div className="grid grid-cols-2 gap-4">
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Alergias
                    </label>
                    <textarea
                      className="w-full border rounded-md px-3 py-2 text-sm"
                      rows={2}
                      value={consultationNotes.allergies}
                      onChange={(e) => setConsultationNotes(prev => ({ ...prev, allergies: e.target.value }))}
                      placeholder="Alergias conocidas..."
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Medicamentos
                    </label>
                    <textarea
                      className="w-full border rounded-md px-3 py-2 text-sm"
                      rows={2}
                      value={consultationNotes.medications}
                      onChange={(e) => setConsultationNotes(prev => ({ ...prev, medications: e.target.value }))}
                      placeholder="Medicamentos actuales..."
                    />
                  </div>
                </div>
                
                <div className="flex justify-end">
                  <button
                    onClick={handleSaveNotes}
                    disabled={savingNotes}
                    className="px-6 py-2 bg-brand-600 text-white rounded-md hover:bg-brand-700 transition-colors disabled:opacity-50"
                  >
                    {savingNotes ? 'Guardando...' : '💾 Guardar Notas'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* History Modal */}
      {showHistoryModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg shadow-xl max-w-4xl max-h-[80vh] overflow-hidden">
            <div className="p-6 border-b">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-semibold text-surface-900">
                  📋 Historia Clínica - {consultation.patient?.full_name}
                </h3>
                <button
                  onClick={() => setShowHistoryModal(false)}
                  className="text-surface-400 hover:text-surface-600"
                >
                  ✕
                </button>
              </div>
            </div>
            <div className="p-6 overflow-y-auto max-h-[60vh]">
              {patientHistory.length > 0 ? (
                <div className="space-y-4">
                  {patientHistory.map((record) => (
                    <div key={record.id} className="border rounded-lg p-4">
                      <div className="flex items-center justify-between mb-2">
                        <span className="text-sm font-medium text-surface-900">
                          Nota #{record.id}
                        </span>
                        <span className="text-xs text-surface-500">
                          {formatDateTime(record.created_at)}
                        </span>
                      </div>
                      <div className="space-y-2 text-sm">
                        {record.chief_complaint && (
                          <div>
                            <span className="font-medium">Motivo:</span> {record.chief_complaint}
                          </div>
                        )}
                        {record.background && (
                          <div>
                            <span className="font-medium">Antecedentes:</span> {record.background}
                          </div>
                        )}
                        {record.assessment && (
                          <div>
                            <span className="font-medium">Evaluación:</span> {record.assessment}
                          </div>
                        )}
                        {record.plan && (
                          <div>
                            <span className="font-medium">Plan:</span> {record.plan}
                          </div>
                        )}
                        {record.allergies && (
                          <div>
                            <span className="font-medium">Alergias:</span> {record.allergies}
                          </div>
                        )}
                        {record.medications && (
                          <div>
                            <span className="font-medium">Medicamentos:</span> {record.medications}
                          </div>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="text-center py-8">
                  <div className="text-4xl mb-2">📋</div>
                  <div className="text-sm text-surface-600">No hay registros previos</div>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </SidebarLayout>
  )
}
