'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Input, Spinner } from '@/components/ui/components'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

const FIELDS: [string, string, string?][] = [
  ['name', 'Nombre comercial'], ['legal_name', 'Razón social'], ['tax_id', 'CIF / NIF'],
  ['address', 'Dirección fiscal'], ['phone', 'Teléfono'], ['email', 'Email de contacto'],
  ['logo_url', 'URL del logo'], ['primary_color', 'Color corporativo (#2563eb)'],
  ['invoice_prefix', 'Prefijo de factura (F → F-2026-0001)'], ['default_tax_pct', 'IVA por defecto %', 'number'],
]

export default function ClinicSettingsPage() {
  const { data, loading, reload } = useLoad<any>('/clinic/settings')
  const [form, setForm] = useState<any>({})
  const [saved, setSaved] = useState(false)
  const act = useAction()
  useEffect(() => { if (data) setForm(data) }, [data])

  const save = () => act.run(async () => {
    const body: any = {}
    FIELDS.forEach(([k, , t]) => { body[k] = t === 'number' ? Number(form[k] || 0) : form[k] ?? '' })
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
