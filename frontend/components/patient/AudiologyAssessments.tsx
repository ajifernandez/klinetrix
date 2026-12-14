'use client'

import { useState, type FormEvent } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Input, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { ConsentCard } from '@/components/patient/PatientAdmin'

const FREQUENCIES_HZ = [125, 250, 500, 1000, 2000, 4000, 8000] as const

type AudiologyThreshold = {
  frequency_hz: number
  left_db_hl: number | null
  right_db_hl: number | null
}

type AudiologyAssessment = {
  id: number
  performed_at: string
  test_type: 'air_conduction' | 'bone_conduction'
  threshold_unit: string
  thresholds: AudiologyThreshold[]
  source: 'manual' | 'document_review'
  provenance: string
  notes: string | null
  clinical_document_id: number | null
}

function localDateTime() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export default function AudiologyAssessments({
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
  const assessments = useLoad<AudiologyAssessment[]>(
    canRead ? `/doctor/patients/${patientId}/audiology/assessments` : null,
  )
  const action = useAction()
  const [performedAt, setPerformedAt] = useState(localDateTime())
  const [testType, setTestType] = useState<'air_conduction' | 'bone_conduction'>('air_conduction')
  const [source, setSource] = useState<'manual' | 'document_review'>('manual')
  const [provenance, setProvenance] = useState('')
  const [clinicalDocumentId, setClinicalDocumentId] = useState('')
  const [notes, setNotes] = useState('')
  const [thresholdValues, setThresholdValues] = useState<Record<number, { left: string; right: string }>>(
    Object.fromEntries(FREQUENCIES_HZ.map((frequency) => [frequency, { left: '', right: '' }])),
  )

  const setThreshold = (frequency: number, ear: 'left' | 'right', value: string) => {
    setThresholdValues((current) => ({
      ...current,
      [frequency]: { ...current[frequency], [ear]: value },
    }))
  }
  const hasThresholds = Object.values(thresholdValues).some((values) => values.left || values.right)

  const createAssessment = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const thresholds = FREQUENCIES_HZ.flatMap((frequency) => {
      const values = thresholdValues[frequency]
      if (!values.left && !values.right) return []
      return [{
        frequency_hz: frequency,
        left_db_hl: values.left ? Number(values.left) : null,
        right_db_hl: values.right ? Number(values.right) : null,
      }]
    })
    const saved = await action.run(() => api<AudiologyAssessment>(
      `/doctor/patients/${patientId}/audiology/assessments`,
      {
        method: 'POST',
        json: {
          performed_at: new Date(performedAt).toISOString(),
          test_type: testType,
          thresholds,
          source,
          provenance: provenance.trim(),
          clinical_document_id: clinicalDocumentId ? Number(clinicalDocumentId) : null,
          notes: notes.trim() || null,
        },
      },
    ))
    if (!saved) return
    setPerformedAt(localDateTime())
    setProvenance('')
    setClinicalDocumentId('')
    setNotes('')
    setThresholdValues(Object.fromEntries(FREQUENCIES_HZ.map((frequency) => [frequency, { left: '', right: '' }])))
    await assessments.reload()
  }

  return (
    <div className="space-y-5" data-testid="audiology-assessments">
      <div>
        <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100">Valoraciones auditivas</h2>
        <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">Registra umbrales seriados con frecuencia, unidad, oído y procedencia explícitos. Esta pantalla conserva resultados y no interpreta ni diagnostica.</p>
      </div>

      {!hasDataProcessingConsent && (
        <>
          <Alert variant="warning">Solicita y registra el consentimiento activo de tratamiento de datos antes de crear valoraciones auditivas.</Alert>
          <ConsentCard patientId={patientId} onDataProcessingConsentChange={onDataProcessingConsentChange} />
        </>
      )}
      {action.error && <Alert variant="error">{action.error}</Alert>}

      {canWrite && hasDataProcessingConsent && (
        <Card>
          <h3 className="mb-4 text-base font-semibold text-surface-900 dark:text-surface-100">Nueva serie auditiva</h3>
          <form onSubmit={createAssessment} className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Fecha y hora" type="datetime-local" required value={performedAt} onChange={(event) => setPerformedAt(event.target.value)} />
              <Select
                label="Tipo de prueba"
                value={testType}
                onChange={(event) => setTestType(event.target.value as 'air_conduction' | 'bone_conduction')}
                options={[
                  { value: 'air_conduction', label: 'Conducción aérea' },
                  { value: 'bone_conduction', label: 'Conducción ósea' },
                ]}
              />
              <Select
                label="Origen del registro"
                value={source}
                onChange={(event) => setSource(event.target.value as 'manual' | 'document_review')}
                options={[
                  { value: 'manual', label: 'Captura manual' },
                  { value: 'document_review', label: 'Revisión de informe clínico' },
                ]}
              />
              <Input
                label="Procedencia (equipo, operador o informe)"
                required
                minLength={2}
                maxLength={240}
                value={provenance}
                onChange={(event) => setProvenance(event.target.value)}
              />
              {source === 'document_review' && (
                <Input
                  label="ID de informe clínico emitido"
                  type="number"
                  min={1}
                  required
                  value={clinicalDocumentId}
                  onChange={(event) => setClinicalDocumentId(event.target.value)}
                />
              )}
            </div>

            <div className="overflow-x-auto">
              <table className="w-full min-w-[36rem] text-sm" aria-label="Umbrales auditivos en decibelios HL">
                <thead>
                  <tr className="border-b border-surface-200 text-left text-xs text-surface-500">
                    <th className="py-2 pr-3">Frecuencia (Hz)</th>
                    <th className="py-2 pr-3">Oído izquierdo (dB HL)</th>
                    <th className="py-2">Oído derecho (dB HL)</th>
                  </tr>
                </thead>
                <tbody>
                  {FREQUENCIES_HZ.map((frequency) => (
                    <tr key={frequency} className="border-b border-surface-100 dark:border-surface-800">
                      <th className="py-2 pr-3 text-left font-medium text-surface-700 dark:text-surface-300">{frequency}</th>
                      {(['left', 'right'] as const).map((ear) => (
                        <td key={ear} className="py-2 pr-3">
                          <input
                            type="number"
                            min={-10}
                            max={120}
                            step={5}
                            aria-label={`${frequency} Hz ${ear === 'left' ? 'izquierdo' : 'derecho'} dB HL`}
                            value={thresholdValues[frequency][ear]}
                            onChange={(event) => setThreshold(frequency, ear, event.target.value)}
                            className="w-28 rounded border border-surface-300 bg-white px-2 py-1 text-sm dark:border-surface-600 dark:bg-surface-800"
                          />
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Textarea label="Notas profesionales (opcional)" rows={3} maxLength={5000} value={notes} onChange={(event) => setNotes(event.target.value)} />
            <Button type="submit" disabled={action.busy || !performedAt || !provenance.trim() || !hasThresholds}>Guardar valoración</Button>
          </form>
        </Card>
      )}

      <div>
        <h3 className="mb-3 text-base font-semibold text-surface-900 dark:text-surface-100">Historial auditivo</h3>
        {assessments.loading ? <Spinner /> : assessments.error ? <Alert variant="error">{assessments.error}</Alert> : !assessments.data?.length ? (
          <EmptyState title="Sin valoraciones auditivas" description="Las mediciones seriadas aparecerán aquí con sus unidades y procedencia." />
        ) : (
          <div className="space-y-3">
            {assessments.data.map((assessment) => (
              <Card key={assessment.id} data-testid={`audiology-assessment-${assessment.id}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Badge variant="info">{assessment.test_type === 'air_conduction' ? 'Conducción aérea' : 'Conducción ósea'}</Badge>
                  <time className="text-xs text-surface-500">{fmtDateTime(assessment.performed_at)}</time>
                </div>
                <p className="mt-2 text-xs text-surface-600 dark:text-surface-400">Unidad: {assessment.threshold_unit} · Origen: {assessment.source === 'manual' ? 'captura manual' : 'revisión de informe'} · Procedencia: {assessment.provenance}</p>
                {assessment.clinical_document_id && <p className="mt-1 text-xs text-surface-500">Informe clínico vinculado: #{assessment.clinical_document_id}</p>}
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full min-w-[28rem] text-xs">
                    <thead><tr className="border-b border-surface-200 text-left text-surface-500"><th className="py-2 pr-3">Hz</th><th className="py-2 pr-3">Izquierdo ({assessment.threshold_unit})</th><th className="py-2">Derecho ({assessment.threshold_unit})</th></tr></thead>
                    <tbody>
                      {assessment.thresholds.map((threshold) => (
                        <tr key={threshold.frequency_hz} className="border-b border-surface-100 dark:border-surface-800">
                          <th className="py-2 pr-3 text-left font-medium">{threshold.frequency_hz}</th>
                          <td className="py-2 pr-3">{threshold.left_db_hl ?? '—'}</td>
                          <td className="py-2">{threshold.right_db_hl ?? '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {assessment.notes && <p className="mt-3 whitespace-pre-wrap border-t border-surface-100 pt-3 text-sm text-surface-600 dark:border-surface-700 dark:text-surface-400">{assessment.notes}</p>}
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}