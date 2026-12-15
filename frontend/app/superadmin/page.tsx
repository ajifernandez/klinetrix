'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, EmptyState, Input, Modal, Select, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconAlertTriangle, IconBuilding, IconDollarSign, IconPlus, IconSettings, IconUsers } from '@/components/ui/icons'
import { api, getIntlLocale, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { clinicTypeForSelection, toggleClinicProfile, type ClinicType } from '@/lib/clinic-config'
import { useClinicProfiles } from '@/lib/useClinicProfiles'

export default function SuperadminPage() {
  const ov = useLoad<any>('/platform/overview')
  const plans = useLoad<any[]>('/billing/plans')
  const [creating, setCreating] = useState(false)
  const [created, setCreated] = useState<any>(null)
  const [f, setF] = useState({ name: '', owner_name: '', owner_email: '', plan_id: '', trial_days: 14, clinic_specialties: ['general_medicine'] as ClinicType[] })
  const act = useAction()
  const { profiles, loading: profilesLoading, error: profilesError } = useClinicProfiles()
  const devReset = useLoad<{ enabled: boolean; phrase: string }>('/platform/dev-reset')
  const [resetOpen, setResetOpen] = useState(false)
  const [resetText, setResetText] = useState('')
  const resetAct = useAction()
  const leads = useLoad<any[]>('/platform/demo-requests')

  const create = () => act.run(async () => {
    const r = await api<any>('/platform/clinics', { method: 'POST', json: { ...f, clinic_type: clinicTypeForSelection(f.clinic_specialties), plan_id: f.plan_id ? Number(f.plan_id) : null } })
    setCreated({ ...r, name: f.name })
    setCreating(false)
    setF({ name: '', owner_name: '', owner_email: '', plan_id: '', trial_days: 14, clinic_specialties: ['general_medicine'] })
    ov.reload()
  })
  const d = ov.data

  return (
    <SidebarLayout title="Resumen de la plataforma" subtitle="Ingresos recurrentes y clientes"
      rightActions={<Button size="sm" onClick={() => setCreating(true)}><IconPlus className="w-4 h-4" />Nueva clínica</Button>}>
      {ov.error && <Alert variant="error" className="mb-4">{ov.error}</Alert>}
      {ov.loading && !d ? <Spinner /> : d && (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-5 gap-4 mb-6">
            <StatCard label={`MRR ${d.month}`} value={money(d.mrr)} color="success" icon={<IconDollarSign className="w-5 h-5" />} />
            <StatCard label="Clínicas activas" value={`${d.active_clinics} / ${d.clinics}`} icon={<IconBuilding className="w-5 h-5" />} />
            <StatCard label="Usuarios facturables" value={d.seats} icon={<IconUsers className="w-5 h-5" />} />
            <StatCard label="MRR de add-ons" value={money(d.addons_mrr)} color="brand" icon={<IconSettings className="w-5 h-5" />} />
            <StatCard label="Pendiente de cobro" value={money(d.unpaid)} color={d.unpaid ? 'warning' : 'success'} />
          </div>

          <Card padding={false} className="mb-6">
            <div className="px-6 py-4 border-b border-surface-200">
              <h2 className="text-base font-semibold text-surface-900">Previsión de factura por clínica · {d.month}</h2>
              <p className="text-xs text-surface-500 mt-1">Desglose neto calculado: concepto, cantidad × precio unitario e importe. El IVA se añade al emitir la factura.</p>
            </div>
            <Table head={['Clínica', 'Plan', { label: 'Médicos / Admin', right: true }, { label: 'Puestos contratados', right: true }, 'Líneas de factura', { label: 'Total mes', right: true }, { label: 'Estado', center: true }]}
              empty={<EmptyState title="Sin clínicas" description="Crea la primera clínica cliente." />}>
              {d.rows.map((r: any) => (
                <Tr key={r.clinic_id}>
                  <Td><Link href={`/superadmin/clinics/${r.clinic_id}`} className="font-medium text-brand-600 hover:underline">{r.name}</Link>
                    {r.addon_list.length > 0 && <div className="flex gap-1 mt-1 flex-wrap">{r.addon_list.map((a: string) => <Badge key={a} variant="info">{a}</Badge>)}</div>}</Td>
                  <Td>{r.plan || <span className="text-warning-700">Sin plan</span>}</Td>
                  <Td right>{r.doctors} / {r.admins}</Td>
                  <Td right>{r.workstations}{r.excess_workstations > 0 ? <span className="text-xs text-warning-700"> (+{r.excess_workstations})</span> : null}</Td>
                  <Td>
                    <div className="min-w-[280px] space-y-1" data-testid={`invoice-lines-${r.clinic_id}`}>
                      {!r.billable ? <span className="text-xs text-surface-500">{!r.is_active ? 'Clínica dada de baja: no se factura.' : r.status === 'suspended' ? 'Clínica bloqueada: no se factura.' : 'Sin plan asignado: no se genera factura.'}</span> :
                        r.invoice_lines?.length ? r.invoice_lines.map((line: any, index: number) => (
                          <div key={`${line.concept}-${index}`} className="flex items-start justify-between gap-4 text-xs">
                            <div className="min-w-0">
                              <div className="text-surface-700 dark:text-surface-300">{line.concept}</div>
                              <div className="text-[11px] text-surface-500">{line.qty} × {money(line.unit)}</div>
                            </div>
                            <strong className="whitespace-nowrap text-surface-900 dark:text-surface-100">{money(line.amount)}</strong>
                          </div>
                        )) : <span className="text-xs text-surface-500">Sin líneas calculadas.</span>}
                    </div>
                  </Td>
                  <Td right className="font-semibold text-surface-900">{money(r.total)}</Td>
                  <Td center>{!r.is_active ? <Badge variant="neutral">De baja</Badge> : r.access_mode === 'read_only' ? <Badge variant="warning">Solo lectura</Badge> : <StatusBadge status={r.access_mode || r.status} />}</Td>
                </Tr>
              ))}
            </Table>
          </Card>

          {d.addon_revenue.length > 0 && (
            <Card className="mb-6">
              <h2 className="text-base font-semibold text-surface-900 mb-3">Ingresos por add-on</h2>
              <div className="flex flex-wrap gap-6">{d.addon_revenue.map((a: any) => <div key={a.addon}><div className="text-xs text-surface-500">{a.addon}</div><div className="text-lg font-semibold">{money(a.amount)}</div></div>)}</div>
            </Card>
          )}
        </>
      )}

      <Modal open={creating} onClose={() => setCreating(false)} title="Nueva clínica">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Nombre de la clínica" value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} />
          <div className="grid grid-cols-2 gap-3">
            <Input label="Propietario/a" value={f.owner_name} onChange={(e) => setF({ ...f, owner_name: e.target.value })} />
            <Input label="Email del propietario" type="email" value={f.owner_email} onChange={(e) => setF({ ...f, owner_email: e.target.value })} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <Select label="Plan" value={f.plan_id} onChange={(e) => setF({ ...f, plan_id: e.target.value })} options={[{ value: '', label: 'Sin plan' }, ...(plans.data || []).map((p) => ({ value: String(p.id), label: `${p.name} — ${money(p.monthly_price)}` }))]} />
            <Input label="Días de prueba" type="number" value={f.trial_days} onChange={(e) => setF({ ...f, trial_days: Number(e.target.value) })} />
          </div>
          <fieldset>
            <legend className="mb-2 text-sm font-medium text-surface-700">Disciplinas de la clínica</legend>
            {profilesError && <Alert variant="error" className="mb-2">{profilesError}</Alert>}
            {profilesLoading ? <Spinner /> : <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
              {profiles.map((profile) => (
                <label key={profile.code} className={`rounded-lg border p-2 text-sm ${profile.availability !== 'available' ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'} ${f.clinic_specialties.includes(profile.code) ? 'border-brand-500 bg-brand-50' : 'border-surface-200'}`}>
                  <span className="flex items-start gap-2">
                    <input type="checkbox" disabled={profile.availability !== 'available'} checked={f.clinic_specialties.includes(profile.code)} onChange={(event) => setF((current) => ({ ...current, clinic_specialties: toggleClinicProfile(current.clinic_specialties, profile.code, event.target.checked) }))} />
                    <span><strong>{profile.short_label}</strong><span className="mt-1 block text-[10px]">{profile.availability === 'planned' ? 'Planificado' : profile.availability === 'pilot' ? 'En piloto' : 'Disponible'}</span></span>
                  </span>
                </label>
              ))}
            </div>}
          </fieldset>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setCreating(false)}>Cancelar</Button><Button onClick={create} disabled={act.busy || !f.name || !f.owner_email || !f.owner_name || !f.clinic_specialties.length || profilesLoading || !!profilesError}>Crear clínica</Button></div>
        </div>
      </Modal>

      <Modal open={!!created} onClose={() => setCreated(null)} title="Clínica creada">
        {created && (
          <div className="space-y-3 text-sm">
            <p>Entrega al propietario sus credenciales de acceso a <strong>{created.name}</strong>. Deberá cambiar la contraseña al entrar.</p>
            <div className="p-3 bg-surface-100 rounded-lg space-y-1 select-all"><div>Email: <strong>{created.owner_email}</strong></div><div>Contraseña temporal: <strong className="font-mono">{created.temporary_password}</strong></div><div>Reservas: <code>/booking?clinic={created.slug}</code></div></div>
            <div className="flex justify-end gap-2"><Link href={`/superadmin/clinics/${created.clinic_id}`}><Button variant="secondary">Configurar add-ons</Button></Link><Button onClick={() => setCreated(null)}>Cerrar</Button></div>
          </div>
        )}
      </Modal>
      <Card padding={false} className="mt-6">
        <div className="px-6 py-4 border-b border-surface-200"><h2 className="text-base font-semibold text-surface-900">Solicitudes de demo</h2></div>
        <Table head={['Fecha', 'Nombre', 'Clínica', 'Disciplinas', 'Contacto', 'Mensaje', 'Estado']}
          empty={<EmptyState title="Sin solicitudes" description="Aparecerán aquí cuando alguien pida una demo desde la web." />}>
          {(leads.data || []).map((l) => (
            <Tr key={l.id}>
              <Td>{new Date(l.created_at).toLocaleDateString(getIntlLocale())}</Td>
              <Td className="font-medium text-surface-900">{l.name}</Td>
              <Td>{l.clinic_name || '—'}</Td>
              <Td>{(l.clinic_specialties?.length ? l.clinic_specialties : [l.clinic_type]).map((code: string) => profiles.find((profile) => profile.code === code)?.short_label || code).join(' · ') || '—'}</Td>
              <Td><a className="text-brand-600 hover:underline" href={`mailto:${l.email}`}>{l.email}</a>{l.phone ? <div className="text-xs text-surface-500">{l.phone}</div> : null}</Td>
              <Td className="max-w-xs truncate">{l.message || '—'}</Td>
              <Td>
                <select aria-label={`Estado de ${l.name}`} className="text-sm border border-surface-300 rounded px-2 py-1 bg-white" value={l.status}
                  onChange={async (e) => { await api(`/platform/demo-requests/${l.id}`, { method: 'PATCH', json: { status: e.target.value } }); leads.reload() }}>
                  <option value="new">Nueva</option><option value="contacted">Contactada</option><option value="closed">Cerrada</option>
                </select>
              </Td>
            </Tr>
          ))}
        </Table>
      </Card>

      {/* Dev-only reset: backend refuses unless ENV=development */}
      {devReset.data?.enabled && (
        <Card className="mt-6 border-danger-200 dark:border-danger-800">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="font-semibold text-danger-700 dark:text-danger-400">Zona de peligro (solo desarrollo)</h3>
              <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">Eliminar todos los datos de prueba y empezar de cero.</p>
            </div>
            <Button variant="secondary" size="sm" onClick={() => { setResetText(''); setResetOpen(true) }}>
              <IconAlertTriangle className="w-4 h-4" />
              Resetear base de datos
            </Button>
          </div>
        </Card>
      )}

      <Modal open={resetOpen} onClose={() => setResetOpen(false)} title="Resetear base de datos">
        <div className="space-y-4">
          <div className="flex items-start gap-3 p-4 bg-danger-50 dark:bg-danger-900/20 rounded-lg">
            <IconAlertTriangle className="w-5 h-5 text-danger-600 flex-shrink-0 mt-0.5" />
            <div className="text-sm text-danger-800 dark:text-danger-200">
              <p className="font-semibold mb-1">Esta acción es irreversible</p>
              <p>Se eliminarán clínicas, usuarios, pacientes, consultas, datos clínicos históricos, facturas y el resto de datos. Se conservan los planes, el catálogo de add-ons y tu usuario superadmin.</p>
            </div>
          </div>
          <Input label={`Escribe ${devReset.data?.phrase ?? 'BORRAR TODO'} para confirmar`} value={resetText} onChange={(e) => setResetText(e.target.value)} autoComplete="off" />
          {resetAct.error && <Alert variant="error">{resetAct.error}</Alert>}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setResetOpen(false)}>Cancelar</Button>
            <Button
              variant="danger"
              disabled={resetAct.busy || resetText.trim() !== (devReset.data?.phrase ?? 'BORRAR TODO')}
              onClick={() => resetAct.run(async () => {
                await api('/platform/dev-reset', { method: 'POST', json: { confirm: resetText } })
                setResetOpen(false)
                ov.reload()
              })}
            >
              {resetAct.busy ? 'Eliminando...' : 'Borrar todo'}
            </Button>
          </div>
        </div>
      </Modal>
    </SidebarLayout>
  )
}
