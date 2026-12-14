'use client'

import { useState, type FormEvent } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Input, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { ConsentCard } from '@/components/patient/PatientAdmin'

type NutritionAssessment = {
  id: number
  assessment_type: 'initial' | 'follow_up'
  recorded_at: string
  dietary_pattern: string | null
  goals: string[]
  professional_notes: string | null
  tanita_measurement_id: number | null
  created_by_id: number
}

type TanitaMeasurement = {
  id: number
  measured_at: string
  metrics: Record<string, number | string>
}

function localDateTime() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export default function NutritionAssessments({
  patientId,
  canRead,
  canWrite,
  hasDataProcessingConsent,
  onDataProcessingConsentChange,
}: {
  patientId: number
  canRead: boolean
  canWrite: boolean
  hasDataProcessingConsent: boolean
  onDataProcessingConsentChange: (consented: boolean) => void
}) {
  const assessments = useLoad<NutritionAssessment[]>(
    canRead ? `/doctor/patients/${patientId}/nutrition/assessments` : null,
  )
  const measurements = useLoad<TanitaMeasurement[]>(
    canRead ? `/doctor/patients/${patientId}/tanita` : null,
  )
  const createAction = useAction()
  const [assessmentType, setAssessmentType] = useState<'initial' | 'follow_up'>('initial')
  const [recordedAt, setRecordedAt] = useState(localDateTime())
  const [dietaryPattern, setDietaryPattern] = useState('')
  const [goals, setGoals] = useState('')
  const [professionalNotes, setProfessionalNotes] = useState('')
  const [tanitaMeasurementId, setTanitaMeasurementId] = useState('')

  const saveAssessment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const saved = await createAction.run(() => api<NutritionAssessment>(
      `/doctor/patients/${patientId}/nutrition/assessments`,
      {
        method: 'POST',
        json: {
          assessment_type: assessmentType,
          recorded_at: new Date(recordedAt).toISOString(),
          dietary_pattern: dietaryPattern.trim() || null,
          goals: goals.split('\n').map((goal) => goal.trim()).filter(Boolean),
          professional_notes: professionalNotes.trim() || null,
          tanita_measurement_id: tanitaMeasurementId ? Number(tanitaMeasurementId) : null,
        },
      },
    ))
    if (!saved) return
    setAssessmentType('follow_up')
    setRecordedAt(localDateTime())
    setDietaryPattern('')
    setGoals('')
    setProfessionalNotes('')
    setTanitaMeasurementId('')
    await assessments.reload()
  }

  return (
    <div className="space-y-5" data-testid="nutrition-assessments">
      <div>
        <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100">Valoración nutricional</h2>
        <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">Registra valoraciones y seguimientos profesionales junto a mediciones corporales autorizadas. No se generan diagnósticos ni recomendaciones automáticas.</p>
      </div>

      {!hasDataProcessingConsent && (
        <>
          <Alert variant="warning">Solicita y registra el consentimiento activo de tratamiento de datos antes de crear una valoración nutricional.</Alert>
          <ConsentCard patientId={patientId} onDataProcessingConsentChange={onDataProcessingConsentChange} />
        </>
      )}

      {canWrite && hasDataProcessingConsent && (
        <Card>
          <h3 className="mb-4 text-base font-semibold text-surface-900 dark:text-surface-100">Nueva valoración o seguimiento</h3>
          {createAction.error && <Alert variant="error" className="mb-3">{createAction.error}</Alert>}
          <form onSubmit={saveAssessment} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Select
                label="Tipo de registro"
                value={assessmentType}
                onChange={(event) => setAssessmentType(event.target.value as 'initial' | 'follow_up')}
                options={[
                  { value: 'initial', label: 'Valoración inicial' },
                  { value: 'follow_up', label: 'Seguimiento' },
                ]}
              />
              <Input
                label="Fecha y hora"
                type="datetime-local"
                required
                value={recordedAt}
                onChange={(event) => setRecordedAt(event.target.value)}
              />
            </div>
            <Textarea
              label="Patrón alimentario / valoración"
              rows={3}
              maxLength={5000}
              value={dietaryPattern}
              onChange={(event) => setDietaryPattern(event.target.value)}
            />
            <Textarea
              label="Objetivos acordados (uno por línea)"
              rows={3}
              value={goals}
              onChange={(event) => setGoals(event.target.value)}
            />
            <Textarea
              label="Notas profesionales"
              rows={3}
              maxLength={5000}
              value={professionalNotes}
              onChange={(event) => setProfessionalNotes(event.target.value)}
            />
            <Select
              label="Medición Tanita relacionada (opcional)"
              value={tanitaMeasurementId}
              onChange={(event) => setTanitaMeasurementId(event.target.value)}
              options={[
                { value: '', label: 'Sin medición asociada' },
                ...(measurements.data || []).map((measurement) => ({
                  value: String(measurement.id),
                  label: fmtDateTime(measurement.measured_at),
                })),
              ]}
            />
            {measurements.error && <Alert variant="warning">No se pudieron cargar las mediciones Tanita; puedes guardar la valoración sin asociar una.</Alert>}
            <Button type="submit" disabled={createAction.busy || !recordedAt}>Guardar valoración</Button>
          </form>
        </Card>
      )}

      <div>
        <h3 className="mb-3 text-base font-semibold text-surface-900 dark:text-surface-100">Historial nutricional</h3>
        {assessments.loading ? <Spinner /> : assessments.error ? <Alert variant="error">{assessments.error}</Alert> : !assessments.data?.length ? (
          <EmptyState title="Sin valoraciones registradas" description="Las valoraciones y seguimientos aparecerán aquí en orden cronológico." />
        ) : (
          <div className="space-y-3">
            {assessments.data.map((assessment) => (
              <Card key={assessment.id}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant={assessment.assessment_type === 'initial' ? 'info' : 'neutral'}>
                    {assessment.assessment_type === 'initial' ? 'Valoración inicial' : 'Seguimiento'}
                  </Badge>
                  <time className="text-xs text-surface-500">{fmtDateTime(assessment.recorded_at)}</time>
                </div>
                {assessment.dietary_pattern && <p className="mt-3 whitespace-pre-wrap text-sm text-surface-700 dark:text-surface-300">{assessment.dietary_pattern}</p>}
                {assessment.goals.length > 0 && (
                  <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-surface-700 dark:text-surface-300">
                    {assessment.goals.map((goal, index) => <li key={`${assessment.id}-${index}`}>{goal}</li>)}
                  </ul>
                )}
                {assessment.professional_notes && <p className="mt-3 whitespace-pre-wrap border-t border-surface-100 pt-3 text-sm text-surface-600 dark:border-surface-700 dark:text-surface-400">{assessment.professional_notes}</p>}
                {assessment.tanita_measurement_id && <p className="mt-3 text-xs text-surface-500">Medición Tanita asociada: #{assessment.tanita_measurement_id}</p>}
              </Card>
            ))}
          </div>
        )}
      </div>
      <p className="text-xs text-surface-500">Los registros son append-only: para actualizar la evolución, añade un nuevo seguimiento sin sobrescribir valoraciones anteriores.</p>
    </div>
  )
}