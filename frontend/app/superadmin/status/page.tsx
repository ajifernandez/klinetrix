'use client'

import SidebarLayout from '@/components/ui/layout'
import { useState, useEffect, useCallback } from 'react'
import { api, getApiBase, getToken } from '@/lib/api'

const API_BASE = getApiBase()

type WhatsAppOperationsStatus = {
  service: { status: string; detail: string }
  worker: { enabled: boolean; active: boolean; state: string; last_heartbeat_at: string | null }
  queue: { queued: number; processing: number; failed_last_24h: number; sent_last_24h: number }
  last_success_at: string | null
  last_failure_at: string | null
  checked_at: string
}

const STATUS_LABEL: Record<string, string> = {
  operational: 'Operativo',
  degraded: 'Degradado',
  error: 'Error',
  disabled: 'Desactivado',
}

const STATUS_COLOR: Record<string, string> = {
  operational: 'bg-success-500',
  degraded: 'bg-warning-500',
  error: 'bg-danger-500',
  disabled: 'bg-surface-400',
}

const OVERALL_LABEL: Record<string, string> = {
  operational: 'Todos los sistemas operativos',
  degraded: 'Servicios degradados',
  partial_outage: 'Interrupción parcial',
  major_outage: 'Interrupción mayor',
}

const OVERALL_COLOR: Record<string, string> = {
  operational: 'bg-success-500',
  degraded: 'bg-warning-500',
  partial_outage: 'bg-warning-600',
  major_outage: 'bg-danger-500',
}

const INCIDENT_STATUS_OPTIONS = [
  { value: 'investigating', label: 'Investigando', color: 'bg-danger-500 text-white' },
  { value: 'identified', label: 'Identificado', color: 'bg-warning-500 text-white' },
  { value: 'monitoring', label: 'Monitorizando', color: 'bg-brand-500 text-white' },
  { value: 'resolved', label: 'Resuelto', color: 'bg-success-500 text-white' },
]

const SEVERITY_OPTIONS = [
  { value: 'minor', label: 'Menor' },
  { value: 'major', label: 'Mayor' },
  { value: 'critical', label: 'Crítico' },
  { value: 'maintenance', label: 'Mantenimiento' },
]

const SERVICE_OPTIONS = [
  { value: 'all', label: 'Todos los servicios' },
  { value: 'backend', label: 'Backend API' },
  { value: 'database', label: 'Base de datos' },
  { value: 'email', label: 'Email' },
  { value: 'jitsi', label: 'Video (Jitsi)' },
  { value: 'stripe', label: 'Pagos (Stripe)' },
  { value: 'redis', label: 'Redis' },
]

function timeAgo(iso: string): string {
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'ahora mismo'
  if (mins < 60) return `hace ${mins} min`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24) return `hace ${hrs}h`
  const days = Math.floor(hrs / 24)
  return `hace ${days}d`
}

function dateTime(iso?: string | null): string {
  return iso ? new Date(iso).toLocaleString('es-ES', { dateStyle: 'short', timeStyle: 'short' }) : 'Sin registros'
}

export default function SuperadminStatusPage() {
  const [status, setStatus] = useState<any>(null)
  const [incidents, setIncidents] = useState<any[]>([])
  const [whatsappStatus, setWhatsappStatus] = useState<WhatsAppOperationsStatus | null>(null)
  const [whatsappError, setWhatsappError] = useState('')
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    title: '',
    description: '',
    service: 'all',
    severity: 'minor',
    status: 'investigating',
  })
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')

  const token = getToken()

  const fetchAll = useCallback(async () => {
    try {
      const [statusRes, incidentsResult, whatsappResult] = await Promise.all([
        fetch(`${API_BASE}/monitoring/status`),
        api<any[]>('/monitoring/status/incidents?limit=50')
          .then((data) => ({ data }))
          .catch((error) => ({ error })),
        api<WhatsAppOperationsStatus>('/monitoring/status/whatsapp')
          .then((data) => ({ data }))
          .catch((error) => ({ error })),
      ])
      if (statusRes.ok) {
        const data = await statusRes.json()
        setStatus(data)
      }
      if ('data' in incidentsResult) setIncidents(incidentsResult.data)
      else setIncidents([])
      if ('data' in whatsappResult) {
        setWhatsappStatus(whatsappResult.data)
        setWhatsappError('')
      } else {
        setWhatsappStatus(null)
        setWhatsappError('No se pudo consultar el servicio WhatsApp.')
      }
    } catch (e) {
      console.error('Failed to fetch status:', e)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    fetchAll()
    const interval = setInterval(fetchAll, 30000)
    return () => clearInterval(interval)
  }, [fetchAll])

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault()
    setMessage('')
    setSaving(true)
    try {
      const res = await fetch(`${API_BASE}/monitoring/status/incidents`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(form),
      })
      if (res.ok) {
        setMessage('Incidente creado')
        setShowForm(false)
        setForm({ title: '', description: '', service: 'all', severity: 'minor', status: 'investigating' })
        fetchAll()
      } else {
        const err = await res.json()
        setMessage(`Error: ${err.detail || 'No se pudo crear'}`)
      }
    } catch {
      setMessage('Error de conexión')
    } finally {
      setSaving(false)
    }
  }

  const handleUpdateStatus = async (incidentId: number, newStatus: string) => {
    try {
      const res = await fetch(`${API_BASE}/monitoring/status/incidents/${incidentId}`, {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ status: newStatus }),
      })
      if (res.ok) {
        fetchAll()
      }
    } catch {
      console.error('Failed to update incident')
    }
  }

  const activeIncidents = incidents.filter((i) => i.status !== 'resolved')
  const resolvedIncidents = incidents.filter((i) => i.status === 'resolved')

  return (
    <SidebarLayout
      title="Estado del sistema"
      subtitle="Gestiona el estado de los servicios y las incidencias públicas."
      rightActions={(
        <>
          <a href="/status" target="_blank" rel="noopener noreferrer" className="text-sm text-brand-600 hover:underline dark:text-brand-400">
            Ver página pública →
          </a>
          <button
            onClick={() => setShowForm(!showForm)}
            className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
          >
            {showForm ? 'Cancelar' : '+ Nuevo incidente'}
          </button>
        </>
      )}
    >
      <div className="space-y-8">

      {/* Overall Status */}
      {status && (
        <div className={`p-6 rounded-lg border ${status.overall_status === 'operational' ? 'border-success-200 bg-success-50 dark:border-success-800 dark:bg-success-900/10' : 'border-warning-200 bg-warning-50 dark:border-warning-800 dark:bg-warning-900/10'}`}>
          <div className="flex items-center gap-3 mb-4">
            <div className={`w-3 h-3 rounded-full ${OVERALL_COLOR[status.overall_status]}`} />
            <h2 className="text-lg font-semibold text-surface-900 dark:text-white">
              {OVERALL_LABEL[status.overall_status]}
            </h2>
          </div>

          {/* Services Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {status.services.map((svc: any) => (
              <div key={svc.name} className="flex items-center justify-between p-3 rounded-md bg-white dark:bg-surface-800 border border-surface-200 dark:border-surface-700">
                <span className="text-sm font-medium text-surface-700 dark:text-surface-200">{svc.name}</span>
                <div className="flex items-center gap-2">
                  <div className={`w-2 h-2 rounded-full ${STATUS_COLOR[svc.status]}`} />
                  <span className="text-xs text-surface-500 dark:text-surface-400">{STATUS_LABEL[svc.status]}</span>
                </div>
              </div>
            ))}
          </div>

          {/* Uptime */}
          <div className="mt-4 pt-4 border-t border-surface-200 dark:border-surface-700 flex items-center gap-2">
            <svg className="w-5 h-5 text-success-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <span className="text-sm text-surface-600 dark:text-surface-300">
              Disponibilidad (30 días): <span className="font-bold text-success-600 dark:text-success-400">{status.uptime_30d}%</span>
            </span>
          </div>
        </div>
      )}

      <section
        data-testid="status-whatsapp-ops"
        className="p-6 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800"
      >
        <div className="flex flex-wrap items-start justify-between gap-3 mb-5">
          <div>
            <h2 className="text-lg font-semibold text-surface-900 dark:text-white">Servicio de WhatsApp</h2>
            <p className="mt-1 text-sm text-surface-600 dark:text-surface-300">
              Estado global del servicio, del worker y de la cola de envíos.
            </p>
          </div>
          <span className={`px-2.5 py-1 rounded-full text-xs font-semibold ${whatsappStatus?.service.status === 'operational' ? 'bg-success-100 text-success-700 dark:bg-success-900/30 dark:text-success-300' : 'bg-danger-100 text-danger-700 dark:bg-danger-900/30 dark:text-danger-300'}`}>
            {whatsappStatus?.service.status === 'operational' ? 'Servicio operativo' : whatsappError ? 'Sin diagnóstico' : 'Servicio no disponible'}
          </span>
        </div>

        <p className="mb-5 text-sm text-surface-600 dark:text-surface-300">
          {whatsappStatus?.service.detail || whatsappError || 'Consultando el servicio…'}
        </p>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
          <div className="p-4 rounded-md bg-surface-50 dark:bg-surface-900/50">
            <p className="text-xs text-surface-500 dark:text-surface-400">Worker de cola</p>
            <p className="mt-1 font-semibold text-surface-900 dark:text-white">
              {whatsappStatus?.worker.active ? 'Worker activo' : whatsappStatus?.worker.state === 'disabled' ? 'Worker desactivado' : whatsappStatus ? 'Sin heartbeat reciente' : 'Sin diagnóstico'}
            </p>
            <p className="mt-1 text-xs text-surface-500 dark:text-surface-400">
              Último heartbeat: {dateTime(whatsappStatus?.worker.last_heartbeat_at)}
            </p>
          </div>
          <div className="p-4 rounded-md bg-surface-50 dark:bg-surface-900/50">
            <p className="text-xs text-surface-500 dark:text-surface-400">Cola actual</p>
            <p className="mt-1 font-semibold text-surface-900 dark:text-white">
              {whatsappStatus ? `${whatsappStatus.queue.queued} en cola · ${whatsappStatus.queue.processing} procesando` : 'Sin diagnóstico'}
            </p>
            <p className="mt-1 text-xs text-surface-500 dark:text-surface-400">
              {whatsappStatus ? `Fallos en últimas 24 h: ${whatsappStatus.queue.failed_last_24h}` : 'No disponible'}
            </p>
          </div>
          <div className="p-4 rounded-md bg-surface-50 dark:bg-surface-900/50">
            <p className="text-xs text-surface-500 dark:text-surface-400">Actividad reciente</p>
            <p className="mt-1 font-semibold text-surface-900 dark:text-white">
              {whatsappStatus ? `${whatsappStatus.queue.sent_last_24h} enviados en 24 h` : 'Sin diagnóstico'}
            </p>
            <p className="mt-1 text-xs text-surface-500 dark:text-surface-400">
              Último envío: {dateTime(whatsappStatus?.last_success_at)}
            </p>
            <p className="mt-1 text-xs text-surface-500 dark:text-surface-400">
              Último fallo: {dateTime(whatsappStatus?.last_failure_at)}
            </p>
          </div>
        </div>
        {whatsappStatus && (
          <p className="mt-4 text-xs text-surface-500 dark:text-surface-400">
            Actualizado: {dateTime(whatsappStatus.checked_at)} · Se comprueba cada 30 segundos.
          </p>
        )}
      </section>

      {/* Create Incident Form */}
      {showForm && (
        <div className="p-6 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
          <h3 className="text-base font-semibold text-surface-900 dark:text-white mb-4">Nuevo incidente</h3>
          {message && (
            <div className={`mb-4 p-3 rounded-md text-sm ${message.startsWith('Error') ? 'bg-danger-50 text-danger-700 dark:bg-danger-900/20 dark:text-danger-300' : 'bg-success-50 text-success-700 dark:bg-success-900/20 dark:text-success-300'}`}>
              {message}
            </div>
          )}
          <form onSubmit={handleCreate} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1">Título</label>
              <input
                type="text"
                required
                className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-md text-sm bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="Ej: Interrupción en el servicio de email"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1">Descripción</label>
              <textarea
                required
                rows={3}
                className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-md text-sm bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500 resize-none"
                placeholder="Describe el incidente y su impacto..."
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1">Servicio</label>
                <select
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-md text-sm bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  value={form.service}
                  onChange={(e) => setForm({ ...form, service: e.target.value })}
                >
                  {SERVICE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1">Severidad</label>
                <select
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-md text-sm bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  value={form.severity}
                  onChange={(e) => setForm({ ...form, severity: e.target.value })}
                >
                  {SEVERITY_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-200 mb-1">Estado</label>
                <select
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-md text-sm bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  value={form.status}
                  onChange={(e) => setForm({ ...form, status: e.target.value })}
                >
                  {INCIDENT_STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>{opt.label}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex justify-end">
              <button
                type="submit"
                disabled={saving}
                className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors disabled:opacity-50"
              >
                {saving ? 'Creando...' : 'Crear incidente'}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Active Incidents */}
      {activeIncidents.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
            Incidencias activas ({activeIncidents.length})
          </h2>
          <div className="space-y-3">
            {activeIncidents.map((inc) => (
              <div key={inc.id} className="p-4 rounded-lg border border-warning-200 dark:border-warning-800 bg-warning-50 dark:bg-warning-900/10">
                <div className="flex items-start justify-between gap-4 mb-2">
                  <div>
                    <h3 className="font-medium text-surface-900 dark:text-white">{inc.title}</h3>
                    <p className="text-sm text-surface-600 dark:text-surface-300 mt-1">{inc.description}</p>
                  </div>
                  <select
                    value={inc.status}
                    onChange={(e) => handleUpdateStatus(inc.id, e.target.value)}
                    className="px-2 py-1 text-xs font-medium rounded-md border border-surface-300 dark:border-surface-600 bg-white dark:bg-surface-700 text-surface-900 dark:text-white focus:outline-none focus:ring-2 focus:ring-brand-500"
                  >
                    {INCIDENT_STATUS_OPTIONS.map((opt) => (
                      <option key={opt.value} value={opt.value}>{opt.label}</option>
                    ))}
                  </select>
                </div>
                <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-surface-400">
                  <span>{inc.service}</span>
                  <span>·</span>
                  <span>{inc.severity}</span>
                  <span>·</span>
                  <span>Desde: {timeAgo(inc.started_at)}</span>
                  <span>·</span>
                  <span>Actualizado: {timeAgo(inc.updated_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Resolved Incidents */}
      {resolvedIncidents.length > 0 && (
        <div>
          <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-4">
            Resueltos ({resolvedIncidents.length})
          </h2>
          <div className="space-y-3">
            {resolvedIncidents.map((inc) => (
              <div key={inc.id} className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800 opacity-75">
                <div className="flex items-start justify-between gap-4 mb-1">
                  <div>
                    <h3 className="font-medium text-surface-900 dark:text-white text-sm">{inc.title}</h3>
                    <p className="text-sm text-surface-600 dark:text-surface-300">{inc.description}</p>
                  </div>
                  <span className="px-2.5 py-0.5 text-xs font-medium rounded-full bg-success-500 text-white">
                    Resuelto
                  </span>
                </div>
                <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-surface-400 mt-2">
                  <span>{inc.service}</span>
                  <span>·</span>
                  <span>Inicio: {timeAgo(inc.started_at)}</span>
                  {inc.resolved_at && (
                    <>
                      <span>·</span>
                      <span>Resuelto: {timeAgo(inc.resolved_at)}</span>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Empty State */}
      {incidents.length === 0 && !showForm && (
        <div className="p-8 rounded-lg border border-surface-200 dark:border-surface-700 text-center">
          <svg className="w-12 h-12 mx-auto text-success-400 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <p className="text-surface-600 dark:text-surface-300 font-medium">Sin incidencias</p>
          <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">
            Todos los sistemas funcionan correctamente. Crea un incidente cuando sea necesario.
          </p>
        </div>
      )}
      </div>
    </SidebarLayout>
  )
}
