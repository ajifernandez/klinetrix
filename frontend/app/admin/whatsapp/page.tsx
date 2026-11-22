'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Field, Input, Spinner, inputCls } from '@/components/ui/components'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import BulkReminders from '@/components/whatsapp/BulkReminders'
import { can, useSession } from '@/lib/session'

export default function WhatsappAddonPage() {
  const { data, loading, error } = useLoad<any>('/addons/whatsapp')
  const [url, setUrl] = useState('')
  const [template, setTemplate] = useState('')
  const [phone, setPhone] = useState('')
  const [msg, setMsg] = useState('')
  const act = useAction()
  const { session } = useSession()
  const owner = can(session, 'settings.manage')   // reception sends reminders; only the owner edits the connection/template
  useEffect(() => { if (data) { setUrl(data.url || ''); setTemplate(data.template || '') } }, [data])

  const save = () => act.run(async () => { await api('/addons/whatsapp', { method: 'PUT', json: { url, template } }); setMsg('Configuración guardada.') })
  const test = () => act.run(async () => { await api('/addons/whatsapp/test', { method: 'POST', json: { phone } }); setMsg('Mensaje de prueba enviado.') })

  return (
    <SidebarLayout title="Recordatorios por WhatsApp" subtitle="Add-on activo en tu clínica">
      {loading ? <Spinner /> : error ? <Alert variant="warning">{error}</Alert> : (
        <div className="max-w-5xl space-y-6">
          <BulkReminders />
          {msg && <Alert variant="success">{msg}</Alert>}
          {act.error && <Alert variant="error">{act.error}</Alert>}
          {owner && <Card>
            <p className="text-sm text-surface-600 mb-4">Los pacientes reciben un WhatsApp 24 h y 1 h antes de su cita. Se envía a través de la app <strong>whatsapp-reminder</strong> de tu recepción (debe estar abierta y con WhatsApp conectado).</p>
            <div className="space-y-4">
              <Input label="URL de whatsapp-reminder" placeholder="http://192.168.1.50:3000" value={url} onChange={(e) => setUrl(e.target.value)} />
              <Field label="Plantilla del mensaje" hint={`Variables: ${data?.placeholders?.join(' ')}`}>
                <textarea className={inputCls} rows={4} value={template} onChange={(e) => setTemplate(e.target.value)} />
              </Field>
              <Button onClick={save} disabled={act.busy}>Guardar</Button>
            </div>
          </Card>}
          {owner && <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-3">Enviar mensaje de prueba</h2>
            <div className="flex gap-3 items-end">
              <div className="flex-1"><Input label="Teléfono" placeholder="612345678" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
              <Button variant="secondary" onClick={test} disabled={act.busy || !phone || !url}>Probar</Button>
            </div>
            <p className="text-xs text-surface-500 mt-3">Mensajes este mes: <strong>{data?.messages_this_month ?? 0}</strong> de {data?.included_messages ?? 0} incluidos en el bono; cada mensaje extra se factura a {data?.extra_message_price ?? 0} €.</p>
          </Card>}
        </div>
      )}
    </SidebarLayout>
  )
}
