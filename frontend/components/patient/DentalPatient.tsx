'use client'

import { useEffect, useRef, useState } from 'react'
import { Alert, Badge, Button, Card, Input, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, getIntlLocale, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useClinicConfig } from '@/lib/useClinicConfig'

const TOOTH_ROWS: [string, number[]][] = [
  ['Permanentes · superior', [18, 17, 16, 15, 14, 13, 12, 11, 21, 22, 23, 24, 25, 26, 27, 28]],
  ['Permanentes · inferior', [48, 47, 46, 45, 44, 43, 42, 41, 31, 32, 33, 34, 35, 36, 37, 38]],
  ['Temporales · superior', [55, 54, 53, 52, 51, 61, 62, 63, 64, 65]],
  ['Temporales · inferior', [85, 84, 83, 82, 81, 71, 72, 73, 74, 75]],
]
const SURFACES = [
  ['vestibular', 'Vestibular'], ['lingual_palatino', 'Lingual / palatino'], ['mesial', 'Mesial'],
  ['distal', 'Distal'], ['oclusal_incisal', 'Oclusal / incisal'],
] as const
const FINDINGS = [
  ['sano', 'Sano'], ['caries', 'Caries'], ['obturacion', 'Obturación'], ['corona', 'Corona'],
  ['endodoncia', 'Endodoncia'], ['implante', 'Implante'], ['extraccion_indicada', 'Extracción indicada'],
  ['ausente', 'Ausente'], ['puente', 'Puente'],
]
const PERIODONTAL_SITES = ['mesiobuccal', 'buccal', 'distobuccal', 'mesiolingual', 'lingual', 'distolingual']

type Props = { patientId: number; canRead: boolean; canWrite: boolean; canManageBilling: boolean }
type ChartState = { finding: string; planned?: boolean; note?: string }
type PeriodontalState = { pocket_depth_mm?: number | null; recession_mm?: number | null; bleeding?: boolean | null; plaque?: boolean | null }

export default function DentalPatient({ patientId, canRead, canWrite, canManageBilling }: Props) {
  const chart = useLoad<any>(`/dental/patients/${patientId}/chart`)
  const clinicConfig = useClinicConfig()
  const hasPeriodontogram = clinicConfig.isEnabled('periodontogram')
  const hasTreatmentPlans = clinicConfig.isEnabled('dental_treatment_plans')
  const plans = useLoad<any[]>(hasTreatmentPlans ? `/dental/patients/${patientId}/plans` : null)
  const catalog = useLoad<any[]>(hasTreatmentPlans ? '/dental/catalog' : null)
  const catalogItems = catalog.data ?? []
  const [odontogram, setOdontogram] = useState<Record<string, Record<string, ChartState>>>({})
  const [periodontogram, setPeriodontogram] = useState<Record<string, Record<string, PeriodontalState>>>({})
  const [note, setNote] = useState('')
  const [selectedTooth, setSelectedTooth] = useState<number>(11)
  const [planTitle, setPlanTitle] = useState('')
  const [installmentAmount, setInstallmentAmount] = useState('')
  const [installmentDate, setInstallmentDate] = useState(new Date().toISOString().slice(0, 10))
  const [paymentMethod, setPaymentMethod] = useState('cash')
  const [catalogItemId, setCatalogItemId] = useState('')
  const [planTooth, setPlanTooth] = useState('')
  const [planSurface, setPlanSurface] = useState('')
  const [signatureDrawn, setSignatureDrawn] = useState(false)
  const [signingPlanId, setSigningPlanId] = useState<number | null>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const drawing = useRef(false)
  const act = useAction()

  useEffect(() => {
    const current = chart.data?.current
    if (!current) return
    setOdontogram(current.odontogram || {})
    setPeriodontogram(current.periodontogram || {})
    setNote(current.note || '')
  }, [chart.data?.current])

  const toothKey = String(selectedTooth)
  const toothSurfaces = odontogram[toothKey] || {}
  const toothSites = periodontogram[toothKey] || {}
  const saveChart = () => act.run(async () => {
    await api(`/dental/patients/${patientId}/chart`, {
      method: 'PUT',
      json: { odontogram, periodontogram: hasPeriodontogram ? periodontogram : {}, note },
    })
    await chart.reload()
  })

  const setSurfaceValue = (key: string, value: Partial<ChartState>) => {
    setOdontogram((current) => {
      const previous = current[toothKey]?.[key]
      return {
        ...current,
        [toothKey]: {
          ...current[toothKey],
          [key]: { ...previous, ...value, finding: value.finding ?? previous?.finding ?? 'sano' },
        },
      }
    })
  }

  const setPeriodontalValue = (site: string, key: keyof PeriodontalState, value: number | boolean | null) => {
    setPeriodontogram((current) => ({
      ...current,
      [toothKey]: { ...current[toothKey], [site]: { ...current[toothKey]?.[site], [key]: value } },
    }))
  }

  const createPlan = () => act.run(async () => {
    const path = planTitle.trim()
      ? `/dental/patients/${patientId}/plans`
      : `/dental/patients/${patientId}/plans/from-chart`
    const result = await api<any>(path, {
      method: 'POST',
      ...(planTitle.trim() ? { json: { title: planTitle.trim() } } : {}),
    })
    setPlanTitle('')
    await plans.reload()
    return result
  })

  const transitionPlan = (planId: number, status: 'delivered' | 'rejected') => act.run(async () => {
    await api(`/dental/plans/${planId}/status`, { method: 'PATCH', json: { status } })
    await plans.reload()
  })

  const addPlanItem = (plan: any) => act.run(async () => {
    if (!catalogItemId || !plan.phases?.length) throw new Error('Selecciona una prestación y una fase disponible.')
    await api(`/dental/plans/${plan.id}/items`, {
      method: 'POST',
      json: {
        phase_id: plan.phases[0].id,
        catalog_item_id: Number(catalogItemId),
        tooth_number: planTooth ? Number(planTooth) : null,
        surface: planSurface || null,
      },
    })
    setPlanTooth('')
    setPlanSurface('')
    await plans.reload()
  })

  const acceptPlan = (planId: number) => act.run(async () => {
    const signature = canvas.current?.toDataURL('image/png')
    if (!signatureDrawn || !signature) throw new Error('Dibuja la firma de aceptación antes de continuar.')
    await api(`/dental/plans/${planId}/accept`, { method: 'POST', json: { signature } })
    setSignatureDrawn(false)
    setSigningPlanId(null)
    await plans.reload()
  })

  const createInstallment = (planId: number) => act.run(async () => {
    await api(`/dental/plans/${planId}/installments`, {
      method: 'POST', json: { amount: Number(installmentAmount), due_date: installmentDate },
    })
    setInstallmentAmount('')
    await plans.reload()
  })

  const payInstallment = (id: number) => act.run(async () => {
    await api(`/dental/installments/${id}/pay`, { method: 'POST', json: { method: paymentMethod } })
    await plans.reload()
  })

  const signatureStart = (event: React.PointerEvent<HTMLCanvasElement>) => {
    const target = event.currentTarget
    const bounds = target.getBoundingClientRect()
    const context = target.getContext('2d')
    if (!context) return
    target.setPointerCapture(event.pointerId)
    context.beginPath()
    context.moveTo((event.clientX - bounds.left) * target.width / bounds.width, (event.clientY - bounds.top) * target.height / bounds.height)
    drawing.current = true
  }
  const signatureMove = (event: React.PointerEvent<HTMLCanvasElement>) => {
    if (!drawing.current || !canvas.current) return
    const target = canvas.current
    const bounds = target.getBoundingClientRect()
    const context = target.getContext('2d')
    if (!context) return
    context.lineWidth = 2
    context.lineCap = 'round'
    context.strokeStyle = '#172554'
    context.lineTo((event.clientX - bounds.left) * target.width / bounds.width, (event.clientY - bounds.top) * target.height / bounds.height)
    context.stroke()
    setSignatureDrawn(true)
  }
  const clearSignature = () => {
    const context = canvas.current?.getContext('2d')
    if (canvas.current && context) context.clearRect(0, 0, canvas.current.width, canvas.current.height)
    setSignatureDrawn(false)
  }

  if (!canRead) return <Alert variant="error">No tienes permiso para consultar la historia clínica dental.</Alert>

  return (
    <div className="space-y-5" data-testid="dental-patient">
      {act.error && <Alert variant="error">{act.error}</Alert>}
      {chart.error && <Alert variant="error">{chart.error}</Alert>}
      {plans.error && <Alert variant="error">{plans.error}</Alert>}
      {chart.loading ? <Card><Spinner /></Card> : (
        <>
          <Card>
            <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
              <div><h2 className="text-lg font-semibold text-surface-900">Odontograma FDI</h2><p className="text-sm text-surface-500">Selecciona una pieza para registrar hallazgos por cara y tratamientos planificados.</p></div>
              {canWrite && <Button onClick={saveChart} disabled={act.busy}>Guardar revisión</Button>}
            </div>
            <div className="space-y-4">
              {TOOTH_ROWS.map(([label, teeth]) => (
                <div key={label}>
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-wide text-surface-500">{label}</h3>
                  <div className="flex flex-wrap gap-1.5">
                    {teeth.map((tooth) => {
                      const states = Object.values(odontogram[String(tooth)] || {})
                      const abnormal = states.some((state) => state.finding !== 'sano')
                      return <button key={tooth} type="button" aria-pressed={selectedTooth === tooth} onClick={() => setSelectedTooth(tooth)} className={`h-9 min-w-9 rounded border px-2 text-xs font-semibold ${selectedTooth === tooth ? 'border-brand-600 bg-brand-600 text-white' : abnormal ? 'border-warning-400 bg-warning-50 text-warning-800' : 'border-surface-300 bg-white text-surface-700'}`}>{tooth}</button>
                    })}
                  </div>
                </div>
              ))}
            </div>
            <div className={`mt-5 grid gap-5 border-t border-surface-200 pt-5 ${hasPeriodontogram ? 'lg:grid-cols-2' : 'lg:grid-cols-1'}`}>
              <section>
                <h3 className="mb-3 font-semibold text-surface-900">Pieza {selectedTooth} · odontograma</h3>
                <div className="space-y-3">
                  {SURFACES.map(([key, label]) => {
                    const state = toothSurfaces[key] || { finding: 'sano', planned: false }
                    return <div key={key} className="grid gap-2 rounded-lg border border-surface-200 p-3 sm:grid-cols-[1fr_1fr_auto] sm:items-center">
                      <div className="text-sm font-medium text-surface-700">{label}</div>
                      <Select label="Estado" value={state.finding || 'sano'} disabled={!canWrite} onChange={(event) => setSurfaceValue(key, { finding: event.target.value })} options={FINDINGS.map(([value, name]) => ({ value, label: name }))} />
                      <label className="flex items-center gap-2 text-xs text-surface-600"><input type="checkbox" disabled={!canWrite} checked={Boolean(state.planned)} onChange={(event) => setSurfaceValue(key, { planned: event.target.checked })} />Planificado</label>
                      {state.finding !== 'sano' && <Input label="Nota de cara" disabled={!canWrite} value={state.note || ''} onChange={(event) => setSurfaceValue(key, { note: event.target.value })} />}
                    </div>
                  })}
                </div>
              </section>
              {hasPeriodontogram && <section>
                <h3 className="mb-3 font-semibold text-surface-900">Pieza {selectedTooth} · periodontograma (mm)</h3>
                <div className="space-y-2">
                  {PERIODONTAL_SITES.map((site) => {
                    const state = toothSites[site] || {}
                    return <div key={site} className="grid grid-cols-[1fr_70px_70px_auto] items-end gap-2 rounded-lg border border-surface-200 p-2">
                      <span className="pb-2 text-xs text-surface-700">{site}</span>
                      <Input label="Bolsa" type="number" min="0" max="20" disabled={!canWrite} value={state.pocket_depth_mm ?? ''} onChange={(event) => setPeriodontalValue(site, 'pocket_depth_mm', event.target.value === '' ? null : Number(event.target.value))} />
                      <Input label="Recesión" type="number" min="0" max="20" disabled={!canWrite} value={state.recession_mm ?? ''} onChange={(event) => setPeriodontalValue(site, 'recession_mm', event.target.value === '' ? null : Number(event.target.value))} />
                      <label className="flex items-center gap-1 pb-2 text-[11px] text-surface-600"><input type="checkbox" disabled={!canWrite} checked={Boolean(state.bleeding)} onChange={(event) => setPeriodontalValue(site, 'bleeding', event.target.checked)} />Sangrado</label>
                    </div>
                  })}
                </div>
              </section>}
            </div>
            <div className="mt-4"><Textarea label="Nota de la revisión" rows={3} disabled={!canWrite} value={note} onChange={(event) => setNote(event.target.value)} /></div>
            {chart.data?.history?.length > 0 && <p className="mt-3 text-xs text-surface-500">Última revisión: {new Date(chart.data.current.created_at).toLocaleString(getIntlLocale())} · {chart.data.current.recorded_by || 'Profesional'}</p>}
          </Card>

          {hasTreatmentPlans && <Card>
            <div className="mb-4 flex flex-wrap items-end justify-between gap-3">
              <div><h2 className="text-lg font-semibold text-surface-900">Planes de tratamiento y presupuestos</h2><p className="text-sm text-surface-500">Los importes se asignan desde el catálogo de prestaciones de la clínica.</p></div>
              {canWrite && <div className="flex flex-wrap items-end gap-2"><Input label="Título opcional" value={planTitle} onChange={(event) => setPlanTitle(event.target.value)} placeholder="Plan dental" /><Button onClick={createPlan} disabled={act.busy}>{planTitle.trim() ? 'Crear borrador' : 'Generar desde odontograma'}</Button></div>}
            </div>
            {plans.loading ? <Spinner /> : !plans.data?.length ? <p className="text-sm text-surface-500">Todavía no hay planes de tratamiento.</p> : (
              <div className="space-y-4">
                {plans.data.map((plan: any) => <section key={plan.id} className="rounded-xl border border-surface-200 p-4" data-testid={`dental-plan-${plan.id}`}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div><h3 className="font-semibold text-surface-900">{plan.title}</h3><div className="mt-1 flex items-center gap-2"><Badge variant={plan.status === 'accepted' ? 'success' : plan.status === 'rejected' ? 'danger' : 'neutral'}>{({ draft: 'Borrador', delivered: 'Entregado', accepted: 'Aceptado', rejected: 'Rechazado' } as Record<string, string>)[plan.status] || plan.status}</Badge><span className="text-sm text-surface-600">Total: {money(plan.total)}</span></div></div>
                    {canWrite && plan.status === 'draft' && <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => transitionPlan(plan.id, 'delivered')}>Marcar entregado</Button>}
                  </div>
                  {plan.notes && <p className="mt-2 text-sm text-surface-600 whitespace-pre-wrap">{plan.notes}</p>}
                  <div className="mt-4 space-y-3">
                    {plan.phases.map((phase: any) => <div key={phase.id} className="rounded-lg bg-surface-50 p-3"><h4 className="text-sm font-semibold text-surface-800">{phase.name}</h4>{phase.items.length ? <ul className="mt-2 space-y-1">{phase.items.map((item: any) => <li key={item.id} className="flex justify-between gap-3 text-xs text-surface-600"><span>{item.name}</span><span>{item.unit_price ? money(item.total) : 'Sin tarifa'}</span></li>)}</ul> : <p className="mt-1 text-xs text-surface-500">Sin prestaciones añadidas.</p>}</div>)}
                  </div>
                  {canWrite && plan.status === 'draft' && catalogItems.length > 0 && <div className="mt-4 grid gap-2 border-t border-surface-200 pt-4 sm:grid-cols-[2fr_1fr_1fr_auto]">
                    <Select label="Prestación del catálogo" value={catalogItemId} onChange={(event) => setCatalogItemId(event.target.value)} options={[{ value: '', label: 'Seleccionar prestación' }, ...catalogItems.map((item: any) => ({ value: String(item.id), label: `${item.name} · ${money(item.price)}` }))]} />
                    <Input label="Pieza FDI (opcional)" type="number" value={planTooth} onChange={(event) => setPlanTooth(event.target.value)} />
                    <Select label="Cara (opcional)" disabled={!planTooth} value={planSurface} onChange={(event) => setPlanSurface(event.target.value)} options={[{ value: '', label: 'Sin cara' }, ...SURFACES.map(([value, label]) => ({ value, label }))]} />
                    <Button className="self-end" size="sm" disabled={act.busy || !catalogItemId} onClick={() => addPlanItem(plan)}>Añadir prestación</Button>
                  </div>}
                  {canWrite && plan.status === 'delivered' && <div className="mt-4 border-t border-surface-200 pt-4"><p className="mb-2 text-sm font-medium text-surface-800">Firma de aceptación del paciente</p>{signingPlanId === plan.id ? <><canvas ref={canvas} width={600} height={120} className="w-full touch-none rounded border border-surface-300 bg-white" onPointerDown={signatureStart} onPointerMove={signatureMove} onPointerUp={() => { drawing.current = false }} onPointerCancel={() => { drawing.current = false }} aria-label="Área para firmar la aceptación del presupuesto" /><div className="mt-2 flex gap-2"><Button size="sm" variant="secondary" onClick={clearSignature}>Limpiar firma</Button><Button size="sm" disabled={act.busy || !signatureDrawn} onClick={() => acceptPlan(plan.id)}>Aceptar y firmar</Button><Button size="sm" variant="ghost" disabled={act.busy} onClick={() => transitionPlan(plan.id, 'rejected')}>Rechazar</Button></div></> : <Button size="sm" variant="secondary" onClick={() => { setSigningPlanId(plan.id); setSignatureDrawn(false) }}>Firmar aceptación</Button>}</div>}
                  {canManageBilling && plan.status === 'accepted' && <div className="mt-4 border-t border-surface-200 pt-4"><h4 className="mb-2 text-sm font-semibold text-surface-800">Pagos fraccionados</h4><div className="grid gap-2 sm:grid-cols-[1fr_1fr_1fr_auto]"><Input label="Importe total" type="number" min="0.01" step="0.01" value={installmentAmount} onChange={(event) => setInstallmentAmount(event.target.value)} /><Input label="Vencimiento" type="date" value={installmentDate} onChange={(event) => setInstallmentDate(event.target.value)} /><Select label="Método" value={paymentMethod} onChange={(event) => setPaymentMethod(event.target.value)} options={[{ value: 'cash', label: 'Efectivo' }, { value: 'card', label: 'Tarjeta' }, { value: 'transfer', label: 'Transferencia' }]} /><Button className="self-end" disabled={act.busy || !installmentAmount} onClick={() => createInstallment(plan.id)}>Añadir cuota</Button></div><div className="mt-3 space-y-2">{plan.installments.map((installment: any) => <div key={installment.id} className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-surface-50 px-3 py-2 text-sm"><span>{money(installment.amount)} · vence {installment.due_date} · {installment.status === 'paid' ? `Pagado · factura #${installment.invoice_id}` : 'Pendiente'}</span>{installment.status === 'scheduled' && <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => payInstallment(installment.id)}>Registrar pago y emitir factura</Button>}</div>)}</div></div>}
                </section>)}
              </div>
            )}
            {catalog.data && <p className="mt-3 text-xs text-surface-500">Prestaciones configuradas en catálogo: {catalog.data.length}</p>}
          </Card>}
        </>
      )}
    </div>
  )
}