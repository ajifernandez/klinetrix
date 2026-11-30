'use client'

import { Alert, Badge, Button, Card, Input, Select, Table, Td, Tr } from '@/components/ui/components'
import { fmtDate, money } from '@/lib/api'
import type { ClinicConfigurationDraft, PendingDiscountDraft } from './clinicConfigurationDraft'

const FIELDS: [string, string][] = [['monthly_price', 'Precio mensual (€)'], ['included_workstations', 'Puestos simultáneos'], ['doctors_limit', 'Profesionales nominativos'], ['included_users', 'Administrativos incluidos'], ['excess_workstation_price', 'Puesto extra/mes (€)'], ['excess_doctor_price', 'Profesional extra/mes (€)'], ['excess_user_price', 'Admin extra/mes (€)']]

/** Superadmin: a special deal for ONE clinic — custom plan terms, discounts and goodwill credits. */
export default function ClinicDeal({ draft, onChange }: { draft: ClinicConfigurationDraft; onChange: (draft: ClinicConfigurationDraft) => void }) {
  const updateOverride = (key: string, value: string) => onChange({
    ...draft,
    override: { ...draft.override, [key]: value },
  })
  const updateDiscountForm = (patch: Partial<PendingDiscountDraft>) => onChange({
    ...draft,
    discountForm: { ...draft.discountForm, ...patch },
  })
  const addDiscountToDraft = () => {
    const form = draft.discountForm
    if (!form.value || !form.reason.trim() || Number(form.value) <= 0) return
    if (form.kind === 'percent' && Number(form.value) > 100) return
    onChange({
      ...draft,
      discountsToAdd: [...draft.discountsToAdd, { ...form, kind: form.line_type === 'charge' ? 'fixed' : form.kind }],
      discountForm: { line_type: 'discount', kind: 'percent', value: '', applies_to: 'all', reason: '', invoices: '1', unlimited: false },
    })
  }
  const removeDiscount = (id: number) => onChange({
    ...draft,
    removeDiscountIds: [...new Set([...draft.removeDiscountIds, id])],
  })
  const undoRemoveDiscount = (id: number) => onChange({
    ...draft,
    removeDiscountIds: draft.removeDiscountIds.filter((value) => value !== id),
  })

  return (
    <Card className="mb-6 w-full max-w-none">
      <h2 className="text-base font-semibold text-surface-900 mb-1">Ofertas y condiciones especiales</h2>
      <p className="text-sm text-surface-500 mb-4">Solo afectan a esta clínica y quedan registradas en el historial. Los descuentos se aplican solos al generar la factura.</p>
      <Alert variant="info" className="mb-4">Las modificaciones de esta sección se aplican con el guardado global de la ficha.</Alert>

      <h3 className="text-sm font-semibold text-surface-800 mb-2">Plan a medida {FIELDS.some(([key]) => draft.override[key as keyof typeof draft.override]) && <Badge variant="info">Activo</Badge>}</h3>
      <p className="text-xs text-surface-500 mb-2">Deja en blanco lo que quieras que siga el plan estándar. Ej.: ajustar puestos simultáneos, profesionales nominativos y sus tarifas adicionales.</p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {FIELDS.map(([key, label]) => <Input key={key} label={label} type="number" min={0} step={['included_workstations', 'doctors_limit', 'included_users'].includes(key) ? '1' : '0.01'} value={draft.override[key as keyof typeof draft.override] as string} onChange={(e) => updateOverride(key, e.target.value)} />)}
      </div>
      <div className="mt-3"><Input label="Nota interna" value={draft.override.notes} onChange={(e) => updateOverride('notes', e.target.value)} /></div>

      <h3 className="text-sm font-semibold text-surface-800 mt-6 mb-2">Líneas de factura: descuentos y cargos extra</h3>
      <p className="text-xs text-surface-500 mb-2">Como el «Invoice set up» de Plytix: cada línea se añade sola a las próximas facturas. <strong>Puntual</strong> = 1 factura; <strong>recurrente</strong> = N facturas o sin límite.</p>
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-6 gap-3 items-end">
        <Select label="Línea" value={draft.discountForm.line_type} onChange={(e) => updateDiscountForm({ line_type: e.target.value as 'discount' | 'charge', kind: e.target.value === 'charge' ? 'fixed' : draft.discountForm.kind })} options={[{ value: 'discount', label: 'Descuento' }, { value: 'charge', label: 'Cargo extra' }]} />
        <Select label="Importe" value={draft.discountForm.kind} disabled={draft.discountForm.line_type === 'charge'} onChange={(e) => updateDiscountForm({ kind: e.target.value as 'percent' | 'fixed' })} options={[{ value: 'percent', label: '%' }, { value: 'fixed', label: '€ fijos' }]} />
        <Input label="Valor" type="number" min={0.01} max={draft.discountForm.kind === 'percent' ? 100 : undefined} value={draft.discountForm.value} onChange={(e) => updateDiscountForm({ value: e.target.value })} />
        <div className="xl:col-span-2"><Input label="Concepto (sale en la factura)" placeholder="Incidente 12/11, alta y formación…" value={draft.discountForm.reason} onChange={(e) => updateDiscountForm({ reason: e.target.value })} /></div>
        <Input label="Expira tras (facturas)" type="number" min={1} disabled={draft.discountForm.unlimited} value={draft.discountForm.invoices} onChange={(e) => updateDiscountForm({ invoices: e.target.value })} />
        <Button onClick={addDiscountToDraft} disabled={!draft.discountForm.value || draft.discountForm.reason.trim().length < 3}>Añadir al borrador</Button>
      </div>
      <label className="flex items-center gap-2 text-xs text-surface-500 mt-2"><input type="checkbox" checked={draft.discountForm.unlimited} onChange={(e) => updateDiscountForm({ unlimited: e.target.checked })} />Sin límite de facturas (hasta que lo quites)</label>
      <p className="text-xs text-surface-500 mt-1">Un mes gratis = 100 % en 1 factura. Para una factura ya emitida y sin pagar, usa «Abonar» en Facturación.</p>

      {draft.discountsToAdd.length > 0 && (
        <div className="mt-4 rounded-lg border border-brand-200 bg-brand-50 p-3 dark:border-brand-800 dark:bg-brand-900/20" data-testid="pending-invoice-lines">
          <h4 className="mb-2 text-sm font-semibold">Líneas nuevas pendientes de guardar</h4>
          {draft.discountsToAdd.map((line, index) => (
            <div key={`${line.reason}-${index}`} className="flex items-center justify-between gap-3 border-t border-brand-100 py-2 text-sm dark:border-brand-800">
              <span>{line.line_type === 'charge' ? 'Cargo' : 'Descuento'} · {line.reason}</span>
              <span>{line.kind === 'percent' ? `${line.value}%` : money(Number(line.value))}</span>
              <Button size="sm" variant="ghost" onClick={() => onChange({ ...draft, discountsToAdd: draft.discountsToAdd.filter((_, itemIndex) => itemIndex !== index) })}>Quitar</Button>
            </div>
          ))}
        </div>
      )}

      <div className="mt-3">
        <Table head={['Línea', 'Concepto', 'Quedan', 'Alta', '']} empty={<p className="text-sm text-surface-500">Sin descuentos.</p>}>
          {draft.discounts.map((x) => {
            const pendingRemoval = draft.removeDiscountIds.includes(x.id)
            return (
            <Tr key={x.id}>
              <Td className="font-medium">{x.line_type === 'charge' ? <Badge variant="warning">Cargo {money(x.value)}</Badge> : <Badge variant="success">{x.kind === 'percent' ? `-${x.value}%` : `-${money(x.value)}`}</Badge>}</Td>
              <Td className={`text-xs ${pendingRemoval ? 'line-through opacity-60' : ''}`}>{x.reason}{pendingRemoval && <Badge variant="warning">Se quitará al guardar</Badge>}</Td>
              <Td>{x.is_active ? (x.remaining_uses == null ? 'Sin límite' : `${x.remaining_uses} factura(s)`) : <Badge>Agotado/retirado</Badge>}</Td>
              <Td className="text-xs">{fmtDate(x.created_at)} · {x.by}</Td>
              <Td right>{x.is_active && (pendingRemoval
                ? <Button size="sm" variant="ghost" onClick={() => undoRemoveDiscount(x.id)}>Deshacer</Button>
                : <Button size="sm" variant="ghost" onClick={() => removeDiscount(x.id)}>Quitar</Button>)}</Td>
            </Tr>
          )})}
        </Table>
      </div>
    </Card>
  )
}
