'use client'

import { type FormEvent, useEffect, useMemo, useState } from 'react'

import { Alert, Badge, Button, Card, Input, Spinner } from '@/components/ui/components'
import SidebarLayout from '@/components/ui/layout'
import { api, getIntlLocale } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { can, useSession } from '@/lib/session'

type AuditLog = {
  id: number
  user_id: number | null
  user_email: string
  action: string
  resource_type: string
  resource_id: number | string | null
  patient_id: number | null
  clinic_id: number | null
  ip_address: string | null
  created_at: string
  details: string | null
  support_access_session_id: number | null
}

type AuditLogPage = { items: AuditLog[]; total: number; limit: number; offset: number }
type AuditFilters = {
  q: string
  action: string
  resource_type: string
  patient_id: string
  clinic_id: string
  from_date: string
  to_date: string
}

const PAGE_SIZE = 50
const EMPTY_FILTERS: AuditFilters = {
  q: '', action: '', resource_type: '', patient_id: '', clinic_id: '', from_date: '', to_date: '',
}

function actionBadge(action: string) {
  const lower = action.toLowerCase()
  if (lower.includes('create') || lower.includes('add')) return <Badge variant="success">{action}</Badge>
  if (lower.includes('update') || lower.includes('edit')) return <Badge variant="info">{action}</Badge>
  if (lower.includes('delete') || lower.includes('cancel')) return <Badge variant="danger">{action}</Badge>
  if (lower.includes('impersonat') || lower.includes('support_access')) return <Badge variant="warning">{action}</Badge>
  return <Badge variant="neutral">{action}</Badge>
}

export default function AdminAuditLogsPage() {
  useI18n()
  const { session, loading: sessionLoading } = useSession()
  const [draft, setDraft] = useState<AuditFilters>(EMPTY_FILTERS)
  const [filters, setFilters] = useState<AuditFilters>(EMPTY_FILTERS)
  const [page, setPage] = useState(0)
  const [logs, setLogs] = useState<AuditLog[]>([])
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [filterError, setFilterError] = useState('')
  const canView = can(session, 'audit.view')
  const isSuperadmin = Boolean(session?.is_superuser)

  useEffect(() => {
    if (!session || !canView) return
    let active = true
    setLoading(true)
    setError('')
    const params = new URLSearchParams({
      limit: String(PAGE_SIZE),
      offset: String(page * PAGE_SIZE),
      include_total: 'true',
    })
    Object.entries(filters).forEach(([key, value]) => {
      if (value.trim() && (key !== 'clinic_id' || isSuperadmin)) params.set(key, value.trim())
    })

    api<AuditLogPage>(`/rgpd/audit/logs?${params.toString()}`)
      .then((result) => {
        if (!active) return
        setLogs(result.items)
        setTotal(result.total)
      })
      .catch((requestError) => {
        if (active) setError(requestError instanceof Error ? requestError.message : 'No se pudieron cargar los registros.')
      })
      .finally(() => { if (active) setLoading(false) })

    return () => { active = false }
  }, [canView, filters, isSuperadmin, page, session])

  const pages = Math.ceil(total / PAGE_SIZE)
  const firstItem = total === 0 ? 0 : page * PAGE_SIZE + 1
  const lastItem = Math.min((page + 1) * PAGE_SIZE, total)
  const actions = useMemo(() => new Set(logs.map((log) => log.action)).size, [logs])
  const resources = useMemo(() => new Set(logs.map((log) => log.resource_type)).size, [logs])

  const applyFilters = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setFilterError('')
    if (draft.from_date && draft.to_date && draft.from_date > draft.to_date) {
      setFilterError('La fecha final debe ser igual o posterior a la fecha inicial.')
      return
    }
    setFilters({ ...draft })
    setPage(0)
  }

  const clearFilters = () => {
    setDraft(EMPTY_FILTERS)
    setFilters(EMPTY_FILTERS)
    setFilterError('')
    setPage(0)
  }

  if (sessionLoading) return <Spinner />

  if (!canView) {
    return (
      <SidebarLayout title="Auditoría RGPD" subtitle="Registro de accesos a datos clínicos">
        <Alert variant="error">No tienes permiso para consultar los registros de auditoría.</Alert>
      </SidebarLayout>
    )
  }

  return (
    <SidebarLayout title="Auditoría RGPD" subtitle="Busca y revisa accesos a datos clínicos con filtros y paginación">
      <div className="space-y-5">
        <Card>
          <form onSubmit={applyFilters} className="space-y-4">
            <div className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
              <Input label="Buscar en usuario, acción y detalle" placeholder="Texto libre…" value={draft.q}
                onChange={(event) => setDraft({ ...draft, q: event.target.value })} />
              <Input label="Acción exacta" placeholder="VIEW_RECORD" value={draft.action}
                onChange={(event) => setDraft({ ...draft, action: event.target.value })} />
              <Input label="Recurso exacto" placeholder="ClinicalRecord" value={draft.resource_type}
                onChange={(event) => setDraft({ ...draft, resource_type: event.target.value })} />
              <Input label="ID de paciente" type="number" min="1" value={draft.patient_id}
                onChange={(event) => setDraft({ ...draft, patient_id: event.target.value })} />
              {isSuperadmin && <Input label="ID de clínica" type="number" min="1" value={draft.clinic_id}
                onChange={(event) => setDraft({ ...draft, clinic_id: event.target.value })} />}
              <Input label="Desde" type="date" value={draft.from_date}
                onChange={(event) => setDraft({ ...draft, from_date: event.target.value })} />
              <Input label="Hasta (inclusive)" type="date" value={draft.to_date}
                onChange={(event) => setDraft({ ...draft, to_date: event.target.value })} />
            </div>
            {filterError && <Alert variant="error">{filterError}</Alert>}
            <div className="flex flex-wrap justify-end gap-2">
              <Button type="button" variant="secondary" onClick={clearFilters}>Limpiar filtros</Button>
              <Button type="submit" disabled={loading}>Aplicar filtros</Button>
            </div>
          </form>
        </Card>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <Card><p className="text-2xl font-bold">{total}</p><p className="text-sm text-surface-500">Resultados filtrados</p></Card>
          <Card><p className="text-2xl font-bold">{actions}</p><p className="text-sm text-surface-500">Acciones en esta página</p></Card>
          <Card><p className="text-2xl font-bold">{resources}</p><p className="text-sm text-surface-500">Recursos en esta página</p></Card>
        </div>

        {error && <Alert variant="error">{error}</Alert>}
        <Card padding={false}>
          {loading ? <Spinner /> : logs.length === 0 ? (
            <p className="py-8 text-center text-surface-500">No hay registros para los filtros seleccionados.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-surface-200">
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Fecha/Hora</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Usuario</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Acción</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Recurso</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Contexto / detalle</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">Clínica</th>
                    <th className="px-4 py-3 text-left font-medium text-surface-500">IP</th>
                  </tr>
                </thead>
                <tbody>
                  {logs.map((log) => (
                    <tr key={log.id} className="border-b border-surface-100 hover:bg-surface-50">
                      <td className="whitespace-nowrap px-4 py-3 text-surface-600">{new Date(log.created_at).toLocaleString(getIntlLocale())}</td>
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <div className="flex h-7 w-7 items-center justify-center rounded-full bg-brand-100 text-xs font-medium text-brand-700">
                            {(log.user_email || '?')[0].toUpperCase()}
                          </div>
                          <span className="text-surface-900">{log.user_email || 'Usuario eliminado'}</span>
                        </div>
                      </td>
                      <td className="px-4 py-3">{actionBadge(log.action)}</td>
                      <td className="px-4 py-3 text-surface-600">
                        {log.resource_type && <span>{log.resource_type}{log.resource_id && ` #${log.resource_id}`}</span>}
                        {log.patient_id && <div className="text-xs text-surface-500">Paciente #{log.patient_id}</div>}
                      </td>
                      <td className="min-w-64 px-4 py-3 text-surface-600">
                        {log.support_access_session_id && <div className="mb-1"><Badge variant="warning">Acceso de soporte · sesión #{log.support_access_session_id}</Badge></div>}
                        {log.details || '—'}
                      </td>
                      <td className="px-4 py-3 text-surface-600">{log.clinic_id ?? '—'}</td>
                      <td className="px-4 py-3 font-mono text-xs text-surface-500">{log.ip_address || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-surface-200 px-4 py-3 text-sm">
            <span className="text-surface-500">Mostrando {firstItem}–{lastItem} de {total} registros</span>
            <div className="flex items-center gap-2">
              <Button size="sm" variant="secondary" disabled={loading || page === 0} onClick={() => setPage((current) => Math.max(0, current - 1))}>Anterior</Button>
              <span className="text-surface-500">Página {pages === 0 ? 0 : page + 1} de {pages}</span>
              <Button size="sm" variant="secondary" disabled={loading || page + 1 >= pages} onClick={() => setPage((current) => current + 1)}>Siguiente</Button>
            </div>
          </div>
        </Card>
      </div>
    </SidebarLayout>
  )
}
