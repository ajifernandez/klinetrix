'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Field, Input, Spinner, inputCls } from '@/components/ui/components'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

const FIELDS: [string, string, string?][] = [
  ['company_name', 'Razón social'], ['vat_name', 'CIF'], ['address', 'Dirección'], ['city', 'Ciudad'], ['zip_code', 'Código postal'],
  ['country', 'País (ISO)'], ['email', 'Email'], ['phone', 'Teléfono'], ['series_prefix', 'Prefijo de serie (TM → TM-2026-000001)'],
  ['vat_rate', 'IVA %', 'number'], ['grace_days', 'Días para pagar', 'number'],
]

export default function IssuerPage() {
  const { data, loading } = useLoad<any>('/platform/issuer')
  const [f, setF] = useState<any>({})
  const [ok, setOk] = useState(false)
  const act = useAction()
  useEffect(() => { if (data) setF(data) }, [data])
  const save = () => act.run(async () => {
    const body: any = {}
    FIELDS.forEach(([k, , t]) => { body[k] = t === 'number' ? Number(f[k]) : f[k] || null })
    body.bank_details = f.bank_details || null
    await api('/platform/issuer', { method: 'PUT', json: body })
    setOk(true)
  })
  return (
    <SidebarLayout title="Datos fiscales del emisor" subtitle="Aparecen como vendedor en todas las facturas a las clínicas">
      {loading ? <Spinner /> : (
        <Card className="max-w-3xl">
          {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
          {ok && <Alert variant="success" className="mb-4">Guardado. Las facturas ya emitidas conservan los datos con los que se emitieron.</Alert>}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            {FIELDS.map(([k, label, t]) => <Input key={k} label={label} type={t || 'text'} value={f[k] ?? ''} onChange={(e) => { setOk(false); setF({ ...f, [k]: e.target.value }) }} />)}
          </div>
          <div className="mt-4"><Field label="Datos bancarios (opcional, se muestran en la factura)"><textarea className={inputCls} rows={2} value={f.bank_details || ''} onChange={(e) => setF({ ...f, bank_details: e.target.value })} /></Field></div>
          <div className="mt-6"><Button onClick={save} disabled={act.busy}>Guardar</Button></div>
        </Card>
      )}
    </SidebarLayout>
  )
}
