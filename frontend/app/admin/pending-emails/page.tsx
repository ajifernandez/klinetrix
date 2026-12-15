'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Badge, Button, Card, Spinner } from '@/components/ui/components'
import { api, getIntlLocale } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { confirmDialog } from '@/components/ui/confirm'

function buildEmailPreview(html: string): string {
  return `<!doctype html>
<html><head><meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data: blob:; style-src 'unsafe-inline'"></head>
<body>${html}</body></html>`
}

export default function PendingEmailsPage() {
  const { data, loading, reload } = useLoad<any>('/admin/pending-emails')
  const act = useAction()
  const [expanded, setExpanded] = useState<number | null>(null)

  const emails = data?.emails || []

  const clearAll = async () => (await confirmDialog('¿Borrar todo el registro de emails?')) && act.run(async () => {
    await api('/admin/pending-emails/clear', { method: 'POST' })
    reload()
  })

  const toggleExpand = (i: number) => setExpanded(expanded === i ? null : i)

  // Auto-refresh every 5 seconds
  useEffect(() => {
    const interval = setInterval(reload, 5000)
    return () => clearInterval(interval)
  }, [reload])

  const subjectType = (subject: string) => {
    if (subject.includes('confirmada')) return 'success'
    if (subject.includes('contraseña') || subject.includes('Restablecer')) return 'warning'
    if (subject.includes('Factura')) return 'info'
    if (subject.includes('Recordatorio')) return 'warning'
    if (subject.includes('Bienvenido')) return 'success'
    if (subject.includes('Portal')) return 'info'
    return 'neutral'
  }

  return (
    <SidebarLayout
      title="Emails pendientes"
      subtitle="Emails que se habrían enviado en modo demo. Copia los enlaces para completar flujos durante la demo."
    >
      <Card>
        {loading ? <Spinner /> : (
          <div>
            <div className="flex items-center justify-between mb-4">
              <p className="text-sm text-surface-600">
                {emails.length} email{emails.length !== 1 ? 's' : ''} en cola · Se actualiza automáticamente cada 5 segundos
              </p>
              {emails.length > 0 && (
                <Button size="sm" variant="secondary" onClick={clearAll} disabled={act.busy}>
                  Borrar todo
                </Button>
              )}
            </div>

            {emails.length === 0 ? (
              <div className="text-center py-12 text-surface-500">
                <p className="text-lg mb-2">No hay emails pendientes</p>
                <p className="text-sm">
                  Cuando se envíen emails (registro, recordatorios, facturas), aparecerán aquí.
                </p>
              </div>
            ) : (
              <div className="space-y-2">
                {emails.map((email: any, i: number) => (
                  <div
                    key={i}
                    className="border border-surface-200 rounded-lg overflow-hidden"
                  >
                    <button
                      onClick={() => toggleExpand(i)}
                      className="w-full flex items-center justify-between px-4 py-3 text-left hover:bg-surface-50 transition-colors"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <Badge variant={subjectType(email.subject)}>{email.subject}</Badge>
                        <span className="text-sm text-surface-600 truncate">{email.to}</span>
                      </div>
                      <div className="flex items-center gap-2 shrink-0 ml-3">
                        {email.has_attachment && (
                          <span className="text-xs text-surface-500">📎 PDF</span>
                        )}
                        <span className="text-xs text-surface-500 dark:text-surface-400">
                          {new Date(email.sent_at).toLocaleTimeString(getIntlLocale(), { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                        </span>
                        <span className="text-surface-500 dark:text-surface-400 text-sm">
                          {expanded === i ? '▴' : '▾'}
                        </span>
                      </div>
                    </button>

                    {expanded === i && (
                      <div className="border-t border-surface-200 px-4 py-3 bg-surface-50 space-y-3">
                        <div>
                          <span className="text-xs font-medium text-surface-500 uppercase">Para</span>
                          <p className="text-sm text-surface-800">{email.to}</p>
                        </div>
                        <div>
                          <span className="text-xs font-medium text-surface-500 uppercase">Asunto</span>
                          <p className="text-sm text-surface-800">{email.subject}</p>
                        </div>
                        <div>
                          <span className="text-xs font-medium text-surface-500 uppercase">Contenido</span>
                          <iframe
                            title="Vista previa del email"
                            sandbox=""
                            srcDoc={buildEmailPreview(email.html || '<em>Sin contenido</em>')}
                            className="mt-1 w-full h-60 text-sm bg-white border border-surface-200 rounded"
                          />
                        </div>
                        <div className="flex gap-2">
                          <button
                            onClick={() => navigator.clipboard.writeText(email.to)}
                            className="text-xs text-brand-600 underline hover:text-brand-700"
                          >
                            Copiar email
                          </button>
                          <button
                            onClick={() => navigator.clipboard.writeText(email.html)}
                            className="text-xs text-brand-600 underline hover:text-brand-700"
                          >
                            Copiar HTML
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            )}

            <div className="mt-6 pt-4 border-t border-surface-200">
              <p className="text-xs text-surface-500">
                💡 <strong>Tip para demos:</strong> Cuando registres un paciente o envíes un recordatorio,
                el enlace de verificación aparecerá aquí. Cópialo y pégalo en el navegador para completar el flujo sin email real.
              </p>
            </div>
          </div>
        )}
      </Card>
    </SidebarLayout>
  )
}
