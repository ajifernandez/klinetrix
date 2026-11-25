'use client'

import { useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Modal, Select, Spinner, Table, Td, Toggle, Tr } from '@/components/ui/components'
import { IconSettings, IconClock } from '@/components/ui/icons'
import { api, fmtDateTime, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

/** Calculate days remaining until expires_at, or null if no expiry. */
function daysRemaining(expiresAt: string | null): number | null {
  if (!expiresAt) return null
  const diff = new Date(expiresAt).getTime() - Date.now()
  return Math.max(0, Math.ceil(diff / (1000 * 60 * 60 * 24)))
}

/** Format the trial status badge for an add-on. */
function trialBadge(expiresAt: string | null, enabled: boolean) {
  const days = daysRemaining(expiresAt)
  if (days === null) {
    return enabled ? <Badge variant="success">Permanente</Badge> : null
  }
  if (days === 0) {
    return <Badge variant="danger">Expirado</Badge>
  }
  return <Badge variant="warning">{days}d restantes</Badge>
}

/** Superadmin: plan assignment + which add-ons this clinic has (and at what negotiated price). */
export default function ClinicCommercial({ clinicId, planId, billableWorkstations, onChange }: { clinicId: number; planId: number | null; billableWorkstations: number; onChange: () => void }) {
  const addons = useLoad<any[]>(`/platform/clinics/${clinicId}/addons`)
  const plans = useLoad<any[]>('/billing/plans')
  const [plan, setPlan] = useState(planId ? String(planId) : '')
  const [prices, setPrices] = useState<Record<string, string>>({})
  const [qty, setQty] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  const [workstations, setWorkstations] = useState(String(billableWorkstations || 1))
  const [preview, setPreview] = useState<any>(null)
  const hist = useLoad<any[]>(`/platform/clinics/${clinicId}/history`)
  const act = useAction()
  useEffect(() => setWorkstations(String(billableWorkstations || 1)), [billableWorkstations])
  const saveWorkstations = () => act.run(async () => {
    await api(`/platform/clinics/${clinicId}`, { method: 'PATCH', json: { billable_workstations: Number(workstations) } })
    setMsg('Puestos simultáneos contratados actualizados')
    onChange()
  })

  const setAddon = (a: any, enabled: boolean, expiresAt?: string | null) => act.run(async () => {
    const custom = prices[a.code] ?? (a.custom_price ?? '')
    await api(`/platform/clinics/${clinicId}/addons/${a.code}`, {
      method: 'PUT',
      json: {
        enabled,
        custom_price: custom === '' ? null : Number(custom),
        quantity: Number(qty[a.code] ?? a.quantity ?? 1),
        expires_at: expiresAt,
      },
    })
    setMsg(`${a.name}: ${enabled ? 'activado' : 'desactivado'}`)
    addons.reload()
    hist.reload()
    onChange()
  })

  const startTrial = (a: any, days: number) => act.run(async () => {
    const expiresAt = new Date(Date.now() + days * 24 * 60 * 60 * 1000).toISOString()
    const custom = prices[a.code] ?? (a.custom_price ?? '')
    await api(`/platform/clinics/${clinicId}/addons/${a.code}`, {
      method: 'PUT',
      json: {
        enabled: true,
        custom_price: custom === '' ? null : Number(custom),
        quantity: Number(qty[a.code] ?? a.quantity ?? 1),
        expires_at: expiresAt,
        notes: `Trial ${days} días iniciado por superadmin`,
      },
    })
    setMsg(`${a.name}: trial de ${days} días iniciado`)
    addons.reload()
    hist.reload()
    onChange()
  })

  const revokeTrial = (a: any) => act.run(async () => {
    const custom = prices[a.code] ?? (a.custom_price ?? '')
    await api(`/platform/clinics/${clinicId}/addons/${a.code}`, {
      method: 'PUT',
      json: {
        enabled: false,
        custom_price: custom === '' ? null : Number(custom),
        quantity: Number(qty[a.code] ?? a.quantity ?? 1),
        expires_at: null,
      },
    })
    setMsg(`${a.name}: trial revocado y desactivado`)
    addons.reload()
    hist.reload()
    onChange()
  })
  const assign = () => act.run(async () => { await api(`/billing/clinics/${clinicId}/assign-plan?plan_id=${plan}`, { method: 'POST' }); setMsg('Plan actualizado'); hist.reload(); onChange() })

  return (
    <Card className="mb-6">
      <div className="flex items-center gap-2 mb-4"><IconSettings className="w-5 h-5 text-surface-400" /><h2 className="text-base font-semibold text-surface-900">Plan, puestos contratados y add-ons</h2></div>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-3">{msg}</Alert>}
      <div className="flex items-end gap-3 mb-6 max-w-lg">
        <div className="flex-1"><Select label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)} options={[{ value: '', label: 'Selecciona…' }, ...(plans.data || []).map((p) => ({ value: String(p.id), label: `${p.name} — ${money(p.monthly_price)} (${p.included_workstations} puestos · ${p.doctors_limit} profesionales)` }))]} /></div>
        <Button onClick={assign} disabled={!plan || act.busy || Number(plan) === planId}>Asignar plan</Button>
        <Button variant="secondary" onClick={() => act.run(async () => setPreview(await api<any>(`/platform/clinics/${clinicId}/preview`)))}>Previsualizar factura</Button>
      </div>
      <div className="flex flex-wrap items-end gap-3 mb-6">
        <div className="w-56"><input aria-label="Puestos simultáneos contratados" type="number" min={1} max={500} value={workstations} onChange={(e) => setWorkstations(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm" /><p className="text-xs text-surface-500 mt-1">Puestos simultáneos contratados</p></div>
        <Button size="sm" variant="secondary" onClick={saveWorkstations} disabled={act.busy || Number(workstations) < 1}>Guardar puestos</Button>
        <p className="text-xs text-surface-500 max-w-xl">Se usa para el cálculo contractual y de facturas; no identifica ni bloquea equipos automáticamente. Cada médico debe acceder con su cuenta individual.</p>
      </div>
      {addons.loading ? <Spinner /> : (
        <div className="divide-y divide-surface-100">
          {(addons.data || []).map((a) => (
            <div key={a.code} className="py-3 flex flex-wrap items-center gap-4">
              <Toggle checked={a.enabled} disabled={act.busy || !a.is_active} onChange={(v) => setAddon(a, v)} label={a.name} />
              <div className="flex-1 min-w-[200px]">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-medium text-surface-900">{a.name}</span>
                  {trialBadge(a.expires_at, a.enabled)}
                  {!a.is_active && <Badge>Retirado</Badge>}
                  {a.released === false && <Badge variant="warning">Próximamente</Badge>}
                </div>
                <div className="text-xs text-surface-500">{a.description}</div>
              </div>
              <div className="text-sm text-surface-600 w-40">
                Catálogo: {money(a.monthly_price)}{a.pricing_model === 'per_user' ? '/admin' : a.pricing_model === 'per_unit' ? '/unidad' : ''}{a.pricing_model === 'metered' ? ` + ${a.included_units} ${a.unit_label} incl.` : ''}
              </div>
              {a.pricing_model === 'per_unit' && (
                <div className="w-24"><input type="number" min={1} defaultValue={a.quantity} title="Unidades" className="w-full px-2 py-1.5 border border-surface-300 rounded-md text-sm"
                  onChange={(e) => setQty({ ...qty, [a.code]: e.target.value })} onBlur={() => a.enabled && setAddon(a, true)} /></div>
              )}
              <div className="w-40">
                <input type="number" step="0.01" placeholder="Precio pactado" defaultValue={a.custom_price ?? ''} className="w-full px-2 py-1.5 border border-surface-300 rounded-md text-sm"
                  onChange={(e) => setPrices({ ...prices, [a.code]: e.target.value })} onBlur={() => a.enabled && prices[a.code] !== undefined && setAddon(a, true)} />
              </div>
              <div className="flex items-center gap-2">
                {a.enabled && a.expires_at ? (
                  <Button size="sm" variant="secondary" onClick={() => revokeTrial(a)} disabled={act.busy} title="Revocar trial">
                    <IconClock className="w-3.5 h-3.5" />
                    Revocar
                  </Button>
                ) : (
                  <Button size="sm" variant="secondary" onClick={() => startTrial(a, 14)} disabled={act.busy || !a.is_active} title="Activar trial de 14 días">
                    <IconClock className="w-3.5 h-3.5" />
                    Trial 14d
                  </Button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
      <div className="mt-6 pt-4 border-t border-surface-200">
        <h3 className="text-sm font-semibold text-surface-900 mb-2">Historial de cambios</h3>
        <Table head={['Fecha', 'Cambio', 'Detalle', 'Por']} empty={<p className="text-sm text-surface-500">Sin cambios registrados.</p>}>
          {(hist.data || []).map((h) => <Tr key={h.id}><Td className="whitespace-nowrap">{fmtDateTime(h.at)}</Td><Td><Badge>{h.action}</Badge></Td><Td className="text-xs">{h.detail}</Td><Td className="text-xs">{h.by}</Td></Tr>)}
        </Table>
      </div>
      <Modal open={!!preview} onClose={() => setPreview(null)} title={`Factura prevista ${preview?.month || ''}`}>
        {preview && (
          <div className="text-sm space-y-3">
            <p className="text-surface-500">Cálculo en este momento; no se crea ningún documento. {preview.doctors} facultativos · {preview.admins} administrativos facturables.</p>
            <Table head={['Concepto', { label: 'Cant.', right: true }, { label: 'Importe', right: true }]}>
              {preview.lines.map((l: any, i: number) => <Tr key={i}><Td>{l.concept}</Td><Td right>{l.qty}</Td><Td right>{money(l.amount)}</Td></Tr>)}
            </Table>
            <div className="ml-auto w-56 space-y-1">
              <div className="flex justify-between"><span>Base</span><span>{money(preview.net)}</span></div>
              <div className="flex justify-between"><span>IVA {preview.vat_rate}%</span><span>{money(preview.vat)}</span></div>
              <div className="flex justify-between font-bold border-t pt-1"><span>Total</span><span>{money(preview.total)}</span></div>
            </div>
          </div>
        )}
      </Modal>
    </Card>
  )
}