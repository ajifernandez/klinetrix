'use client'

import { useState, type FormEvent } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Input, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { ConsentCard } from '@/components/patient/PatientAdmin'

type DiagnosticResultValue = { label: string; value: string; unit: string | null }
type DiagnosticResult = {
  id: number
  performed_at: string
  result_summary: string | null
  structured_values: DiagnosticResultValue[]
  source: 'manual' | 'document_review'
  provenance: string
  clinical_document_id: number | null
}
type DiagnosticOrder = {
  id: number
  test_code: string | null
  test_name: string
  indication: string | null
  status: 'requested' | 'scheduled' | 'completed' | 'cancelled'
  requested_at: string
  scheduled_at: string | null
  result: DiagnosticResult | null
}

function localDateTime() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export default function DiagnosticWorkflow({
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
  const orders = useLoad<DiagnosticOrder[]>(
    canRead ? `/doctor/patients/${patientId}/diagnostics/orders` : null,
  )
  const action = useAction()
  const [testCode, setTestCode] = useState('')
  const [testName, setTestName] = useState('')
  const [indication, setIndication] = useState('')
  const [scheduleOrderId, setScheduleOrderId] = useState<number | null>(null)
  const [scheduledAt, setScheduledAt] = useState(localDateTime())
  const [resultOrderId, setResultOrderId] = useState<number | null>(null)
  const [performedAt, setPerformedAt] = useState(localDateTime())
  const [resultSummary, setResultSummary] = useState('')
  const [structuredValuesText, setStructuredValuesText] = useState('')
  const [source, setSource] = useState<'manual' | 'document_review'>('manual')
  const [provenance, setProvenance] = useState('')
  const [clinicalDocumentId, setClinicalDocumentId] = useState('')

  const reload = () => orders.reload()

  const createOrder = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const saved = await action.run(() => api(
      `/doctor/patients/${patientId}/diagnostics/orders`,
      {
        method: 'POST',
        json: {
          test_code: testCode.trim() || null,
          test_name: testName.trim(),
          indication: indication.trim() || null,
        },
      },
    ))
    if (!saved) return
    setTestCode('')
    setTestName('')
    setIndication('')
    await reload()
  }

  const scheduleOrder = async (event: FormEvent<HTMLFormElement>, orderId: number) => {
    event.preventDefault()
    const saved = await action.run(() => api(
      `/doctor/patients/${patientId}/diagnostics/orders/${orderId}`,
      { method: 'PATCH', json: { status: 'scheduled', scheduled_at: new Date(scheduledAt).toISOString() } },
    ))
    if (!saved) return
    setScheduleOrderId(null)
    await reload()
  }

  const cancelOrder = async (orderId: number) => {
    const saved = await action.run(() => api(
      `/doctor/patients/${patientId}/diagnostics/orders/${orderId}`,
      { method: 'PATCH', json: { status: 'cancelled' } },
    ))
    if (saved) await reload()
  }

  const createResult = async (event: FormEvent<HTMLFormElement>, orderId: number) => {
    event.preventDefault()
    const structuredValues = structuredValuesText.split('\n').map((line) => {
      const [label, value, unit] = line.split('|').map((part) => part.trim())
      return label && value ? { label, value, unit: unit || null } : null
    }).filter((value): value is DiagnosticResultValue => value !== null)
    const saved = await action.run(() => api(
      `/doctor/patients/${patientId}/diagnostics/orders/${orderId}/results`,
      {
        method: 'POST',
        json: {
          performed_at: new Date(performedAt).toISOString(),
          result_summary: resultSummary.trim() || null,
          structured_values: structuredValues,
          source,
          provenance: provenance.trim(),
          clinical_document_id: clinicalDocumentId ? Number(clinicalDocumentId) : null,
        },
      },
    ))
    if (!saved) return
    setResultOrderId(null)
    setPerformedAt(localDateTime())
    setResultSummary('')
    setStructuredValuesText('')
    setProvenance('')
    setClinicalDocumentId('')
    await reload()
  }

  return (
    <div className="space-y-5" data-testid="diagnostic-workflow">
      <div>
        <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100">Diagnóstico ambulatorio</h2>
        <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">Mantén separados la solicitud, el resultado estructurado y el informe clínico. No se conectan laboratorios externos ni se generan diagnósticos automáticos.</p>
      </div>

      {!hasDataProcessingConsent && (
        <>
          <Alert variant="warning">Solicita y registra el consentimiento activo de tratamiento de datos antes de crear solicitudes o resultados.</Alert>
          <ConsentCard patientId={patientId} onDataProcessingConsentChange={onDataProcessingConsentChange} />
        </>
      )}
      {action.error && <Alert variant="error">{action.error}</Alert>}

      {canWrite && hasDataProcessingConsent && (
        <Card>
          <h3 className="mb-4 text-base font-semibold text-surface-900 dark:text-surface-100">Nueva solicitud de prueba</h3>
          <form onSubmit={createOrder} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Input label="Código (opcional)" maxLength={64} value={testCode} onChange={(event) => setTestCode(event.target.value)} />
              <Input label="Prueba solicitada" required minLength={2} maxLength={160} value={testName} onChange={(event) => setTestName(event.target.value)} />
            </div>
            <Textarea label="Motivo o contexto de la solicitud" rows={2} maxLength={5000} value={indication} onChange={(event) => setIndication(event.target.value)} />
            <Button type="submit" disabled={action.busy || !testName.trim()}>Crear solicitud</Button>
          </form>
        </Card>
      )}

      <div>
        <h3 className="mb-3 text-base font-semibold text-surface-900 dark:text-surface-100">Solicitudes, resultados e informes</h3>
        {orders.loading ? <Spinner /> : orders.error ? <Alert variant="error">{orders.error}</Alert> : !orders.data?.length ? (
          <EmptyState title="Sin solicitudes diagnósticas" description="Las pruebas solicitadas aparecerán aquí con su estado y, cuando estén disponibles, sus resultados e informes asociados." />
        ) : (
          <div className="space-y-3">
            {orders.data.map((order) => (
              <Card key={order.id} data-testid={`diagnostic-order-${order.id}`}>
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h4 className="font-semibold text-surface-900 dark:text-surface-100">{order.test_name}</h4>
                      <Badge variant={order.status === 'completed' ? 'success' : order.status === 'cancelled' ? 'neutral' : 'warning'}>
                        {order.status === 'requested' ? 'Solicitada' : order.status === 'scheduled' ? 'Programada' : order.status === 'completed' ? 'Completada' : 'Cancelada'}
                      </Badge>
                    </div>
                    <p className="mt-1 text-xs text-surface-500">{order.test_code ? `Código ${order.test_code} · ` : ''}Solicitud: {fmtDateTime(order.requested_at)}{order.scheduled_at ? ` · Programada: ${fmtDateTime(order.scheduled_at)}` : ''}</p>
                    {order.indication && <p className="mt-2 whitespace-pre-wrap text-sm text-surface-600 dark:text-surface-300">{order.indication}</p>}
                  </div>
                  {canWrite && hasDataProcessingConsent && ['requested', 'scheduled'].includes(order.status) && (
                    <div className="flex flex-wrap gap-2">
                      {order.status === 'requested' && <Button size="sm" variant="secondary" onClick={() => setScheduleOrderId(scheduleOrderId === order.id ? null : order.id)}>Programar</Button>}
                      <Button size="sm" variant="secondary" onClick={() => setResultOrderId(resultOrderId === order.id ? null : order.id)}>Registrar resultado</Button>
                      <Button size="sm" variant="secondary" onClick={() => cancelOrder(order.id)}>Cancelar</Button>
                    </div>
                  )}
                </div>

                {scheduleOrderId === order.id && (
                  <form className="mt-4 flex flex-wrap items-end gap-3 border-t border-surface-100 pt-4 dark:border-surface-800" onSubmit={(event) => scheduleOrder(event, order.id)}>
                    <Input label="Fecha programada" type="datetime-local" required value={scheduledAt} onChange={(event) => setScheduledAt(event.target.value)} />
                    <Button size="sm" type="submit" disabled={action.busy}>Guardar programación</Button>
                  </form>
                )}

                {resultOrderId === order.id && (
                  <form className="mt-4 space-y-3 border-t border-surface-100 pt-4 dark:border-surface-800" onSubmit={(event) => createResult(event, order.id)}>
                    <div className="grid gap-3 sm:grid-cols-2">
                      <Input label="Fecha de realización" type="datetime-local" required value={performedAt} onChange={(event) => setPerformedAt(event.target.value)} />
                      <Select label="Origen del resultado" value={source} onChange={(event) => setSource(event.target.value as 'manual' | 'document_review')} options={[
                        { value: 'manual', label: 'Captura manual' },
                        { value: 'document_review', label: 'Revisión de informe clínico' },
                      ]} />
                    </div>
                    <Textarea label="Resumen del resultado (opcional)" rows={3} maxLength={5000} value={resultSummary} onChange={(event) => setResultSummary(event.target.value)} />
                    <Textarea label="Valores estructurados (una fila: etiqueta | valor | unidad opcional)" rows={4} value={structuredValuesText} onChange={(event) => setStructuredValuesText(event.target.value)} />
                    <Input label="Procedencia (equipo, operador o informe)" required minLength={2} maxLength={240} value={provenance} onChange={(event) => setProvenance(event.target.value)} />
                    {source === 'document_review' && <Input label="ID de informe clínico emitido" type="number" min={1} required value={clinicalDocumentId} onChange={(event) => setClinicalDocumentId(event.target.value)} />}
                    <div className="flex gap-2">
                      <Button size="sm" type="submit" disabled={action.busy || (!resultSummary.trim() && !structuredValuesText.trim())}>Guardar resultado</Button>
                      <Button size="sm" variant="secondary" onClick={() => setResultOrderId(null)}>Cerrar</Button>
                    </div>
                  </form>
                )}

                {order.result && (
                  <div className="mt-4 border-t border-surface-100 pt-4 dark:border-surface-800" data-testid={`diagnostic-result-${order.result.id}`}>
                    <p className="text-xs text-surface-500">Resultado: {fmtDateTime(order.result.performed_at)} · Origen: {order.result.source === 'manual' ? 'captura manual' : 'revisión de informe'} · Procedencia: {order.result.provenance}</p>
                    {order.result.clinical_document_id && <p className="mt-1 text-xs text-surface-500">Informe clínico vinculado: #{order.result.clinical_document_id}</p>}
                    {order.result.result_summary && <p className="mt-2 whitespace-pre-wrap text-sm text-surface-700 dark:text-surface-300">{order.result.result_summary}</p>}
                    {order.result.structured_values.length > 0 && (
                      <ul className="mt-2 space-y-1 text-sm text-surface-700 dark:text-surface-300">
                        {order.result.structured_values.map((value, index) => <li key={`${order.result?.id}-${index}`}>{value.label}: {value.value}{value.unit ? ` ${value.unit}` : ''}</li>)}
                      </ul>
                    )}
                  </div>
                )}
              </Card>
            ))}
          </div>
        )}
      </div>
    </div>
  )
}