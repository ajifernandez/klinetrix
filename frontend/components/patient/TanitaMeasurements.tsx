'use client'

import React, { useMemo, useRef, useState } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, ApiError, fmtDateTime, getIntlLocale, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { ConsentCard } from '@/components/patient/PatientAdmin'

type MetricField = {
  key: string
  label: string
  unit?: string
  kind?: 'number' | 'text'
}

const METRIC_FIELDS: MetricField[] = [
  { key: 'weight', label: 'Peso', unit: 'kg' },
  { key: 'body_fat_pct', label: 'Grasa corporal', unit: '%' },
  { key: 'muscle_mass', label: 'Masa muscular', unit: 'kg' },
  { key: 'metabolic_age', label: 'Edad metabólica', unit: 'años' },
  { key: 'bmi', label: 'IMC' },
  { key: 'total_body_water_pct', label: 'Agua corporal', unit: '%' },
  { key: 'visceral_fat', label: 'Grasa visceral', unit: 'nivel' },
  { key: 'bone_mass', label: 'Masa ósea', unit: 'kg' },
  { key: 'bmr', label: 'BMR', unit: 'kcal' },
  { key: 'daily_calorie_intake', label: 'Ingesta calórica', unit: 'kcal' },
  { key: 'physique_rating', label: 'Clasificación física', kind: 'text' },
  { key: 'abdominal_circumference', label: 'Perímetro abdominal', unit: 'cm' },
]

const SEGMENT_FIELDS: MetricField[] = [
  { key: 'muscle_arm_left', label: 'Masa muscular · Brazo izquierdo' },
  { key: 'muscle_arm_right', label: 'Masa muscular · Brazo derecho' },
  { key: 'muscle_leg_left', label: 'Masa muscular · Pierna izquierda' },
  { key: 'muscle_leg_right', label: 'Masa muscular · Pierna derecha' },
  { key: 'muscle_trunk_center', label: 'Masa muscular · Tronco' },
  { key: 'fat_arm_left', label: 'Grasa · Brazo izquierdo' },
  { key: 'fat_arm_right', label: 'Grasa · Brazo derecho' },
  { key: 'fat_leg_left', label: 'Grasa · Pierna izquierda' },
  { key: 'fat_leg_right', label: 'Grasa · Pierna derecha' },
  { key: 'fat_trunk_center', label: 'Grasa · Tronco' },
]

type TanitaMeasurement = {
  id: number
  measured_at: string
  source: 'csv' | 'manual'
  source_row_number?: number | null
  metrics: Record<string, number | string>
  segmental_metrics: Record<string, number>
  created_by_id: number
  created_at: string
  corrected_by_id?: number | null
  corrected_at?: string | null
}

type TanitaPreviewRow = {
  row_number: number
  measured_at: string
  metrics: Record<string, number | string>
  segmental_metrics: Record<string, number>
}

type TanitaImportPreview = {
  rows: TanitaPreviewRow[]
  issues: { row_number?: number | null; message: string }[]
  duplicate_candidates: {
    row_number: number
    measured_at: string
    candidate_measurement_id?: number | null
    matched_row_number?: number | null
  }[]
}

type TanitaImportResult = {
  imported: TanitaMeasurement[]
  issues: { row_number?: number | null; message: string }[]
}

type TrendPoint = { measured_at: string; value: number }

function localDateTime(value = new Date()): string {
  const local = new Date(value.getTime() - value.getTimezoneOffset() * 60_000)
  return local.toISOString().slice(0, 16)
}

function toIsoDateTime(value: string): string | null {
  const date = new Date(value)
  return Number.isNaN(date.getTime()) ? null : date.toISOString()
}

function formatValue(value: number | string | null | undefined, unit = ''): string {
  if (value === null || value === undefined || value === '') return '—'
  const formatted = typeof value === 'number'
    ? new Intl.NumberFormat(getIntlLocale(), { maximumFractionDigits: 2 }).format(value)
    : value
  return unit ? `${formatted} ${unit}` : String(formatted)
}

function collectValues(fields: MetricField[], values: Record<string, string>) {
  const result: Record<string, number | string> = {}
  const errors: string[] = []

  for (const field of fields) {
    const raw = (values[field.key] || '').trim()
    if (!raw) continue
    if (field.kind === 'text') {
      result[field.key] = raw
      continue
    }
    const number = Number(raw.replace(',', '.'))
    if (!Number.isFinite(number)) errors.push(`${field.label}: introduce un valor numérico válido.`)
    else result[field.key] = number
  }

  return { values: result, errors }
}

function MetricInputGrid({
  fields,
  values,
  onChange,
}: {
  fields: MetricField[]
  values: Record<string, string>
  onChange: (key: string, value: string) => void
}) {
  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
      {fields.map((field) => (
        <Input
          key={field.key}
          id={`tanita-${field.key}`}
          label={field.unit ? `${field.label} (${field.unit})` : field.label}
          type="text"
          inputMode={field.kind === 'text' ? undefined : 'decimal'}
          value={values[field.key] || ''}
          onChange={(event) => onChange(field.key, event.target.value)}
        />
      ))}
    </div>
  )
}

function MeasurementCard({
  measurement,
  onCorrect,
  onDownload,
  canWrite,
  downloadBusy,
}: {
  measurement: TanitaMeasurement
  onCorrect: () => void
  onDownload: () => void
  canWrite: boolean
  downloadBusy: boolean
}) {
  return (
    <Card className="border-surface-200 shadow-sm dark:border-surface-700">
      <div className="mb-4 flex flex-wrap items-start justify-between gap-3 border-b border-surface-100 pb-3 dark:border-surface-700">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h4 className="text-sm font-semibold text-surface-900 dark:text-surface-100">
              {fmtDateTime(measurement.measured_at)}
            </h4>
            <Badge variant={measurement.source === 'csv' ? 'info' : 'neutral'}>
              {measurement.source === 'csv' ? 'CSV' : 'Manual'}
            </Badge>
            {measurement.source_row_number && (
              <span className="text-xs text-surface-500">Fila {measurement.source_row_number}</span>
            )}
            {measurement.corrected_at && <Badge variant="warning">Corregida</Badge>}
          </div>
          {measurement.corrected_at && (
            <p className="mt-1 text-xs text-surface-500">
              Corrección registrada {fmtDateTime(measurement.corrected_at)}
            </p>
          )}
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" size="sm" variant="secondary" onClick={onDownload} disabled={downloadBusy}>
            Descargar ficha
          </Button>
          {canWrite && (
            <Button type="button" size="sm" variant="secondary" onClick={onCorrect}>
              Corregir medición
            </Button>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {METRIC_FIELDS.map((field) => (
          <div key={field.key} className="rounded-lg bg-surface-50 p-3 dark:bg-surface-900/60">
            <p className="text-xs text-surface-500 dark:text-surface-400">{field.label}</p>
            <p className="mt-1 text-sm font-medium text-surface-900 dark:text-surface-100">
              {formatValue(measurement.metrics?.[field.key], field.unit)}
            </p>
          </div>
        ))}
      </div>

      <div className="mt-4 border-t border-surface-100 pt-3 dark:border-surface-700">
        <h5 className="mb-2 text-xs font-semibold uppercase tracking-wide text-surface-500">
          Datos segmentales
        </h5>
        {Object.keys(measurement.segmental_metrics || {}).length === 0 ? (
          <p className="text-sm text-surface-500">Sin datos segmentales en esta medición.</p>
        ) : (
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {SEGMENT_FIELDS.filter((field) => measurement.segmental_metrics?.[field.key] !== undefined).map((field) => (
              <div key={field.key} className="flex items-baseline justify-between gap-3 text-sm">
                <span className="text-surface-600 dark:text-surface-300">{field.label}</span>
                <span className="font-medium text-surface-900 dark:text-surface-100">
                  {formatValue(measurement.segmental_metrics[field.key])}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}

function TanitaTrendChart({
  points,
  label,
  unit,
}: {
  points: TrendPoint[]
  label: string
  unit?: string
}) {
  if (points.length < 2) {
    return (
      <EmptyState
        title="Aún no hay tendencia suficiente"
        description={`Se necesitan al menos dos mediciones de ${label.toLowerCase()} para mostrar la evolución.`}
      />
    )
  }

  const width = 640
  const height = 220
  const values = points.map((point) => point.value)
  const min = Math.min(...values)
  const max = Math.max(...values)
  const range = max - min || 1
  const coordinates = points.map((point, index) => {
    const x = 36 + (index * (width - 72)) / (points.length - 1)
    const y = height - 32 - ((point.value - min) / range) * (height - 64)
    return { x, y, value: point.value }
  })

  return (
    <div>
      <div className="overflow-x-auto rounded-lg bg-surface-50 p-2 dark:bg-surface-900/60">
        <svg
          role="img"
          aria-label={`Evolución de ${label.toLowerCase()} en ${points.length} mediciones`}
          viewBox={`0 0 ${width} ${height}`}
          className="h-56 min-w-[36rem] w-full text-brand-600 dark:text-brand-400"
        >
          <line x1="36" y1="16" x2="36" y2={height - 32} stroke="currentColor" opacity="0.2" />
          <line x1="36" y1={height - 32} x2={width - 36} y2={height - 32} stroke="currentColor" opacity="0.2" />
          <polyline
            points={coordinates.map((point) => `${point.x},${point.y}`).join(' ')}
            fill="none"
            stroke="currentColor"
            strokeWidth="3"
            strokeLinejoin="round"
            strokeLinecap="round"
          />
          {coordinates.map((point, index) => (
            <circle
              key={`${points[index].measured_at}-${index}`}
              cx={point.x}
              cy={point.y}
              r="4"
              fill="currentColor"
            >
              <title>{`${fmtDateTime(points[index].measured_at)}: ${formatValue(point.value, unit)}`}</title>
            </circle>
          ))}
        </svg>
      </div>
      <div className="mt-2 flex justify-between gap-4 text-xs text-surface-500">
        <span>{fmtDateTime(points[0].measured_at)}</span>
        <span>{formatValue(min, unit)} – {formatValue(max, unit)}</span>
        <span>{fmtDateTime(points[points.length - 1].measured_at)}</span>
      </div>
    </div>
  )
}

export default function TanitaMeasurements({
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
  const measurements = useLoad<TanitaMeasurement[]>(
    canRead ? `/doctor/patients/${patientId}/tanita` : null,
  )
  const canEdit = canRead && canWrite && hasDataProcessingConsent
  const createAction = useAction()
  const previewAction = useAction()
  const importAction = useAction()
  const correctionAction = useAction()
  const pdfAction = useAction()
  const fileInput = useRef<HTMLInputElement>(null)

  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<TanitaImportPreview | null>(null)
  const [lastImportIssues, setLastImportIssues] = useState<TanitaImportPreview['issues']>([])
  const [allowDuplicates, setAllowDuplicates] = useState(false)
  const [notice, setNotice] = useState('')
  const [manualDate, setManualDate] = useState(localDateTime())
  const [manualMetrics, setManualMetrics] = useState<Record<string, string>>({})
  const [manualSegments, setManualSegments] = useState<Record<string, string>>({})
  const [manualValidationError, setManualValidationError] = useState('')
  const [editing, setEditing] = useState<TanitaMeasurement | null>(null)
  const [editDate, setEditDate] = useState('')
  const [editMetrics, setEditMetrics] = useState<Record<string, string>>({})
  const [editSegments, setEditSegments] = useState<Record<string, string>>({})
  const [correctionReason, setCorrectionReason] = useState('')
  const [editValidationError, setEditValidationError] = useState('')
  const [selectedMetric, setSelectedMetric] = useState('weight')
  const [trendStartDate, setTrendStartDate] = useState('')
  const [trendEndDate, setTrendEndDate] = useState('')

  const numericMetrics = useMemo(() => METRIC_FIELDS.filter((field) => (
    field.kind !== 'text' && (measurements.data || []).some((measurement) => (
      typeof measurement.metrics?.[field.key] === 'number'
      && Number.isFinite(measurement.metrics[field.key] as number)
    ))
  )), [measurements.data])
  const activeMetric = numericMetrics.find((field) => field.key === selectedMetric) || numericMetrics[0]
  const trendPoints = useMemo(() => (measurements.data || [])
    .slice()
    .sort((left, right) => new Date(left.measured_at).getTime() - new Date(right.measured_at).getTime())
    .flatMap((measurement) => {
      const value = activeMetric ? measurement.metrics?.[activeMetric.key] : undefined
      return typeof value === 'number' && Number.isFinite(value)
        ? [{ measured_at: measurement.measured_at, value }]
        : []
    }), [activeMetric, measurements.data])

  const previewMetrics = useMemo(() => METRIC_FIELDS.filter((field) => (
    preview?.rows.some((row) => row.metrics[field.key] !== undefined)
  )), [preview])

  const selectFile = (selected: File | null) => {
    previewAction.setError('')
    importAction.setError('')
    setNotice('')
    setPreview(null)
    setLastImportIssues([])
    setAllowDuplicates(false)
    if (selected && !selected.name.toLowerCase().endsWith('.csv')) {
      previewAction.setError('Selecciona un archivo con extensión .csv.')
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      return
    }
    if (selected && selected.size > 5_000_000) {
      previewAction.setError('El archivo CSV no puede superar 5 MB.')
      setFile(null)
      if (fileInput.current) fileInput.current.value = ''
      return
    }
    setFile(selected)
  }

  const previewCsv = async () => {
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)
    const result = await previewAction.run(() => api<TanitaImportPreview>(
      `/doctor/patients/${patientId}/tanita/preview`,
      { method: 'POST', body: formData },
    ))
    if (result) setPreview(result)
  }

  const importCsv = async () => {
    if (!file || !preview || preview.rows.length === 0) return
    const hasDuplicates = preview.duplicate_candidates.length > 0
    if (hasDuplicates && !allowDuplicates) return
    const formData = new FormData()
    formData.append('file', file)
    const query = new URLSearchParams({ allow_duplicates: String(hasDuplicates && allowDuplicates) })
    const result = await importAction.run(async () => {
      try {
        return await api<TanitaImportResult>(
          `/doctor/patients/${patientId}/tanita/import?${query.toString()}`,
          { method: 'POST', body: formData },
        )
      } catch (error) {
        if (error instanceof ApiError && error.status === 409) {
          const refreshedForm = new FormData()
          refreshedForm.append('file', file)
          try {
            setPreview(await api<TanitaImportPreview>(
              `/doctor/patients/${patientId}/tanita/preview`,
              { method: 'POST', body: refreshedForm },
            ))
            setAllowDuplicates(false)
          } catch {
            // Keep the original confirmation error visible.
          }
        }
        throw error
      }
    })
    if (!result) return
    await measurements.reload()
    setNotice(
      `Se importaron ${result.imported.length} mediciones.${result.issues.length ? ` ${result.issues.length} filas no se importaron por errores.` : ''}`,
    )
    setLastImportIssues(result.issues)
    setFile(null)
    setPreview(null)
    setAllowDuplicates(false)
    if (fileInput.current) fileInput.current.value = ''
  }

  const createManualMeasurement = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setManualValidationError('')
    const measuredAt = toIsoDateTime(manualDate)
    const metrics = collectValues(METRIC_FIELDS, manualMetrics)
    const segments = collectValues(SEGMENT_FIELDS, manualSegments)
    const validationErrors = [...metrics.errors, ...segments.errors]
    if (!measuredAt) validationErrors.push('Introduce una fecha y hora válidas.')
    if (!Object.keys(metrics.values).length && !Object.keys(segments.values).length) {
      validationErrors.push('Registra al menos una métrica estándar o segmental.')
    }
    if (validationErrors.length) {
      setManualValidationError(validationErrors.join(' '))
      return
    }

    const created = await createAction.run(() => api<TanitaMeasurement>(
      `/doctor/patients/${patientId}/tanita`,
      {
        method: 'POST',
        json: {
          measured_at: measuredAt,
          metrics: metrics.values,
          segmental_metrics: segments.values,
        },
      },
    ))
    if (!created) return
    await measurements.reload()
    setManualDate(localDateTime())
    setManualMetrics({})
    setManualSegments({})
    setNotice('Medición manual registrada.')
  }

  const startCorrection = (measurement: TanitaMeasurement) => {
    setEditing(measurement)
    setEditDate(localDateTime(new Date(measurement.measured_at)))
    setEditMetrics(Object.fromEntries(
      Object.entries(measurement.metrics || {}).map(([key, value]) => [key, String(value)]),
    ))
    setEditSegments(Object.fromEntries(
      Object.entries(measurement.segmental_metrics || {}).map(([key, value]) => [key, String(value)]),
    ))
    setCorrectionReason('')
    setEditValidationError('')
    correctionAction.setError('')
  }

  const saveCorrection = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (!editing) return
    setEditValidationError('')
    const measuredAt = toIsoDateTime(editDate)
    const metrics = collectValues(METRIC_FIELDS, editMetrics)
    const segments = collectValues(SEGMENT_FIELDS, editSegments)
    const validationErrors = [...metrics.errors, ...segments.errors]
    if (!measuredAt) validationErrors.push('Introduce una fecha y hora válidas.')
    if (!correctionReason.trim()) validationErrors.push('Explica el motivo de la corrección.')
    if (!Object.keys(metrics.values).length && !Object.keys(segments.values).length) {
      validationErrors.push('Debe permanecer al menos una métrica registrada.')
    }
    if (validationErrors.length) {
      setEditValidationError(validationErrors.join(' '))
      return
    }

    const payload: Record<string, unknown> = {
      measured_at: measuredAt,
      correction_reason: correctionReason.trim(),
    }
    payload.metrics = metrics.values
    if (Object.keys(segments.values).length || Object.keys(editing.segmental_metrics || {}).length) {
      payload.segmental_metrics = segments.values
    }
    const updated = await correctionAction.run(() => api<TanitaMeasurement>(
      `/doctor/patients/${patientId}/tanita/${editing.id}`,
      { method: 'PATCH', json: payload },
    ))
    if (!updated) return
    setEditing(null)
    await measurements.reload()
    setNotice('Corrección guardada y registrada en auditoría.')
  }

  const downloadMeasurementPdf = (measurementId: number) => pdfAction.run(() => openFile(
    `/doctor/patients/${patientId}/tanita/${measurementId}/pdf`,
    `tanita_ficha_${patientId}_${measurementId}.pdf`,
  ))

  const downloadTrendPdf = () => {
    if (!activeMetric) return
    const query = new URLSearchParams()
    query.append('metrics', activeMetric.key)
    if (trendStartDate && trendEndDate && trendEndDate < trendStartDate) {
      pdfAction.setError('La fecha final no puede preceder a la inicial.')
      return
    }
    if (trendStartDate) query.set('start_date', trendStartDate)
    if (trendEndDate) query.set('end_date', trendEndDate)
    return pdfAction.run(() => openFile(
      `/doctor/patients/${patientId}/tanita/reports/trend.pdf?${query.toString()}`,
      `tanita_evolucion_${patientId}_${activeMetric.key}.pdf`,
    ))
  }

  return (
    <div className="space-y-6" data-testid="tanita-measurements">
      <div>
        <h2 className="text-lg font-semibold text-surface-900 dark:text-surface-100">Mediciones Tanita</h2>
        <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">
          Historial de mediciones y tendencias. Los datos se muestran sin generar diagnósticos ni recomendaciones automáticas.
        </p>
      </div>

      {notice && <div role="status"><Alert variant="success">{notice}</Alert></div>}
      {lastImportIssues.length > 0 && (
        <div className="rounded-lg border border-warning-200 bg-warning-50/60 p-3 dark:border-warning-900 dark:bg-warning-950/20">
          <h3 className="text-sm font-semibold text-warning-800 dark:text-warning-200">Filas omitidas en la última importación</h3>
          <ul className="mt-2 space-y-1 text-xs text-warning-800 dark:text-warning-300">
            {lastImportIssues.slice(0, 10).map((issue, index) => (
              <li key={`${issue.row_number ?? 'header'}-${index}`}>
                {issue.row_number ? `Fila ${issue.row_number}: ` : ''}{issue.message}
              </li>
            ))}
          </ul>
          {lastImportIssues.length > 10 && <p className="mt-2 text-xs text-warning-800">Y {lastImportIssues.length - 10} errores más.</p>}
        </div>
      )}
      {pdfAction.error && <Alert variant="error">{pdfAction.error}</Alert>}
      {!canRead && (
        <Alert variant="error">No tienes permiso clínico para consultar las mediciones de este paciente.</Alert>
      )}
      {canRead && !canWrite && (
        <Alert variant="info">
          Tienes acceso de lectura a las mediciones; la captura y las correcciones requieren permiso clínico de escritura.
        </Alert>
      )}
      {canRead && canWrite && !hasDataProcessingConsent && (
        <>
          <Alert variant="warning">Solicita y registra el consentimiento activo de tratamiento de datos antes de crear o corregir mediciones.</Alert>
          <ConsentCard patientId={patientId} onDataProcessingConsentChange={onDataProcessingConsentChange} />
        </>
      )}

      {canEdit && (
        <div className="grid grid-cols-1 gap-6 xl:grid-cols-2">
        <Card>
          <h3 className="mb-1 text-base font-semibold text-surface-900 dark:text-surface-100">Importar CSV Tanita</h3>
          <p className="mb-4 text-sm text-surface-500 dark:text-surface-400">
            Selecciona un archivo DATA.CSV o DATAX.CSV para revisar sus filas antes de guardarlas.
          </p>
          <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
            <div className="min-w-0 flex-1">
              <label htmlFor="tanita-csv-file" className="mb-1.5 block text-sm font-medium text-surface-700 dark:text-surface-300">
                Archivo CSV
              </label>
              <input
                ref={fileInput}
                id="tanita-csv-file"
                type="file"
                accept=".csv,text/csv"
                onChange={(event) => selectFile(event.target.files?.[0] || null)}
                className="block w-full text-sm text-surface-600 file:mr-3 file:rounded-lg file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-brand-700 hover:file:bg-brand-100 dark:text-surface-300 dark:file:bg-brand-900/30 dark:file:text-brand-300"
              />
            </div>
            <Button type="button" variant="secondary" onClick={previewCsv} disabled={!file || previewAction.busy}>
              {previewAction.busy ? 'Analizando…' : 'Previsualizar'}
            </Button>
          </div>
          {file && <p className="mt-2 text-xs text-surface-500">Seleccionado: {file.name}</p>}
          {previewAction.error && <Alert variant="error" className="mt-3">{previewAction.error}</Alert>}
          {importAction.error && <Alert variant="error" className="mt-3">{importAction.error}</Alert>}

          {preview && (
            <div className="mt-5 space-y-4" data-testid="tanita-import-preview">
              <div className="flex flex-wrap gap-2 text-sm">
                <Badge variant="success">{preview.rows.length} filas válidas</Badge>
                {preview.issues.length > 0 && <Badge variant="warning">{preview.issues.length} filas con problemas</Badge>}
                {preview.duplicate_candidates.length > 0 && (
                  <Badge variant="warning">{preview.duplicate_candidates.length} posibles duplicados</Badge>
                )}
              </div>
              {preview.rows.length > 0 && (
                <div className="overflow-x-auto rounded-lg border border-surface-200 dark:border-surface-700">
                  <table className="min-w-full text-left text-xs">
                    <thead className="bg-surface-50 text-surface-600 dark:bg-surface-900 dark:text-surface-300">
                      <tr>
                        <th className="px-3 py-2 font-semibold">Fila / fecha</th>
                        {previewMetrics.map((field) => (
                          <th key={field.key} className="whitespace-nowrap px-3 py-2 font-semibold">
                            {field.label}{field.unit ? ` (${field.unit})` : ''}
                          </th>
                        ))}
                        <th className="px-3 py-2 font-semibold">Segmentales</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-100 dark:divide-surface-700">
                      {preview.rows.slice(0, 20).map((row) => (
                        <tr key={row.row_number} className="text-surface-700 dark:text-surface-200">
                          <td className="whitespace-nowrap px-3 py-2">{row.row_number} · {fmtDateTime(row.measured_at)}</td>
                          {previewMetrics.map((field) => (
                            <td key={field.key} className="whitespace-nowrap px-3 py-2">
                              {formatValue(row.metrics[field.key], field.unit)}
                            </td>
                          ))}
                          <td className="px-3 py-2">{Object.keys(row.segmental_metrics).length || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                  {preview.rows.length > 20 && (
                    <p className="border-t border-surface-100 px-3 py-2 text-xs text-surface-500 dark:border-surface-700">
                      Se muestran las primeras 20 de {preview.rows.length} filas válidas.
                    </p>
                  )}
                </div>
              )}

              {preview.issues.length > 0 && (
                <div className="rounded-lg border border-warning-200 bg-warning-50/60 p-3 dark:border-warning-900 dark:bg-warning-950/20">
                  <h4 className="text-sm font-semibold text-warning-800 dark:text-warning-200">Filas no importables</h4>
                  <ul className="mt-2 space-y-1 text-xs text-warning-800 dark:text-warning-300">
                    {preview.issues.slice(0, 10).map((issue, index) => (
                      <li key={`${issue.row_number ?? 'header'}-${index}`}>
                        {issue.row_number ? `Fila ${issue.row_number}: ` : ''}{issue.message}
                      </li>
                    ))}
                  </ul>
                  {preview.issues.length > 10 && <p className="mt-2 text-xs text-warning-800">Y {preview.issues.length - 10} errores más.</p>}
                  <p className="mt-2 text-xs text-warning-800 dark:text-warning-300">
                    Al confirmar se importarán únicamente las filas válidas.
                  </p>
                </div>
              )}

              {preview.duplicate_candidates.length > 0 && (
                <div className="space-y-3 rounded-lg border border-warning-200 bg-warning-50/60 p-3 dark:border-warning-900 dark:bg-warning-950/20">
                  <div>
                    <h4 className="text-sm font-semibold text-warning-800 dark:text-warning-200">Posibles duplicados</h4>
                    <ul className="mt-2 space-y-1 text-xs text-warning-800 dark:text-warning-300">
                      {preview.duplicate_candidates.slice(0, 10).map((duplicate) => (
                        <li key={`${duplicate.row_number}-${duplicate.measured_at}`}>
                          Fila {duplicate.row_number} · {fmtDateTime(duplicate.measured_at)}
                          {duplicate.candidate_measurement_id
                            ? ` · coincide con la medición #${duplicate.candidate_measurement_id}`
                            : ` · repite la fila ${duplicate.matched_row_number}`}
                        </li>
                      ))}
                    </ul>
                  </div>
                  <label className="flex items-start gap-2 text-sm text-warning-900 dark:text-warning-200">
                    <input
                      type="checkbox"
                      checked={allowDuplicates}
                      onChange={(event) => setAllowDuplicates(event.target.checked)}
                      className="mt-1 rounded border-warning-400 text-brand-600 focus:ring-brand-500"
                    />
                    <span>He revisado los candidatos y confirmo que quiero importar también esas filas.</span>
                  </label>
                </div>
              )}

              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  onClick={importCsv}
                  disabled={preview.rows.length === 0 || importAction.busy || (preview.duplicate_candidates.length > 0 && !allowDuplicates)}
                >
                  {importAction.busy ? 'Importando…' : `Importar ${preview.rows.length} filas válidas`}
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => { setPreview(null); setFile(null); setAllowDuplicates(false); if (fileInput.current) fileInput.current.value = '' }}
                >
                  Cancelar
                </Button>
              </div>
            </div>
          )}
        </Card>

        <Card>
          <h3 className="mb-1 text-base font-semibold text-surface-900 dark:text-surface-100">Añadir medición manual</h3>
          <p className="mb-4 text-sm text-surface-500 dark:text-surface-400">
            Completa la fecha y las métricas disponibles; los campos en blanco se conservan como ausentes.
          </p>
          <form onSubmit={createManualMeasurement} className="space-y-4">
            <Input
              label="Fecha y hora de medición"
              type="datetime-local"
              value={manualDate}
              onChange={(event) => setManualDate(event.target.value)}
              required
            />
            <MetricInputGrid
              fields={METRIC_FIELDS}
              values={manualMetrics}
              onChange={(key, value) => setManualMetrics((current) => ({ ...current, [key]: value }))}
            />
            <details className="rounded-lg border border-surface-200 p-3 dark:border-surface-700">
              <summary className="cursor-pointer text-sm font-medium text-surface-700 dark:text-surface-200">Añadir datos segmentales</summary>
              <div className="mt-3 space-y-2">
                <MetricInputGrid
                  fields={SEGMENT_FIELDS}
                  values={manualSegments}
                  onChange={(key, value) => setManualSegments((current) => ({ ...current, [key]: value }))}
                />
                <p className="text-xs text-surface-500">La unidad de los valores segmentales depende del formato exportado y no se presupone aquí.</p>
              </div>
            </details>
            {manualValidationError && <Alert variant="error">{manualValidationError}</Alert>}
            {createAction.error && <Alert variant="error">{createAction.error}</Alert>}
            <div className="flex justify-end">
              <Button type="submit" disabled={createAction.busy}>
                {createAction.busy ? 'Guardando…' : 'Guardar medición'}
              </Button>
            </div>
          </form>
        </Card>
        </div>
      )}

      {canRead && <section data-testid="tanita-trend-section"><Card>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-semibold text-surface-900 dark:text-surface-100">Tendencias</h3>
            <p className="mt-1 text-sm text-surface-500">Solo se trazan valores numéricos disponibles.</p>
          </div>
          <div className="grid w-full grid-cols-1 gap-2 sm:grid-cols-2 lg:w-auto lg:grid-cols-4 lg:items-end">
            <div className="lg:w-64">
              <Select
                aria-label="Métrica de la tendencia"
                value={activeMetric?.key || ''}
                onChange={(event) => setSelectedMetric(event.target.value)}
                disabled={numericMetrics.length === 0}
                options={numericMetrics.length > 0
                  ? numericMetrics.map((field) => ({ value: field.key, label: `${field.label}${field.unit ? ` (${field.unit})` : ''}` }))
                  : [{ value: '', label: 'Sin métricas numéricas' }]}
              />
            </div>
            <Input
              id="tanita-report-start"
              label="Desde (PDF)"
              type="date"
              value={trendStartDate}
              onChange={(event) => setTrendStartDate(event.target.value)}
            />
            <Input
              id="tanita-report-end"
              label="Hasta (PDF)"
              type="date"
              value={trendEndDate}
              onChange={(event) => setTrendEndDate(event.target.value)}
            />
            <Button
              type="button"
              variant="secondary"
              onClick={downloadTrendPdf}
              disabled={!activeMetric || pdfAction.busy}
            >
              {pdfAction.busy ? 'Generando…' : 'Descargar informe gráfico'}
            </Button>
          </div>
        </div>
        {measurements.loading ? (
          <div data-testid="tanita-trend-loading"><Spinner /></div>
        ) : measurements.error ? (
          <Alert variant="error">{measurements.error}</Alert>
        ) : !activeMetric ? (
          <EmptyState title="Sin datos para graficar" description="Registra o importa mediciones numéricas para ver su evolución." />
        ) : (
          <TanitaTrendChart points={trendPoints} label={activeMetric.label} unit={activeMetric.unit} />
        )}
      </Card></section>}

      {canRead && <section className="space-y-3" aria-labelledby="tanita-history-title">
        <div>
          <h3 id="tanita-history-title" className="text-base font-semibold text-surface-900 dark:text-surface-100">Historial de mediciones</h3>
          <p className="mt-1 text-sm text-surface-500">Ordenado de la más reciente a la más antigua.</p>
        </div>
        {measurements.loading ? (
          <Card><div data-testid="tanita-history-loading"><Spinner /></div></Card>
        ) : measurements.error ? (
          <Alert variant="error">{measurements.error}</Alert>
        ) : (measurements.data || []).length === 0 ? (
          <Card>
            <EmptyState title="Sin mediciones Tanita" description="Importa un CSV o añade la primera medición manual para iniciar el historial." />
          </Card>
        ) : (
          <div className="space-y-3" data-testid="tanita-measurement-history">
            {measurements.data!.map((measurement) => (
              <div key={measurement.id} data-testid={`tanita-measurement-${measurement.id}`}>
                <MeasurementCard
                  measurement={measurement}
                  canWrite={canEdit}
                  onCorrect={() => startCorrection(measurement)}
                  onDownload={() => { void downloadMeasurementPdf(measurement.id) }}
                  downloadBusy={pdfAction.busy}
                />
              </div>
            ))}
          </div>
        )}
      </section>}

      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title="Corregir medición Tanita"
        size="xl"
      >
        {editing && (
          <form onSubmit={saveCorrection} className="space-y-4">
            <p className="text-sm text-surface-500">La corrección se registra con autor, fecha y motivo; el origen original de la medición se conserva.</p>
            <Input
              label="Fecha y hora de medición"
              type="datetime-local"
              value={editDate}
              onChange={(event) => setEditDate(event.target.value)}
              required
            />
            <MetricInputGrid
              fields={METRIC_FIELDS}
              values={editMetrics}
              onChange={(key, value) => setEditMetrics((current) => ({ ...current, [key]: value }))}
            />
            <details
              open={Object.keys(editing.segmental_metrics || {}).length > 0 || undefined}
              className="rounded-lg border border-surface-200 p-3 dark:border-surface-700"
            >
              <summary className="cursor-pointer text-sm font-medium text-surface-700 dark:text-surface-200">Datos segmentales</summary>
              <div className="mt-3 space-y-2">
                <MetricInputGrid
                  fields={SEGMENT_FIELDS}
                  values={editSegments}
                  onChange={(key, value) => setEditSegments((current) => ({ ...current, [key]: value }))}
                />
                <p className="text-xs text-surface-500">La unidad de los valores segmentales depende del formato exportado.</p>
              </div>
            </details>
            <Textarea
              label="Motivo de la corrección"
              rows={3}
              maxLength={500}
              value={correctionReason}
              onChange={(event) => setCorrectionReason(event.target.value)}
              required
            />
            {editValidationError && <Alert variant="error">{editValidationError}</Alert>}
            {correctionAction.error && <Alert variant="error">{correctionAction.error}</Alert>}
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setEditing(null)}>Cancelar</Button>
              <Button type="submit" disabled={correctionAction.busy}>
                {correctionAction.busy ? 'Guardando…' : 'Guardar corrección'}
              </Button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  )
}