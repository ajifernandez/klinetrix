'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Input, ProgressBar, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconLock } from '@/components/ui/icons'
import { api, fmtDate, money, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'
import { APP_BRAND_NAME } from '@/lib/brand'

const FIELDS: [string, string, string?][] = [['company_name', 'Razón social'], ['vat_name', 'CIF / NIF'], ['address', 'Dirección'], ['city', 'Ciudad'], ['zip_code', 'Código postal'], ['email', 'Correo corporativo de facturación', 'email']]

export default function SubscriptionPage() {
  const { session } = useSession()
  const { data: s, loading, reload } = useLoad<any>('/clinic/subscription')
  const info = useLoad<any>('/clinic/billing/info')
  const invoices = useLoad<any[]>('/clinic/billing/invoices')
  const plans = useLoad<any[]>('/clinic/plans')
  const [form, setForm] = useState<any>({})
  const [msg, setMsg] = useState('')
  const [proratePreview, setProratePreview] = useState<any>(null)
  const [prorateLoading, setProrateLoading] = useState(false)
  const act = useAction()
  const owner = can(session, 'settings.manage')
  // Detect impersonation: superadmin emulating a clinic should not see clinic card alerts
  const isImpersonating = typeof window !== 'undefined' && !!localStorage.getItem('impersonation_token')
  useEffect(() => { if (info.data) setForm(info.data) }, [info.data])

  // back from Stripe's hosted page: confirm the saved card
  useEffect(() => {
    const p = new URLSearchParams(window.location.search)
    const sid = p.get('card_session')
    if (sid) {
      act.run(async () => { await api(`/clinic/billing/card/confirm?session_id=${encodeURIComponent(sid)}`, { method: 'POST' }); setMsg('Tarjeta guardada correctamente.'); info.reload(); sessionStorage.removeItem('session_cache'); setTimeout(() => window.location.reload(), 1200) })
      window.history.replaceState({}, '', '/admin/subscription')
    } else if (p.get('card') === 'cancelled') setMsg('Has cancelado el alta de la tarjeta.')
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  const saveInfo = () => act.run(async () => { await api('/clinic/billing/info', { method: 'PUT', json: Object.fromEntries(FIELDS.map(([k]) => [k, form[k] || null])) }); await info.reload(); setMsg('Datos de facturación guardados.') })
  const addCard = () => act.run(async () => { const r = await api<any>(`/clinic/billing/card/setup?return_url=${encodeURIComponent(window.location.origin + '/admin/subscription')}`, { method: 'POST' }); window.location.href = r.url })
  const demoAddCard = () => act.run(async () => { await api('/clinic/billing/card/demo-setup', { method: 'POST' }); setMsg('Tarjeta de prueba guardada (Visa 4242).'); info.reload(); sessionStorage.removeItem('session_cache') })
  const choosePlan = (p: any) => act.run(async () => {
    setProrateLoading(true)
    let preview: any
    try {
      preview = await api<any>(`/clinic/billing/prorate?plan_id=${p.id}`)
      setProratePreview(preview)
    } finally {
      setProrateLoading(false)
    }
    const prorate = preview.prorate ?? 0
    const prorateMsg = prorate > 0
      ? ` Se cobrará un prorrateo de ${money(prorate)} por los días restantes del mes.`
      : prorate < 0
        ? ` Se acreditarán ${money(-prorate)} por los días restantes del mes.`
        : ''
    if (!(await confirmDialog(`¿Cambiar al plan ${p.name}?${prorateMsg || ' Se cobrará con la tarjeta de la clínica.'}`))) return
    await api('/clinic/billing/plan', { method: 'POST', json: { plan_id: p.id } })
    sessionStorage.removeItem('session_cache')
    window.location.reload()
  })
  const pay = (id: number) => act.run(async () => { const r = await api<any>(`/clinic/billing/invoices/${id}/pay`, { method: 'POST' }); setMsg(r.success ? 'Pago realizado.' : 'El pago no se pudo completar: ' + (r.message || '')); invoices.reload(); reload() })

  const pending = (invoices.data || []).filter((i) => ['sent', 'overdue', 'lost'].includes(i.status) && i.kind !== 'credit_note')

  return (
    <SidebarLayout title="Facturación y tarjeta" subtitle={`Tarjeta de la clínica, datos fiscales, plan, add-ons y facturas de ${APP_BRAND_NAME}`}>
      {loading || !s ? <Spinner /> : (
        <div className="space-y-6">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          {msg && <Alert variant="info">{msg}</Alert>}
          {!isImpersonating && owner && info.data && !info.data.gateway_live && <Alert variant="warning">El cobro con tarjeta está en <strong>modo simulado</strong>: en esta beta la tarjeta no se valida ni se procesa ningún pago real.</Alert>}
          {s.clinic.status === 'trial' && <Alert variant="info">Tu prueba termina el <strong>{fmtDate(s.clinic.trial_ends_at)}</strong>. Los add-ons publicados están incluidos sin coste durante el trial; al terminar, solo continuarás usando los que se contraten. Para solicitar una prórroga o resolver dudas, <Link href="/admin/support" className="font-medium underline">abre un ticket de soporte</Link>.</Alert>}
          {!isImpersonating && owner && s.clinic.status !== 'trial' && !info.data?.card && <Alert variant="warning"><strong>Falta la tarjeta de la clínica.</strong> Es el único método de pago: la usamos para cobrar la suscripción cada mes. Añádela abajo (el formulario seguro lo gestiona Stripe; nosotros no vemos el número).</Alert>}
          {!isImpersonating && pending.length > 0 && <Alert variant="warning">Tienes {pending.length} factura(s) pendiente(s) de pago por {money(pending.reduce((t, i) => t + i.total_amount, 0))}.</Alert>}

          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <StatCard label="Plan contratado" value={s.plan?.name || 'Sin plan'} />
            <StatCard label={`Estimación ${s.estimate.month} (sin IVA)`} value={money(s.estimate.total_amount)} color="warning" />
            <StatCard label="Puestos simultáneos" value={s.plan?.custom_terms ? `${s.billable_workstations} · tarifa pactada` : `${s.billable_workstations} · ${s.plan?.included_workstations ?? 0} incluidos`} />
            <StatCard label="Profesionales nominativos" value={`${s.licenses.doctors} · ${s.plan?.doctors_limit ?? 0} incluidos`} />
            <StatCard label="Administrativos (+ owner gratis)" value={`${s.licenses.admins} · ${s.plan?.included_users ?? 2} incluidos`} />
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
            <Card>
              <h2 className="text-base font-semibold text-surface-900 mb-1">Método de pago</h2>
              <p className="text-sm text-surface-500 mb-4">Cobramos con tarjeta. Stripe confirma el pago y la factura se marca como cobrada automáticamente.</p>
              {info.data?.card ? (
                <div className="flex items-center justify-between border border-surface-200 rounded-lg px-4 py-3">
                  <div className="text-sm"><span className="font-medium capitalize">{info.data.card.brand}</span> •••• {info.data.card.last4}<div className="text-xs text-surface-500">Caduca {info.data.card.exp}</div></div>
                  {owner && <Button size="sm" variant="secondary" onClick={addCard} disabled={act.busy}>Cambiar tarjeta</Button>}
                </div>
              ) : (
                <div>
                  <div className="flex items-center justify-between mb-2"><span className="text-sm text-warning-700">Sin tarjeta guardada</span>{owner && <Button onClick={addCard} disabled={act.busy}>Añadir tarjeta</Button>}</div>
                  {owner && !info.data?.gateway_live && <div className="text-xs text-surface-500">O usa <button type="button" onClick={demoAddCard} disabled={act.busy} className="text-brand-600 underline hover:text-brand-700">tarjeta de prueba</button> para demos rápidas (Visa 4242 simulada).</div>}
                </div>
              )}
            </Card>

            <Card>
              <h2 className="text-base font-semibold text-surface-900 mb-3">Datos de facturación</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                {FIELDS.map(([k, label, type]) => <Input key={k} label={label} type={type || 'text'} disabled={!owner} value={form[k] ?? ''} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />)}
              </div>
              <p className="mt-3 text-xs text-surface-500">Las facturas y avisos de cobro de {APP_BRAND_NAME} se envían a este correo corporativo. Si lo dejas vacío, se usa el email del owner de la clínica.</p>
              {info.data?.email_source === 'owner' && <Alert variant="warning" className="mt-3">No hay un correo corporativo configurado. Las notificaciones de facturación se enviarán al owner: <strong>{info.data.effective_email}</strong>.</Alert>}
              {owner && <div className="mt-4"><Button onClick={saveInfo} disabled={act.busy}>Guardar</Button></div>}
            </Card>
          </div>

          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-1">Planes</h2>
            <p className="text-sm text-surface-500 mb-4">Cuota híbrida: puestos de acceso simultáneo + profesionales con cuenta propia. Cada puesto adicional y cada profesional nominativo adicional tiene un precio mensual transparente; no se comparten cuentas.</p>
            {s.plan?.custom_terms && <Alert variant="info" className="mb-4">Tu clínica conserva una tarifa anterior pactada. Para cambiar de plan o revisar puestos, contacta con soporte.</Alert>}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
              {(plans.data || []).map((p) => (
                <div key={p.id} className={`border rounded-lg p-4 flex flex-col ${p.current ? 'border-brand-500 bg-brand-50' : 'border-surface-200'}`}>
                  <div className="font-semibold text-surface-900">{p.name}</div>
                  <div className="text-2xl font-bold mt-1">{money(s.plan?.custom_terms && p.current ? s.plan.monthly_price : p.monthly_price)}<span className="text-xs font-normal text-surface-500"> /mes</span></div>
                  <ul className="text-xs text-surface-600 mt-2 space-y-1 flex-1">
                    {s.plan?.custom_terms && p.current ? (
                      <li>Condiciones anteriores conservadas; solicita el desglose acordado a soporte.</li>
                    ) : (
                      <>
                        <li>{p.included_workstations} puestos simultáneos incluidos</li>
                        <li>{p.doctors_limit} profesionales nominativos incluidos</li>
                        <li>{money(p.excess_workstation_price)} /mes por puesto extra</li>
                        <li>{money(p.excess_doctor_price)} /mes por profesional extra</li>
                        <li>{p.included_users} usuarios administrativos incluidos + propietario</li>
                      </>
                    )}
                  </ul>
                  {p.current ? (
                    <Badge variant="info">Tu plan</Badge>
                  ) : owner && !s.plan?.custom_terms ? (
                    <div>
                      <Button size="sm" className="mt-3 w-full" variant="primary" disabled={act.busy || prorateLoading} onClick={() => choosePlan(p)}>
                        Elegir
                      </Button>
                      {proratePreview?.plan_id === p.id && (
                        <p className={`text-xs mt-2 font-medium ${proratePreview.prorate > 0 ? 'text-warning-700' : proratePreview.prorate < 0 ? 'text-success-700' : 'text-surface-500'}`}>
                          {proratePreview.prorate > 0
                            ? `+${money(proratePreview.prorate)} prorrateo este mes`
                            : proratePreview.prorate < 0
                              ? `${money(proratePreview.prorate)} crédito este mes`
                              : 'Sin prorrateo'}
                        </p>
                      )}
                    </div>
                  ) : null}
                </div>
              ))}
            </div>
          </Card>

          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-4">Desglose del mes (sin IVA)</h2>
            <Table head={['Concepto', { label: 'Cant.', right: true }, { label: 'Precio', right: true }, { label: 'Importe', right: true }]}>
              {s.estimate.lines.map((l: any, i: number) => (
                <Tr key={i}><Td>{l.concept}</Td><Td right>{l.qty}</Td><Td right>{money(l.unit)}</Td><Td right className="font-medium">{money(l.amount)}</Td></Tr>
              ))}
              <Tr><Td className="font-bold">Total</Td><Td /><Td /><Td right className="font-bold">{money(s.estimate.total_amount)}</Td></Tr>
            </Table>
            <p className="text-xs text-surface-500 mt-4">Pacientes y consultas <strong>ilimitados</strong>. El puesto se factura según lo contratado con la clínica; cada profesional conserva su usuario individual. Puesto adicional: {money(s.plan?.excess_workstation_price)}/mes; profesional adicional: {money(s.plan?.excess_doctor_price)}/mes. El propietario y {s.plan?.included_users ?? 2} administrativos están incluidos.</p>
          </Card>

          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-1">Add-ons</h2>
            <p className="text-sm text-surface-500 mb-4">Los complementos publicados se activan desde nuestro equipo. Los elementos en desarrollo no se pueden contratar. {owner && <Link href="/admin/support" className="font-medium text-brand-600 hover:underline">Solicitar activación o prórroga →</Link>}</p>

            {/* Usage summary for active metered add-ons */}
            {(() => {
              const activeMetered = (s.addons || []).filter((a: any) => a.enabled && a.pricing_model === 'metered' && a.used_units != null)
              if (activeMetered.length === 0) return null
              const isTrial = s.clinic.status === 'trial'
              const totalOverage = isTrial ? 0 : activeMetered.reduce((t: number, a: any) => {
                const over = Math.max(0, (a.used_units || 0) - (a.included_units || 0))
                return t + over * (a.unit_price || 0)
              }, 0)
              return (
                <div className={`mb-4 rounded-lg p-3 ${totalOverage > 0 ? 'bg-warning-50 border border-warning-200' : 'bg-surface-50 border border-surface-200'}`}>
                  <div className="flex items-center justify-between">
                    <span className="text-sm font-medium text-surface-700">Resumen de consumo de add-ons este mes</span>
                    {totalOverage > 0 ? (
                      <span className="text-sm font-bold text-warning-700">+{money(totalOverage)} en exceso</span>
                    ) : (
                      <span className="text-sm text-success-700">{isTrial ? 'Sin cargos por add-ons durante el trial' : 'Sin consumo extra'}</span>
                    )}
                  </div>
                </div>
              )
            })()}

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {s.addons.map((a: any) => (
                <div key={a.code} className={`border rounded-lg p-4 ${a.enabled ? 'border-success-200 bg-success-50' : 'border-surface-200'}`}>
                  <div className="flex items-center justify-between gap-2">
                    <div className="font-medium text-surface-900">{a.name}</div>
                    {a.trial_included ? <Badge variant="info">Incluido en prueba</Badge> : a.enabled ? <Badge variant="success">Activo</Badge> : !a.released ? <Badge variant="warning">En desarrollo</Badge> : <Badge><IconLock className="w-3 h-3 mr-1" />No contratado</Badge>}
                  </div>
                  <p className="text-sm text-surface-600 mt-1">{a.description}</p>
                  {a.released && <p className="text-sm font-medium text-surface-800 mt-2">{money(a.price)} / mes{a.pricing_model === 'per_user' ? ' por usuario' : a.pricing_model === 'per_unit' ? ' por unidad' : ''}{a.trial_included ? ' · tarifa posterior a la prueba' : ''}</p>}

                  {/* Metered usage with progress bar */}
                  {a.pricing_model === 'metered' && a.enabled && a.used_units != null && (
                    <div className="mt-3">
                      <div className="flex items-center justify-between text-xs mb-1">
                        <span className="text-surface-600">
                          <strong>{a.used_units}</strong> de {a.included_units} {a.unit_label} usados
                        </span>
                        {(() => {
                          const over = Math.max(0, a.used_units - (a.included_units || 0))
                          return over > 0 ? <span className="text-warning-700 font-medium">+{over} extra</span> : null
                        })()}
                      </div>
                      <div className="w-full bg-surface-200 rounded-full h-2">
                        <div
                          className={`h-2 rounded-full ${(() => {
                            const pct = a.included_units > 0 ? (a.used_units / a.included_units) * 100 : 0
                            return pct > 100 ? 'bg-warning-500' : pct > 80 ? 'bg-warning-400' : 'bg-success-500'
                          })()}`}
                          style={{ width: `${Math.min((a.used_units / Math.max(a.included_units, 1)) * 100, 100)}%` }}
                        />
                      </div>
                      {(() => {
                        const over = Math.max(0, a.used_units - (a.included_units || 0))
                        if (over > 0) {
                          if (a.trial_included) return <p className="text-xs text-surface-500 mt-1">Sin cargo durante la prueba. Después solo se factura si contratas este add-on.</p>
                          return <p className="text-xs text-warning-700 mt-1">{money(over * (a.unit_price || 0))} en exceso ({money(a.unit_price)} por {a.unit_label?.replace(/s$/, '')})</p>
                        }
                        return null
                      })()}
                    </div>
                  )}

                  {/* Metered info for non-enabled add-ons */}
                  {a.pricing_model === 'metered' && !a.enabled && (
                    <p className="text-xs text-surface-500 mt-1">Incluye {a.included_units} {a.unit_label}; después {money(a.unit_price)} por {a.unit_label?.replace(/s$/, '')}.</p>
                  )}
                  {a.pricing_model === 'per_unit' && a.enabled && <p className="text-xs text-surface-500 mt-1">Unidades contratadas: {a.quantity}</p>}
                </div>
              ))}
            </div>
          </Card>

          <Card padding={false}>
            <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Facturas de {APP_BRAND_NAME}</h2></div>
            <Table head={['Factura', 'Periodo', 'Vencimiento', { label: 'Total (IVA incl.)', right: true }, { label: 'Estado', center: true }, '']}
              empty={<p className="text-sm text-surface-500 p-6">Aún no hay facturas emitidas.</p>}>
              {(invoices.data || []).map((i) => (
                <Tr key={i.id}>
                  <Td className="font-medium">{i.name}{i.kind === 'credit_note' && <Badge className="ml-2" variant="info">Abono</Badge>}</Td>
                  <Td>{i.month}</Td><Td>{fmtDate(i.due_date)}</Td>
                  <Td right>{money(i.total_amount)}</Td>
                  <Td center><StatusBadge status={i.status} /></Td>
                  <Td right><div className="flex gap-2 justify-end">
                    <Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/billing/invoices/${i.id}/pdf`)}>PDF</Button>
                    {owner && ['sent', 'overdue', 'lost'].includes(i.status) && i.kind !== 'credit_note' && <Button size="sm" onClick={() => pay(i.id)} disabled={act.busy || !info.data?.card}>Pagar ahora</Button>}
                  </div></Td>
                </Tr>
              ))}
            </Table>
          </Card>
        </div>
      )}
    </SidebarLayout>
  )
}
