'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Select, Spinner } from '@/components/ui/components'
import { api, fmtDateTime, getIntlLocale } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'
import { clinicTypeForSelection, toggleClinicProfile, type ClinicType } from '@/lib/clinic-config'

const FIELDS: [string, string, string?][] = [
  ['name', 'Nombre comercial'], ['legal_name', 'Razón social'], ['tax_id', 'CIF / NIF'],
  ['address', 'Dirección fiscal'], ['phone', 'Teléfono'], ['email', 'Email de contacto'],
  ['invoice_prefix', 'Prefijo de factura (F → F-2026-0001)'], ['default_tax_pct', 'IVA por defecto %', 'number'],
  ['agenda_start_hour', 'Agenda: primera hora (0-23)', 'number'], ['agenda_end_hour', 'Agenda: última hora (1-24)', 'number'],
  ['slot_minutes', 'Agenda: minutos por hueco', 'number'],
]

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

function ClinicModules() {
  const { data, error, loading, reload } = useLoad<any>('/clinic/config')
  const [clinicType, setClinicType] = useState<ClinicType>('general_medicine')
  const [specialties, setSpecialties] = useState<ClinicType[]>([])
  const [modules, setModules] = useState<string[]>([])
  const [saved, setSaved] = useState(false)
  const act = useAction()

  useEffect(() => {
    if (!data) return
    setClinicType(data.clinic_type)
    setSpecialties(data.clinic_specialties || [])
    setModules(data.enabled_modules || [])
  }, [data])

  const resolveConfiguredModules = (selected: ClinicType[]) => {
    const defaults = selected.flatMap((code) => data?.default_modules?.[code] || [])
    const unique = [...new Set(defaults)]
    const enabled = data?.module_overrides?.enabled || []
    const disabled = new Set(data?.module_overrides?.disabled || [])
    return [...unique.filter((module) => !disabled.has(module)), ...enabled.filter((module: string) => !unique.includes(module))]
  }

  const selectSpecialty = (profile: ClinicType, checked: boolean) => {
    const next = toggleClinicProfile(specialties, profile, checked)
    setSpecialties(next)
    setClinicType(next.length ? clinicTypeForSelection(next) : 'general_medicine')
    setModules(resolveConfiguredModules(next))
    setSaved(false)
  }

  const save = () => act.run(async () => {
    await api('/clinic/config', { method: 'PATCH', json: { clinic_type: clinicType, clinic_specialties: specialties, enabled_modules: modules } })
    sessionStorage.removeItem('session_cache')
    setSaved(true)
    await reload()
    window.location.reload()
  })

  return (
    <Card className="mt-6">
      <h2 className="text-base font-semibold text-surface-900 dark:text-surface-100">Tipo de clínica y módulos</h2>
      <p className="text-xs text-surface-500 dark:text-surface-400 mt-1 mb-4">Combina las disciplinas disponibles de tu clínica. Los perfiles piloto o planificados se muestran como referencia y todavía no habilitan módulos.</p>
      {error && <Alert variant="error" className="mb-3">{error}</Alert>}
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {saved && <Alert variant="success" className="mb-3">Configuración guardada.</Alert>}
      {loading ? <Spinner /> : (
        <>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {(data?.clinic_profiles || []).map((profile: any) => (
              <label key={profile.code} className={`rounded-lg border p-3 text-sm ${profile.availability !== 'available' ? 'cursor-not-allowed opacity-60' : 'cursor-pointer'} ${specialties.includes(profile.code) ? 'border-brand-500 bg-brand-50' : 'border-surface-200'}`}>
                <span className="flex items-start gap-2">
                  <input type="checkbox" name="clinic-specialties" value={profile.code} disabled={profile.availability !== 'available'} checked={specialties.includes(profile.code)} onChange={(event) => selectSpecialty(profile.code, event.target.checked)} />
                  <span><strong className="block text-surface-900">{profile.short_label}</strong><span className="text-xs text-surface-500">{profile.label}</span><span className="mt-1 block text-[10px]">{profile.availability === 'planned' ? 'Planificado' : profile.availability === 'pilot' ? 'En piloto' : 'Disponible'}</span></span>
                </span>
              </label>
            ))}
          </div>
          <h3 className="mt-6 mb-2 text-sm font-semibold text-surface-800">Módulos disponibles</h3>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {(data?.available_modules || []).map((module: string) => (
              <label key={module} className="flex items-center gap-2 rounded border border-surface-200 p-2 text-sm text-surface-700">
                <input type="checkbox" checked={modules.includes(module)} onChange={(event) => {
                  setSaved(false)
                  setModules((current) => event.target.checked ? [...current, module] : current.filter((value) => value !== module))
                }} />
                {data?.module_catalog?.[module]?.label || module}
              </label>
            ))}
          </div>
          <Button className="mt-5" onClick={save} disabled={act.busy}>Guardar módulos</Button>
          {(modules.includes('agenda_by_chair') || modules.includes('multi_site')) && (
            <ChairResources showChairs={modules.includes('agenda_by_chair')} showCatalog={modules.includes('dental_treatment_plans')} />
          )}
        </>
      )}
    </Card>
  )
}

function ChairResources({ showChairs, showCatalog }: { showChairs: boolean; showCatalog: boolean }) {
  const resources = useLoad<any>('/dental/resources')
  const catalog = useLoad<any[]>(showCatalog ? '/dental/catalog' : null)
  const [locationName, setLocationName] = useState('')
  const [locationAddress, setLocationAddress] = useState('')
  const [chairName, setChairName] = useState('')
  const [locationId, setLocationId] = useState('')
  const [catalogCode, setCatalogCode] = useState('')
  const [catalogName, setCatalogName] = useState('')
  const [catalogPrice, setCatalogPrice] = useState('')
  const act = useAction()

  useEffect(() => {
    if (!locationId && resources.data?.locations?.length) setLocationId(String(resources.data.locations[0].id))
  }, [locationId, resources.data?.locations])

  const createLocation = () => act.run(async () => {
    await api('/dental/locations', { method: 'POST', json: { name: locationName, address: locationAddress || null } })
    setLocationName('')
    setLocationAddress('')
    await resources.reload()
  })
  const createChair = () => act.run(async () => {
    await api('/dental/chairs', { method: 'POST', json: { location_id: Number(locationId), name: chairName } })
    setChairName('')
    await resources.reload()
  })
  const createCatalogItem = () => act.run(async () => {
    await api('/dental/catalog', { method: 'POST', json: { code: catalogCode, name: catalogName, price: Number(catalogPrice), tax_pct: 0 } })
    setCatalogCode('')
    setCatalogName('')
    setCatalogPrice('')
    await catalog.reload()
  })

  return (
    <div className="mt-6 border-t border-surface-200 pt-5">
      <h3 className="font-semibold text-surface-900">Sedes y recursos</h3>
      {resources.error && <Alert variant="error" className="mt-2">{resources.error}</Alert>}
      {act.error && <Alert variant="error" className="mt-2">{act.error}</Alert>}
      {resources.loading ? <Spinner /> : <>
        <div className={`mt-3 grid gap-3 ${showChairs ? 'lg:grid-cols-2' : ''}`}>
          <div className="rounded-lg border border-surface-200 p-3">
            <h4 className="mb-2 text-sm font-medium">Añadir sede</h4>
            <div className="space-y-2"><Input label="Nombre de la sede" value={locationName} onChange={(event) => setLocationName(event.target.value)} /><Input label="Dirección (opcional)" value={locationAddress} onChange={(event) => setLocationAddress(event.target.value)} /><Button size="sm" disabled={act.busy || locationName.trim().length < 2} onClick={createLocation}>Crear sede</Button></div>
          </div>
          {showChairs && <div className="rounded-lg border border-surface-200 p-3">
            <h4 className="mb-2 text-sm font-medium">Añadir gabinete o sillón</h4>
            <div className="space-y-2"><Select label="Sede" value={locationId} onChange={(event) => setLocationId(event.target.value)} options={(resources.data?.locations || []).map((row: any) => ({ value: String(row.id), label: row.name }))} /><Input label="Nombre del gabinete" value={chairName} onChange={(event) => setChairName(event.target.value)} /><Button size="sm" disabled={act.busy || !locationId || !chairName.trim()} onClick={createChair}>Crear gabinete</Button></div>
          </div>}
        </div>
        {showChairs && <div className="mt-3 flex flex-wrap gap-2">{(resources.data?.chairs || []).map((chair: any) => <span key={chair.id} className="rounded-full bg-surface-100 px-3 py-1 text-xs text-surface-700">{chair.location_name} · {chair.name}</span>)}</div>}
      </>}
      {showCatalog && <div className="mt-5 border-t border-surface-200 pt-4">
        <h3 className="font-semibold text-surface-900">Catálogo de prestaciones dentales</h3>
        {catalog.error && <Alert variant="error" className="mt-2">{catalog.error}</Alert>}
        <div className="mt-3 grid gap-2 sm:grid-cols-4">
          <Input label="Código" value={catalogCode} onChange={(event) => setCatalogCode(event.target.value)} />
          <Input label="Prestación" value={catalogName} onChange={(event) => setCatalogName(event.target.value)} />
          <Input label="Precio (€)" type="number" min="0" step="0.01" value={catalogPrice} onChange={(event) => setCatalogPrice(event.target.value)} />
          <Button className="self-end" size="sm" disabled={act.busy || !catalogCode || !catalogName || !catalogPrice} onClick={createCatalogItem}>Añadir tarifa</Button>
        </div>
        <div className="mt-3 divide-y divide-surface-100">{(catalog.data || []).map((item: any) => <div key={item.id} className="flex justify-between py-2 text-sm"><span>{item.code} · {item.name}</span><span>{Number(item.price).toLocaleString(getIntlLocale(), { style: 'currency', currency: 'EUR' })}</span></div>)}</div>
      </div>}
    </div>
  )
}

export default function ClinicSettingsPage() {
  const { session } = useSession()
  const { data, loading, reload } = useLoad<any>('/clinic/settings')
  const [form, setForm] = useState<any>({})
  const [postmarkToken, setPostmarkToken] = useState('')
  const [clearPostmarkToken, setClearPostmarkToken] = useState(false)
  const [saved, setSaved] = useState(false)
  const act = useAction()
  useEffect(() => {
    if (data) {
      setForm(data)
      setPostmarkToken('')
      setClearPostmarkToken(false)
    }
  }, [data])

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
    body.from_email = form.from_email || ''
    body.from_name = form.from_name || ''
    body.reply_to_email = form.reply_to_email || ''
    if (clearPostmarkToken) body.postmark_server_token = ''
    else if (postmarkToken.trim()) body.postmark_server_token = postmarkToken.trim()
    if (body.agenda_end_hour <= body.agenda_start_hour) throw new Error('La última hora debe ser posterior a la primera')
    await api('/clinic/settings', { method: 'PATCH', json: body })
    setPostmarkToken('')
    setClearPostmarkToken(false)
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
          <label className="flex items-center gap-2 text-sm text-surface-700 mt-5"><input type="checkbox" checked={!!form.email_invoices} onChange={(e) => { setSaved(false); setForm({ ...form, email_invoices: e.target.checked }) }} />Enviar automáticamente cada factura al email del paciente (con el PDF adjunto)</label>
          <section className="mt-6 border-t border-surface-200 pt-5" aria-labelledby="clinic-email-heading">
            <h2 id="clinic-email-heading" className="text-base font-semibold text-surface-900 dark:text-surface-100">Remitente de correo de la clínica</h2>
            <p className="mt-1 text-xs text-surface-500 dark:text-surface-400">
              Para usar un dominio propio, crea y confirma primero la firma o el dominio en la cuenta Postmark asociada, y configura los registros DNS (DKIM y Return-Path) que Postmark indique. Klinetrix no verifica estos DNS automáticamente; si no defines un token local, se usa el remitente global.
            </p>
            <div className="mt-4 grid grid-cols-1 gap-4 sm:grid-cols-2">
              <Input label="Remitente (email verificado en Postmark)" type="email" value={form.from_email || ''} onChange={(e) => { setSaved(false); setForm({ ...form, from_email: e.target.value }) }} />
              <Input label="Nombre del remitente" value={form.from_name || ''} onChange={(e) => { setSaved(false); setForm({ ...form, from_name: e.target.value }) }} />
              <Input label="Reply-to" type="email" value={form.reply_to_email || ''} onChange={(e) => { setSaved(false); setForm({ ...form, reply_to_email: e.target.value }) }} />
              <div>
                <Input
                  label="Postmark Server API Token · solo escritura"
                  type="password"
                  autoComplete="new-password"
                  value={postmarkToken}
                  placeholder={data?.postmark_server_token_configured ? 'Token guardado; vacío conserva el actual' : 'Pega el token para guardarlo cifrado'}
                  onChange={(e) => { setSaved(false); setClearPostmarkToken(false); setPostmarkToken(e.target.value) }}
                />
                <p className="mt-1 text-xs text-surface-500">
                  Estado de credencial: {data?.postmark_server_token_configured ? 'Token configurado' : 'Usa configuración global'} · Nunca se vuelve a mostrar.
                </p>
                {data?.postmark_server_token_configured && (
                  <label className="mt-2 flex items-center gap-2 text-xs text-surface-600">
                    <input type="checkbox" checked={clearPostmarkToken} onChange={(e) => { setSaved(false); setClearPostmarkToken(e.target.checked); setPostmarkToken('') }} />
                    Retirar token de la clínica
                  </label>
                )}
              </div>
            </div>
          </section>
          <p className="text-xs text-surface-500 mt-3">Página pública de la clínica: <code>/c/{data?.slug}</code> · Enlace público de reservas: <code>/booking?clinic={data?.slug}</code></p>
          <div className="mt-6"><Button onClick={save} disabled={act.busy}>Guardar cambios</Button></div>
        </Card>
      )}
      {session?.clinic && <ClinicModules />}
      {session?.clinic && ['owner', 'medical_admin'].includes(session.role || '') && <WorkstationAccess />}
    </SidebarLayout>
  )
}
