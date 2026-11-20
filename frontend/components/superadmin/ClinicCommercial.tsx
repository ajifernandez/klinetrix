'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, Select, Spinner, Toggle } from '@/components/ui/components'
import { IconSettings } from '@/components/ui/icons'
import { api, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

/** Superadmin: plan assignment + which add-ons this clinic has (and at what negotiated price). */
export default function ClinicCommercial({ clinicId, planId, onChange }: { clinicId: number; planId: number | null; onChange: () => void }) {
  const addons = useLoad<any[]>(`/platform/clinics/${clinicId}/addons`)
  const plans = useLoad<any[]>('/billing/plans')
  const [plan, setPlan] = useState(planId ? String(planId) : '')
  const [prices, setPrices] = useState<Record<string, string>>({})
  const [qty, setQty] = useState<Record<string, string>>({})
  const [msg, setMsg] = useState('')
  const act = useAction()

  const setAddon = (a: any, enabled: boolean) => act.run(async () => {
    const custom = prices[a.code] ?? (a.custom_price ?? '')
    await api(`/platform/clinics/${clinicId}/addons/${a.code}`, { method: 'PUT', json: { enabled, custom_price: custom === '' ? null : Number(custom), quantity: Number(qty[a.code] ?? a.quantity ?? 1) } })
    setMsg(`${a.name}: ${enabled ? 'activado' : 'desactivado'}`)
    addons.reload()
    onChange()
  })
  const assign = () => act.run(async () => { await api(`/billing/clinics/${clinicId}/assign-plan?plan_id=${plan}`, { method: 'POST' }); setMsg('Plan actualizado'); onChange() })

  return (
    <Card className="mb-6">
      <div className="flex items-center gap-2 mb-4"><IconSettings className="w-5 h-5 text-surface-400" /><h2 className="text-base font-semibold text-surface-900">Plan y add-ons</h2></div>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-3">{msg}</Alert>}
      <div className="flex items-end gap-3 mb-6 max-w-lg">
        <div className="flex-1"><Select label="Plan" value={plan} onChange={(e) => setPlan(e.target.value)} options={[{ value: '', label: 'Selecciona…' }, ...(plans.data || []).map((p) => ({ value: String(p.id), label: `${p.name} — ${money(p.monthly_price)} (${p.included_users} usuarios incl.)` }))]} /></div>
        <Button onClick={assign} disabled={!plan || act.busy || Number(plan) === planId}>Asignar plan</Button>
      </div>
      {addons.loading ? <Spinner /> : (
        <div className="divide-y divide-surface-100">
          {(addons.data || []).map((a) => (
            <div key={a.code} className="py-3 flex flex-wrap items-center gap-4">
              <Toggle checked={a.enabled} disabled={act.busy || !a.is_active} onChange={(v) => setAddon(a, v)} label={a.name} />
              <div className="flex-1 min-w-[200px]">
                <div className="text-sm font-medium text-surface-900">{a.name} {!a.is_active && <Badge>Retirado</Badge>} {a.released === false && <Badge variant="warning">Próximamente</Badge>}</div>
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
            </div>
          ))}
        </div>
      )}
    </Card>
  )
}
