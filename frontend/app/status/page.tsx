'use client'

import { useState, useEffect, useCallback } from 'react'
import Link from 'next/link'
import { getApiBase } from '@/lib/api'
import { APP_BRAND_NAME } from '@/lib/brand'

const API_BASE = getApiBase()

type BuildInfo = {
  version: string
  commit: string
  built_at: string | null
}

type ServiceStatus = {
  name: string
  status: string
  detail?: string
  recommendation?: string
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

const OVERALL_BG: Record<string, string> = {
  operational: 'from-success-50 to-white',
  degraded: 'from-warning-50 to-white',
  partial_outage: 'from-warning-50 to-white',
  major_outage: 'from-danger-50 to-white',
}

const INCIDENT_STATUS_LABEL: Record<string, string> = {
  investigating: 'Investigando',
  identified: 'Identificado',
  monitoring: 'Monitorizando',
  resolved: 'Resuelto',
}

const INCIDENT_STATUS_COLOR: Record<string, string> = {
  investigating: 'bg-danger-500 text-white',
  identified: 'bg-warning-500 text-white',
  monitoring: 'bg-brand-500 text-white',
  resolved: 'bg-success-500 text-white',
}

const SEVERITY_LABEL: Record<string, string> = {
  minor: 'Menor',
  major: 'Mayor',
  critical: 'Crítico',
  maintenance: 'Mantenimiento',
}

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

export default function StatusPage() {
  const [status, setStatus] = useState<any>(null)
  const [incidents, setIncidents] = useState<any[]>([])
  const [buildInfo, setBuildInfo] = useState<BuildInfo | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const fetchStatus = useCallback(async () => {
    try {
      const [statusRes, incidentsRes, versionRes] = await Promise.all([
        fetch(`${API_BASE}/monitoring/status`),
        fetch(`${API_BASE}/monitoring/status/incidents?limit=20`),
        fetch(`${API_BASE}/version`).catch(() => null),
      ])
      if (statusRes.ok) {
        const data = await statusRes.json()
        setStatus(data)
      }
      if (incidentsRes.ok) {
        const data = await incidentsRes.json()
        setIncidents(data)
      }
      if (versionRes?.ok) setBuildInfo(await versionRes.json())
    } catch (e) {
      if (!error) setError('No se pudo cargar el estado de los servicios')
    } finally {
      setLoading(false)
    }
  }, [error])

  useEffect(() => {
    fetchStatus()
    const interval = setInterval(fetchStatus, 30000)
    return () => clearInterval(interval)
  }, [fetchStatus])

  return (
    <div className="min-h-screen bg-white dark:bg-surface-900">
      {/* Navigation */}
      <nav className="border-b border-surface-200 dark:border-surface-700">
        <div className="max-w-5xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-lg font-semibold tracking-tight text-surface-900 dark:text-white">{APP_BRAND_NAME}</span>
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/" className="text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-white transition-colors">
              Volver al inicio
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero Status */}
      <section className={`bg-gradient-to-br ${status ? (OVERALL_BG[status.overall_status] || 'from-surface-50 to-white') : 'from-surface-50 to-white'} dark:from-surface-800 dark:to-surface-900`}>
        <div className="max-w-5xl mx-auto px-6 py-16">
          <div className="flex items-center gap-4 mb-4">
            {loading ? (
              <div className="w-4 h-4 rounded-full bg-surface-300 animate-pulse" />
            ) : (
              <div className={`w-4 h-4 rounded-full ${status ? (OVERALL_COLOR[status.overall_status] || 'bg-surface-300') : 'bg-surface-300'}`} />
            )}
            <h1 className="text-2xl lg:text-3xl font-bold text-surface-900 dark:text-white">
              {loading ? 'Cargando...' : (status ? OVERALL_LABEL[status.overall_status] : 'Estado del sistema')}
            </h1>
          </div>
          <p className="text-surface-600 dark:text-surface-300 max-w-xl">
            Estado en tiempo real de todos los servicios de {APP_BRAND_NAME}.
            {status && ` Última actualización: ${timeAgo(status.timestamp)}`}
          </p>

          {/* Uptime */}
          {status?.uptime_30d !== undefined && (
            <div className="mt-6 inline-flex items-center gap-3 px-4 py-2 rounded-lg bg-white/60 dark:bg-surface-700/60 border border-surface-200 dark:border-surface-600">
              <svg className="w-5 h-5 text-success-500" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
              </svg>
              <span className="text-sm font-medium text-surface-700 dark:text-surface-200">
                Disponibilidad (30 días): <span className="text-success-600 dark:text-success-400 font-bold">{status.uptime_30d}%</span>
              </span>
            </div>
          )}
        </div>
      </section>

      {/* Services */}
      <section className="max-w-5xl mx-auto px-6 py-12">
        <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-6">Estado de servicios</h2>
        {loading ? (
          <div className="space-y-4">
            {[1, 2, 3, 4, 5, 6].map((i) => (
              <div key={i} className="flex items-center justify-between p-4 rounded-lg border border-surface-200 dark:border-surface-700">
                <div className="h-4 w-32 bg-surface-200 dark:bg-surface-700 rounded animate-pulse" />
                <div className="h-4 w-24 bg-surface-200 dark:bg-surface-700 rounded animate-pulse" />
              </div>
            ))}
          </div>
        ) : error ? (
          <div className="p-4 rounded-lg bg-danger-50 dark:bg-danger-900/20 border border-danger-200 dark:border-danger-800 text-danger-700 dark:text-danger-300 text-sm">
            {error}
          </div>
        ) : (
          <div className="space-y-3">
            {status?.services?.map((svc: ServiceStatus) => (
              <div key={svc.name} data-testid={`status-service-${svc.name.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '')}`} className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-surface-700 dark:text-surface-200">{svc.name}</p>
                    {svc.detail && (
                      <p className="mt-1 text-sm text-surface-600 dark:text-surface-300">{svc.detail}</p>
                    )}
                    {svc.recommendation && (
                      <p className="mt-2 text-sm text-surface-500 dark:text-surface-400">
                        <span className="font-semibold">Qué revisar:</span> {svc.recommendation}
                      </p>
                    )}
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <div className={`w-2.5 h-2.5 rounded-full ${STATUS_COLOR[svc.status] || 'bg-surface-300'}`} />
                    <span className="text-sm text-surface-500 dark:text-surface-400">
                      {STATUS_LABEL[svc.status] || svc.status}
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Active Incidents */}
      {status?.active_incidents?.length > 0 && (
        <section className="max-w-5xl mx-auto px-6 pb-12">
          <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-6">Incidencias activas</h2>
          <div className="space-y-4">
            {status.active_incidents.map((inc: any) => (
              <div key={inc.id} className="p-5 rounded-lg border border-warning-200 dark:border-warning-800 bg-warning-50 dark:bg-warning-900/10">
                <div className="flex items-start justify-between gap-4 mb-2">
                  <h3 className="font-medium text-surface-900 dark:text-white">{inc.title}</h3>
                  <span className={`px-2.5 py-0.5 text-xs font-medium rounded-full ${INCIDENT_STATUS_COLOR[inc.status] || 'bg-surface-200 text-surface-700'}`}>
                    {INCIDENT_STATUS_LABEL[inc.status] || inc.status}
                  </span>
                </div>
                <p className="text-sm text-surface-600 dark:text-surface-300 mb-2">{inc.description}</p>
                <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-surface-400">
                  <span>Servicio: {inc.service}</span>
                  <span>·</span>
                  <span>Severidad: {SEVERITY_LABEL[inc.severity] || inc.severity}</span>
                  <span>·</span>
                  <span>Desde: {timeAgo(inc.started_at)}</span>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Incident History */}
      <section className="max-w-5xl mx-auto px-6 pb-16">
        <h2 className="text-lg font-semibold text-surface-900 dark:text-white mb-6">Historial de incidencias</h2>
        {incidents.length === 0 ? (
          <div className="p-8 rounded-lg border border-surface-200 dark:border-surface-700 text-center">
            <svg className="w-12 h-12 mx-auto text-success-400 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
            <p className="text-surface-600 dark:text-surface-300 font-medium">Sin incidencias registradas</p>
            <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">Todos los sistemas funcionan correctamente</p>
          </div>
        ) : (
          <div className="space-y-3">
            {incidents.map((inc: any) => (
              <div key={inc.id} className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
                <div className="flex items-start justify-between gap-4 mb-1">
                  <h3 className="font-medium text-surface-900 dark:text-white text-sm">{inc.title}</h3>
                  <span className={`px-2.5 py-0.5 text-xs font-medium rounded-full ${INCIDENT_STATUS_COLOR[inc.status] || 'bg-surface-200 text-surface-700'}`}>
                    {INCIDENT_STATUS_LABEL[inc.status] || inc.status}
                  </span>
                </div>
                <p className="text-sm text-surface-600 dark:text-surface-300 mb-2">{inc.description}</p>
                <div className="flex items-center gap-3 text-xs text-surface-500 dark:text-surface-400">
                  <span>{inc.service}</span>
                  <span>·</span>
                  <span>{SEVERITY_LABEL[inc.severity] || inc.severity}</span>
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
        )}
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-200 dark:border-surface-700">
        <div className="max-w-5xl mx-auto px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p className="text-sm text-surface-500 dark:text-surface-400">© 2026 {APP_BRAND_NAME}. Todos los derechos reservados.</p>
          <p className="text-sm text-surface-400 dark:text-surface-500">
            <Link href="/privacidad" className="hover:underline">Privacidad</Link> ·{' '}
            <Link href="/terminos" className="hover:underline">Términos</Link> ·{' '}
            <Link href="/contact" className="hover:underline">Contacto</Link>
          </p>
        </div>
        {buildInfo && (
          <p className="max-w-5xl mx-auto px-6 pb-5 text-center text-xs text-surface-400 dark:text-surface-500">
            Versión {buildInfo.version} · commit {buildInfo.commit}
            {buildInfo.built_at && ` · compilado ${new Date(buildInfo.built_at).toLocaleString('es-ES', { timeZone: 'UTC' })} UTC`}
          </p>
        )}
      </footer>
    </div>
  )
}
