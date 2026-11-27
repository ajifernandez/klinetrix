'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

const FIELDS: [string, string, string?][] = [
  ['name', 'Nombre comercial'], ['legal_name', 'Razón social'], ['tax_id', 'CIF / NIF'],
  ['address', 'Dirección fiscal'], ['phone', 'Teléfono'], ['email', 'Email de contacto'],
  ['invoice_prefix', 'Prefijo de factura (F → F-2026-0001)'], ['default_tax_pct', 'IVA por defecto %', 'number'],
  ['agenda_start_hour', 'Agenda: primera hora (0-23)', 'number'], ['agenda_end_hour', 'Agenda: última hora (1-24)', 'number'],
  ['slot_minutes', 'Agenda: minutos por hueco', 'number'],
]

function LabKey() {
  const [k, setK] = useState<any>(null)
  const act = useAction()
  return (
    <div className="mt-6 pt-6 border-t border-surface-200">
      <div className="text-sm font-medium text-surface-800">Integración con laboratorio</div>
      <p className="text-xs text-surface-500 mb-2">Tu laboratorio envía los resultados con <code>POST {'{dominio}'}/api/v1/labs/import</code> y la cabecera <code>X-Lab-Key</code>. Identifica al paciente por email o NIF.</p>
      {k ? <input readOnly value={k.api_key} onFocus={(e) => e.target.select()} className="w-full px-3 py-2 border border-surface-300 rounded-lg text-xs font-mono" /> : <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => act.run(async () => setK(await api<any>('/labs/api-key')))}>Mostrar clave de API</Button>}
    </div>
  )
}

function WorkstationAccess() {
  const { data, error, loading, reload } = useLoad<any>('/auth/workstations')
  const act = useAction()

  const revoke = async (session: any) => {
    if (!(await confirmDialog(`¿Cerrar el puesto de ${session.user_name || session.user_email}?`))) return
    act.run(async () => {
      await api(`/auth/workstations/${session.id}`, { method: 'DELETE' })
      await reload()
    })
  }

  return (
    <Card className="mt-6">
      <h2 className="text-base font-semibold text-surface-900 dark:text-surface-100">Puestos simultáneos</h2>
      <p className="text-xs text-surface-500 dark:text-surface-400 mt-1 mb-4">
        Un perfil de navegador ocupa un puesto; sus pestañas comparten la sesión. Se libera al cerrar sesión o tras 5 minutos sin actividad.
      </p>
      {error && <Alert variant="error" className="mb-3">{error}</Alert>}
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {loading ? <Spinner /> : (
        <>
          <div className="text-sm font-medium text-surface-800 dark:text-surface-200 mb-3">
            {data?.active_count || 0} / {data?.limit || 1} puestos en uso
          </div>
          {(data?.sessions || []).length === 0 ? (
            <p className="text-sm text-surface-500">No hay puestos activos.</p>
          ) : (
            <div className="divide-y divide-surface-200 dark:divide-surface-700">
              {data.sessions.map((session: any) => (
                <div key={session.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium text-surface-800 dark:text-surface-200">
                      {session.user_name || session.user_email} {session.is_current && <span className="text-xs text-brand-600">· Este navegador</span>}
                      {session.over_limit && <span className="text-xs text-danger-600"> · Acceso bloqueado por límite reducido</span>}
                    </div>
                    <div className="text-xs text-surface-500 dark:text-surface-400">
                      {session.user_email} · Última actividad: {fmtDateTime(session.last_seen_at)}
                    </div>
                  </div>
                  <Button size="sm" variant="secondary" disabled={act.busy} onClick={() => revoke(session)}>Cerrar sesión</Button>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </Card>
  )
}

export default function ClinicSettingsPage() {
  const { session } = useSession()
  const { data, loading, reload } = useLoad<any>('/clinic/settings')
  const [form, setForm] = useState<any>({})
  const [saved, setSaved] = useState(false)
  const act = useAction()
  useEffect(() => { if (data) setForm(data) }, [data])

  const uploadLogo = (file?: File) => file && act.run(async () => {
    const fd = new FormData()
    fd.append('file', file)
    await api('/clinic/logo', { method: 'POST', body: fd })
    sessionStorage.removeItem('session_cache')
    setSaved(true)
    reload()
  })
  const removeLogo = () => act.run(async () => { await api('/clinic/logo', { method: 'DELETE' }); sessionStorage.removeItem('session_cache'); reload() })

  const save = () => act.run(async () => {
    const body: any = {}
    FIELDS.forEach(([k, , t]) => { body[k] = t === 'number' ? Number(form[k] || 0) : form[k] ?? '' })
    body.email_invoices = !!form.email_invoices
    if (body.agenda_end_hour <= body.agenda_start_hour) throw new Error('La última hora debe ser posterior a la primera')
    await api('/clinic/settings', { method: 'PATCH', json: body })
    setSaved(true)
    sessionStorage.removeItem('session_cache')
    reload()
  })

  return (
    <SidebarLayout title="Datos de la clínica" subtitle="Aparecen en las facturas que emite tu clínica">
      {loading ? <Spinner /> : (
        <Card>
          {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
          {saved && <Alert variant="success" className="mb-4">Datos guardados.</Alert>}
          <div className="flex items-center gap-4 mb-6 pb-6 border-b border-surface-200">
            <div className="w-20 h-20 rounded-xl border border-surface-200 bg-surface-50 flex items-center justify-center overflow-hidden">
              {data?.logo_url ? <img src={data.logo_url} alt="Logo" className="max-w-full max-h-full object-contain" /> : <span className="text-xs text-surface-500 dark:text-surface-400">Sin logo</span>}
            </div>
            <div>
              <div className="text-sm font-medium text-surface-800">Logo de la clínica</div>
              <p className="text-xs text-surface-500 mb-2">Se usa en la aplicación, facturas y documentos. PNG, JPG o WebP, máx. 500 KB.</p>
              <div className="flex gap-2">
                <label className="inline-flex"><input type="file" accept="image/png,image/jpeg,image/webp" className="hidden" onChange={(e) => uploadLogo(e.target.files?.[0])} /><span className="px-3 py-1.5 text-xs font-medium rounded-lg bg-white border border-surface-300 hover:bg-surface-50 cursor-pointer">Subir logo</span></label>
                {data?.logo_url && <Button size="sm" variant="ghost" onClick={removeLogo}>Quitar</Button>}
              </div>
            </div>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {FIELDS.map(([k, label, t]) => (
              <Input key={k} label={label} type={t || 'text'} value={form[k] ?? ''} onChange={(e) => { setSaved(false); setForm({ ...form, [k]: e.target.value }) }} />
            ))}
          </div>
          {session?.addons.includes('lab_integration') && <LabKey />}
          <label className="flex items-center gap-2 text-sm text-surface-700 mt-5"><input type="checkbox" checked={!!form.email_invoices} onChange={(e) => { setSaved(false); setForm({ ...form, email_invoices: e.target.checked }) }} />Enviar automáticamente cada factura al email del paciente (con el PDF adjunto)</label>
          <p className="text-xs text-surface-500 mt-3">Página pública de la clínica: <code>/c/{data?.slug}</code> · Enlace público de reservas: <code>/booking?clinic={data?.slug}</code></p>
          <div className="mt-6"><Button onClick={save} disabled={act.busy}>Guardar cambios</Button></div>
        </Card>
      )}
      {session?.clinic && ['owner', 'medical_admin'].includes(session.role || '') && <WorkstationAccess />}
    </SidebarLayout>
  )
}
