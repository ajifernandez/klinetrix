'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, Input, Modal, Select, Spinner, Table, Td, Toggle, Tr } from '@/components/ui/components'
import { IconSettings, IconClock } from '@/components/ui/icons'
import { api, fmtDateTime, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import type { ClinicAddonDraft, ClinicConfigurationDraft } from './clinicConfigurationDraft'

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

/** Superadmin: draft plan, workstation and add-on terms for global clinic-detail save. */
export default function ClinicCommercial({ clinicId, draft, onChange }: { clinicId: number; draft: ClinicConfigurationDraft; onChange: (draft: ClinicConfigurationDraft) => void }) {
  const plans = useLoad<any[]>('/billing/plans')
  const [preview, setPreview] = useState<any>(null)
  const hist = useLoad<any[]>(`/platform/clinics/${clinicId}/history`)
  const act = useAction()
  const updateAddon = (code: string, patch: Partial<ClinicAddonDraft>) => {
    onChange({ ...draft, addons: draft.addons.map((addon) => addon.code === code ? { ...addon, ...patch } : addon) })
  }
  const startTrial = (a: ClinicAddonDraft, days: number) => {
    const expiresAt = new Date(Date.now() + days * 24 * 60 * 60 * 1000).toISOString()
    updateAddon(a.code, { enabled: true, expires_at: expiresAt, notes: `Trial ${days} días iniciado por superadmin` })
  }
  const revokeTrial = (a: ClinicAddonDraft) => updateAddon(a.code, { enabled: false, expires_at: null, notes: null })
  const setAddonEnabled = (a: ClinicAddonDraft, enabled: boolean) =>
    updateAddon(a.code, { enabled, expires_at: null, notes: null })

  return (
    <Card className="mb-6 w-full max-w-none">
      <div className="flex items-center gap-2 mb-4"><IconSettings className="w-5 h-5 text-surface-400" /><h2 className="text-base font-semibold text-surface-900">Plan, puestos contratados y add-ons</h2></div>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      <div className="grid gap-4 mb-6 lg:grid-cols-[minmax(18rem,1fr)_minmax(14rem,0.65fr)_auto] lg:items-end">
        <Select label="Plan" value={draft.planId} onChange={(e) => onChange({ ...draft, planId: e.target.value })} options={[{ value: '', label: 'Sin plan' }, ...(plans.data || []).map((p) => ({ value: String(p.id), label: `${p.name} — ${money(p.monthly_price)} (${p.included_workstations} puestos · ${p.doctors_limit} profesionales)` }))]} />
        <Input
          label="Puestos simultáneos contratados"
          aria-label="Puestos simultáneos contratados"
          type="number"
          min={1}
          max={500}
          value={draft.billableWorkstations}
          onChange={(e) => onChange({ ...draft, billableWorkstations: e.target.value })}
        />
        <Button variant="secondary" onClick={() => act.run(async () => setPreview(await api<any>(`/platform/clinics/${clinicId}/preview`)))} disabled={act.busy}>
          Previsualizar factura actual
        </Button>
      </div>
      <p className="mb-5 text-xs text-surface-500">Los puestos se usan para el cálculo contractual y de facturas; no identifican ni bloquean equipos automáticamente. Cada médico debe acceder con su cuenta individual.</p>
      <div className="divide-y divide-surface-100 dark:divide-surface-700">
          {draft.addons.map((a) => (
            <div key={a.code} data-testid={`clinic-addon-row-${a.code}`} className="grid items-center gap-3 py-4 md:grid-cols-[minmax(14rem,1.4fr)_minmax(10rem,1fr)_7rem_minmax(10rem,1fr)_auto]">
              <div className="flex min-w-0 items-center gap-3">
                <Toggle checked={a.enabled} disabled={!a.is_active || a.released === false} onChange={(v) => setAddonEnabled(a, v)} label={a.name} />
                <div className="min-w-0">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-sm font-medium text-surface-900">{a.name}</span>
                  {a.released === false ? null : trialBadge(a.expires_at, a.enabled)}
                  {!a.is_active && <Badge>Retirado</Badge>}
                  {a.released === false && <Badge variant="warning">No disponible</Badge>}
                </div>
                <div className="text-xs text-surface-500">{a.description}</div>
              </div>
              </div>
              <div className="text-sm text-surface-600">
                {a.is_active && a.released !== false
                  ? <>Catálogo: {money(a.monthly_price)}{a.pricing_model === 'per_user' ? '/usuario' : a.pricing_model === 'per_unit' ? '/unidad licenciada' : ''}{a.pricing_model === 'metered' ? ` + ${a.included_units} ${a.unit_label} incl.` : ''}</>
                  : a.is_active ? 'No disponible para contratación o trial' : 'Retirado del catálogo'}
              </div>
              <div>
                {a.pricing_model === 'per_unit' ? (
                  <Input type="number" min={1} aria-label={`Unidades de ${a.name}`} value={a.quantity} disabled={!a.is_active || a.released === false} onChange={(e) => updateAddon(a.code, { quantity: e.target.value })} />
                ) : <span className="text-sm text-surface-400">—</span>}
              </div>
              <div>
                <Input
                  type="number"
                  min={0}
                  step="0.01"
                  placeholder="Precio pactado"
                  aria-label={`Precio pactado de ${a.name}`}
                  value={a.custom_price}
                  disabled={!a.is_active || a.released === false}
                  onChange={(e) => updateAddon(a.code, { custom_price: e.target.value })}
                />
              </div>
              <div className="flex items-center justify-start md:justify-end">
                {a.enabled && a.expires_at ? (
                  <Button size="sm" variant="secondary" onClick={() => revokeTrial(a)} title="Revocar trial">
                    <IconClock className="w-3.5 h-3.5" />
                    Revocar
                  </Button>
                ) : (
                  <Button size="sm" variant="secondary" onClick={() => startTrial(a, 14)} disabled={!a.is_active || a.released === false} title="Activar trial de 14 días para add-on publicado">
                    <IconClock className="w-3.5 h-3.5" />
                    Trial 14d
                  </Button>
                )}
              </div>
            </div>
          ))}
      </div>
      <p className="mt-3 text-sm text-surface-500 dark:text-surface-400">El plan, los puestos y los add-ons se aplicarán juntos al confirmar el guardado global.</p>
      <div className="mt-6 pt-4 border-t border-surface-200">
        <h3 className="text-sm font-semibold text-surface-900 mb-2">Historial de cambios</h3>
        <Table head={['Fecha', 'Cambio', 'Detalle', 'Por']} empty={<p className="text-sm text-surface-500">Sin cambios registrados.</p>}>
          {(hist.data || []).map((h) => <Tr key={h.id}><Td className="whitespace-nowrap">{fmtDateTime(h.at)}</Td><Td><Badge>{h.action}</Badge></Td><Td className="text-xs">{h.detail}</Td><Td className="text-xs">{h.by}</Td></Tr>)}
        </Table>
      </div>
      <Modal open={!!preview} onClose={() => setPreview(null)} title={`Factura prevista actual ${preview?.month || ''}`}>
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