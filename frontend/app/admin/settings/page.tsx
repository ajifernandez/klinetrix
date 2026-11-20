'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

const FIELDS: [string, string, string?][] = [
  ['name', 'Nombre comercial'], ['legal_name', 'Razón social'], ['tax_id', 'CIF / NIF'],
  ['address', 'Dirección fiscal'], ['phone', 'Teléfono'], ['email', 'Email de contacto'],
  ['invoice_prefix', 'Prefijo de factura (F → F-2026-0001)'], ['default_tax_pct', 'IVA por defecto %', 'number'],
  ['agenda_start_hour', 'Agenda: primera hora (0-23)', 'number'], ['agenda_end_hour', 'Agenda: última hora (1-24)', 'number'],
  ['slot_minutes', 'Agenda: minutos por hueco', 'number'],
]

export default function ClinicSettingsPage() {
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
    if (body.agenda_end_hour <= body.agenda_start_hour) throw new Error('La última hora debe ser posterior a la primera')
    await api('/clinic/settings', { method: 'PATCH', json: body })
    setSaved(true)
    sessionStorage.removeItem('session_cache')
    reload()
  })

  return (
    <SidebarLayout title="Datos de la clínica" subtitle="Aparecen en las facturas que emite tu clínica">
      {loading ? <Spinner /> : (
        <Card className="max-w-3xl">
          {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
          {saved && <Alert variant="success" className="mb-4">Datos guardados.</Alert>}
          <div className="flex items-center gap-4 mb-6 pb-6 border-b border-surface-200">
            <div className="w-20 h-20 rounded-xl border border-surface-200 bg-surface-50 flex items-center justify-center overflow-hidden">
              {data?.logo_url ? <img src={data.logo_url} alt="Logo" className="max-w-full max-h-full object-contain" /> : <span className="text-xs text-surface-400">Sin logo</span>}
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
          <p className="text-xs text-surface-500 mt-3">Enlace público de reservas: <code>/booking?clinic={data?.slug}</code></p>
          <div className="mt-6"><Button onClick={save} disabled={act.busy}>Guardar cambios</Button></div>
        </Card>
      )}
    </SidebarLayout>
  )
}
