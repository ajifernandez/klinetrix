'use client'

import { useEffect, useState } from 'react'
import { Alert, Badge, Button, Card, Input, Select, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

const FIELDS: [string, string][] = [['monthly_price', 'Precio mensual (€)'], ['included_workstations', 'Puestos simultáneos'], ['doctors_limit', 'Profesionales nominativos'], ['included_users', 'Administrativos incluidos'], ['excess_workstation_price', 'Puesto extra/mes (€)'], ['excess_doctor_price', 'Profesional extra/mes (€)'], ['excess_user_price', 'Admin extra/mes (€)']]

/** Superadmin: a special deal for ONE clinic — custom plan terms, discounts and goodwill credits. */
export default function ClinicDeal({ clinicId, onChange }: { clinicId: number; onChange: () => void }) {
  const deal = useLoad<any>(`/platform/clinics/${clinicId}/deal`)
  const [ov, setOv] = useState<any>({})
  const [notes, setNotes] = useState('')
  const [d, setD] = useState({ line_type: 'discount', kind: 'percent', value: '', reason: '', invoices: '1', unlimited: false })
  const [msg, setMsg] = useState('')
  const act = useAction()
  useEffect(() => {
    if (deal.data) { setOv(Object.fromEntries(FIELDS.map(([k]) => [k, deal.data.override?.[k] ?? '']))); setNotes(deal.data.override?.notes || '') }
  }, [deal.data])

  const saveOverride = () => act.run(async () => {
    const body: any = { notes: notes || null }
    FIELDS.forEach(([k]) => { body[k] = ov[k] === '' || ov[k] == null ? null : Number(ov[k]) })
    await api(`/platform/clinics/${clinicId}/override`, { method: 'PUT', json: body })
    setMsg('Condiciones guardadas'); deal.reload(); onChange()
  })
  const addDiscount = () => act.run(async () => {
    await api(`/platform/clinics/${clinicId}/discounts`, { method: 'POST', json: { line_type: d.line_type, kind: d.line_type === 'charge' ? 'fixed' : d.kind, value: Number(d.value), reason: d.reason, invoices: d.unlimited ? null : Number(d.invoices) } })
    setD({ line_type: 'discount', kind: 'percent', value: '', reason: '', invoices: '1', unlimited: false })
    setMsg('Línea añadida: se aplicará automáticamente en las próximas facturas'); deal.reload(); onChange()
  })
  const remove = (id: number) => act.run(async () => { await api(`/platform/clinics/${clinicId}/discounts/${id}`, { method: 'DELETE' }); deal.reload(); onChange() })

  return (
    <Card className="mb-6">
      <h2 className="text-base font-semibold text-surface-900 mb-1">Ofertas y condiciones especiales</h2>
      <p className="text-sm text-surface-500 mb-4">Solo afectan a esta clínica y quedan registradas en el historial. Los descuentos se aplican solos al generar la factura.</p>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-3">{msg}</Alert>}

      <h3 className="text-sm font-semibold text-surface-800 mb-2">Plan a medida {deal.data?.override && <Badge variant="info">Activo</Badge>}</h3>
      <p className="text-xs text-surface-500 mb-2">Deja en blanco lo que quieras que siga el plan estándar. Ej.: ajustar puestos simultáneos, profesionales nominativos y sus tarifas adicionales.</p>
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {FIELDS.map(([k, label]) => <Input key={k} label={label} type="number" step={['included_workstations', 'doctors_limit', 'included_users'].includes(k) ? '1' : '0.01'} value={ov[k] ?? ''} onChange={(e) => setOv({ ...ov, [k]: e.target.value })} />)}
      </div>
      <div className="mt-3 flex gap-3 items-end"><div className="flex-1"><Input label="Nota interna" value={notes} onChange={(e) => setNotes(e.target.value)} /></div><Button onClick={saveOverride} disabled={act.busy}>Guardar condiciones</Button></div>

      <h3 className="text-sm font-semibold text-surface-800 mt-6 mb-2">Líneas de factura: descuentos y cargos extra</h3>
      <p className="text-xs text-surface-500 mb-2">Como el «Invoice set up» de Plytix: cada línea se añade sola a las próximas facturas. <strong>Puntual</strong> = 1 factura; <strong>recurrente</strong> = N facturas o sin límite.</p>
      <div className="grid grid-cols-2 md:grid-cols-6 gap-3 items-end">
        <Select label="Línea" value={d.line_type} onChange={(e) => setD({ ...d, line_type: e.target.value, kind: e.target.value === 'charge' ? 'fixed' : d.kind })} options={[{ value: 'discount', label: 'Descuento' }, { value: 'charge', label: 'Cargo extra' }]} />
        <Select label="Importe" value={d.kind} disabled={d.line_type === 'charge'} onChange={(e) => setD({ ...d, kind: e.target.value })} options={[{ value: 'percent', label: '%' }, { value: 'fixed', label: '€ fijos' }]} />
        <Input label="Valor" type="number" value={d.value} onChange={(e) => setD({ ...d, value: e.target.value })} />
        <div className="md:col-span-2"><Input label="Concepto (sale en la factura)" placeholder="Incidente 12/11, alta y formación…" value={d.reason} onChange={(e) => setD({ ...d, reason: e.target.value })} /></div>
        <Input label="Expira tras (facturas)" type="number" min={1} disabled={d.unlimited} value={d.invoices} onChange={(e) => setD({ ...d, invoices: e.target.value })} />
        <Button onClick={addDiscount} disabled={act.busy || !d.value || d.reason.length < 3}>Añadir</Button>
      </div>
      <label className="flex items-center gap-2 text-xs text-surface-500 mt-2"><input type="checkbox" checked={d.unlimited} onChange={(e) => setD({ ...d, unlimited: e.target.checked })} />Sin límite de facturas (hasta que lo quites)</label>
      <p className="text-xs text-surface-500 mt-1">Un mes gratis = 100 % en 1 factura. Para una factura ya emitida y sin pagar, usa «Abonar» en Facturación.</p>

      <div className="mt-3">
        <Table head={['Línea', 'Concepto', 'Quedan', 'Alta', '']} empty={<p className="text-sm text-surface-500">Sin descuentos.</p>}>
          {(deal.data?.discounts || []).map((x: any) => (
            <Tr key={x.id}>
              <Td className="font-medium">{x.line_type === 'charge' ? <Badge variant="warning">Cargo {money(x.value)}</Badge> : <Badge variant="success">{x.kind === 'percent' ? `-${x.value}%` : `-${money(x.value)}`}</Badge>}</Td>
              <Td className="text-xs">{x.reason}</Td>
              <Td>{x.is_active ? (x.remaining_uses == null ? 'Sin límite' : `${x.remaining_uses} factura(s)`) : <Badge>Agotado/retirado</Badge>}</Td>
              <Td className="text-xs">{fmtDate(x.created_at)} · {x.by}</Td>
              <Td right>{x.is_active && <Button size="sm" variant="ghost" onClick={() => remove(x.id)}>Quitar</Button>}</Td>
            </Tr>
          ))}
        </Table>
      </div>
    </Card>
  )
}
