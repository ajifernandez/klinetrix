'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, Field, Input, Spinner, inputCls } from '@/components/ui/components'
import { api, getIntlLocale } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import BulkReminders from '@/components/whatsapp/BulkReminders'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

type WhatsappConnection = {
  state: 'not_linked' | 'connecting' | 'authenticating' | 'connected' | 'sleeping' | 'disconnected' | 'error'
  qr: string | null
  qrExpiresAt: string | null
  qrExpired: boolean
  error?: string | null
  connectedAt?: string | null
  sender_name?: string | null
  sender_phone_masked?: string | null
}

const CONNECTION_LABELS: Record<WhatsappConnection['state'], string> = {
  not_linked: 'Sin vincular',
  connecting: 'Vinculando',
  authenticating: 'Confirmando vínculo',
  connected: 'Conectado',
  sleeping: 'Vinculado (en pausa)',
  disconnected: 'Desconectado',
  error: 'Error de conexión',
}

const CONNECTION_STYLES: Record<WhatsappConnection['state'], string> = {
  not_linked: 'bg-surface-100 text-surface-700',
  connecting: 'bg-warning-100 text-warning-800',
  authenticating: 'bg-brand-100 text-brand-800',
  connected: 'bg-success-100 text-success-800',
  sleeping: 'bg-brand-100 text-brand-800',
  disconnected: 'bg-surface-100 text-surface-700',
  error: 'bg-danger-100 text-danger-800',
}

export default function WhatsappAddonPage() {
  const { data, loading, error } = useLoad<any>('/addons/whatsapp')
  const [template, setTemplate] = useState('')
  const [phone, setPhone] = useState('')
  const [msg, setMsg] = useState('')
  const [connection, setConnection] = useState<WhatsappConnection | null>(null)
  const [connectionError, setConnectionError] = useState('')
  const statusRequest = useRef(false)
  const act = useAction()
  const { session } = useSession()
  const owner = can(session, 'settings.manage')
  useEffect(() => { if (data) setTemplate(data.template || '') }, [data])

  const refreshConnection = useCallback(async () => {
    if (!owner || statusRequest.current) return
    statusRequest.current = true
    try {
      const current = await api<WhatsappConnection>('/addons/whatsapp/status')
      setConnection(current)
      setConnectionError('')
    } catch (e: any) {
      setConnection(null)
      setConnectionError(e?.message || 'Servicio de WhatsApp no disponible')
    } finally {
      statusRequest.current = false
    }
  }, [owner])

  useEffect(() => {
    if (!owner) return
    void refreshConnection()
    const timer = setInterval(() => { void refreshConnection() }, 4000)
    return () => clearInterval(timer)
  }, [owner, refreshConnection])

  const save = () => act.run(async () => {
    await api('/addons/whatsapp', { method: 'PUT', json: { template } })
    setMsg('Plantilla guardada.')
  })
  const test = () => act.run(async () => {
    const result = await api<{ queued?: boolean }>('/addons/whatsapp/test', { method: 'POST', json: { phone } })
    setMsg(result.queued ? 'Mensaje de prueba en cola.' : 'Mensaje de prueba enviado.')
  })
  const connect = () => act.run(async () => {
    const resuming = connection?.state === 'sleeping'
    const current = await api<WhatsappConnection>('/addons/whatsapp/connect', { method: 'POST' })
    setConnection(current)
    setConnectionError('')
    setMsg(resuming ? 'Reanudando la sesión guardada en el servidor…' : 'Solicitud de conexión enviada. Escanea el código QR con WhatsApp.')
    await refreshConnection()
  })
  const disconnect = async () => {
    if (!(await confirmDialog('¿Desconectar el WhatsApp de esta clínica? Tendrás que vincularlo de nuevo para enviar mensajes.'))) return
    return act.run(async () => {
      const current = await api<WhatsappConnection>('/addons/whatsapp/disconnect', { method: 'DELETE' })
      setConnection(current)
      setConnectionError('')
      setMsg('WhatsApp desconectado.')
    })
  }

  const connectionLabel = connectionError
    ? 'Servicio no disponible'
    : connection ? CONNECTION_LABELS[connection.state] : 'Comprobando estado'
  const connectionStyle = connectionError
    ? CONNECTION_STYLES.error
    : connection ? CONNECTION_STYLES[connection.state] : CONNECTION_STYLES.connecting
  const canConnect = !connection || ['not_linked', 'sleeping', 'disconnected', 'error'].includes(connection.state) || connection.qrExpired

  return (
    <SidebarLayout title="Recordatorios por WhatsApp" subtitle="Add-on activo en tu clínica">
      {loading ? <Spinner /> : error ? <Alert variant="warning">{error}</Alert> : (
        <div className="space-y-6">
          <BulkReminders />
          {msg && <Alert variant="success">{msg}</Alert>}
          {act.error && <Alert variant="error">{act.error}</Alert>}
          {owner && <Card>
            <div className="flex flex-wrap items-start justify-between gap-4 mb-5">
              <div>
                <h2 className="text-base font-semibold text-surface-900">WhatsApp de la clínica</h2>
                <p className="text-sm text-surface-600 mt-1">Vincula el número que usará la clínica como remitente. El QR se puede escanear desde cualquier dispositivo; el envío y la sesión se gestionan en el servidor, sin depender del PC de recepción.</p>
              </div>
              <span className={`inline-flex items-center rounded-full px-3 py-1 text-sm font-medium ${connectionStyle}`}>
                {connectionLabel}
              </span>
            </div>
            {connectionError && <Alert variant="warning">{connectionError}. Comprueba que el servicio interno esté disponible e inténtalo de nuevo.</Alert>}
            {connection?.state === 'error' && connection.error && <Alert variant="error">{connection.error}</Alert>}
            {connection?.state === 'disconnected' && connection.error && <Alert variant="warning">{connection.error}</Alert>}

            <div className="flex flex-wrap gap-3 mb-5">
              <Button onClick={connect} disabled={act.busy || !canConnect}>
                {connection?.qrExpired ? 'Generar nuevo QR' : connection?.state === 'sleeping' ? 'Reanudar WhatsApp' : connection?.state === 'disconnected' ? 'Reconectar WhatsApp' : 'Vincular WhatsApp'}
              </Button>
              {connection && connection.state !== 'not_linked' && (
                <Button variant="secondary" onClick={disconnect} disabled={act.busy}>Desconectar</Button>
              )}
              <Button variant="ghost" onClick={() => void refreshConnection()} disabled={act.busy}>Actualizar estado</Button>
            </div>

            {connection?.state === 'connecting' && connection.qr && !connection.qrExpired && (
              <div className="flex flex-col sm:flex-row items-center gap-5 rounded-lg border border-surface-200 bg-surface-50 p-4 mb-5">
                <img src={connection.qr} alt="Código QR temporal para vincular WhatsApp" className="h-64 w-64 rounded bg-white p-2" />
                <div className="text-sm text-surface-700 space-y-2">
                  <p className="font-semibold text-surface-900">Escanea este código desde WhatsApp</p>
                  <p>En el móvil: <strong>Ajustes → Dispositivos vinculados → Vincular un dispositivo</strong>.</p>
                  {connection.qrExpiresAt && <p>El código caduca a las {new Date(connection.qrExpiresAt).toLocaleTimeString(getIntlLocale(), { hour: '2-digit', minute: '2-digit' })}.</p>}
                  <p>El QR es temporal y solo se muestra dentro de la sesión autenticada de esta clínica.</p>
                </div>
              </div>
            )}
            {connection?.state === 'connecting' && !connection.qr && !connection.qrExpired && (
              <div className="flex items-center gap-3 text-sm text-surface-600 mb-5"><Spinner /> Preparando el código QR…</div>
            )}
            {connection?.state === 'authenticating' && (
              <Alert variant="info">
                WhatsApp ha aceptado el vínculo. Estamos terminando de iniciar la sesión en el servidor; el código QR ya no es necesario.
              </Alert>
            )}
            {connection?.qrExpired && <Alert variant="warning">El QR ha caducado. Solicita uno nuevo para continuar la vinculación.</Alert>}
            {connection?.state === 'connected' && (
              <Alert variant="success">
                WhatsApp está conectado. Los mensajes de esta clínica se enviarán desde su número vinculado.
                {(connection.sender_name || connection.sender_phone_masked) && <span className="block mt-1">Remitente: {[connection.sender_name, connection.sender_phone_masked].filter(Boolean).join(' · ')}</span>}
                {connection.connectedAt && <span className="block text-xs mt-1">Conectado desde {new Date(connection.connectedAt).toLocaleString(getIntlLocale())}.</span>}
              </Alert>
            )}
            {connection?.state === 'sleeping' && (
              <Alert variant="info">
                La sesión está vinculada y guardada en el servidor; se reanudará al procesar un envío.
                {(connection.sender_name || connection.sender_phone_masked) && <span className="block mt-1">Remitente: {[connection.sender_name, connection.sender_phone_masked].filter(Boolean).join(' · ')}</span>}
              </Alert>
            )}
          </Card>}
          {owner && <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-3">Plantilla del mensaje</h2>
            <div className="space-y-4">
              <Field label="Contenido" hint={`Variables: ${data?.placeholders?.join(' ')}`}>
                <textarea className={inputCls} rows={4} value={template} onChange={(e) => setTemplate(e.target.value)} />
              </Field>
              <Button onClick={save} disabled={act.busy}>Guardar plantilla</Button>
            </div>
          </Card>}
          {owner && <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-3">Enviar mensaje de prueba</h2>
            <div className="flex gap-3 items-end">
              <div className="flex-1"><Input label="Teléfono" placeholder="612345678" value={phone} onChange={(e) => setPhone(e.target.value)} /></div>
              <Button variant="secondary" onClick={test} disabled={act.busy || !phone || connection?.state !== 'connected'}>Probar</Button>
            </div>
            <p className="text-xs text-surface-500 mt-3">Mensajes este mes: <strong>{data?.messages_this_month ?? 0}</strong> de {data?.included_messages ?? 0} incluidos en el bono; cada mensaje extra se factura a {data?.extra_message_price ?? 0} €.</p>
          </Card>}
        </div>
      )}
    </SidebarLayout>
  )
}
