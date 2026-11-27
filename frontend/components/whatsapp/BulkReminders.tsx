'use client'

import { useEffect, useMemo, useState } from 'react'
import { Alert, Badge, Button, Card, Field, Input, Spinner, Table, Td, Tr, inputCls } from '@/components/ui/components'
import Combobox from '@/components/ui/Combobox'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { confirmDialog } from '@/components/ui/confirm'

const SHIFTS: [string, string][] = [['all', 'Todo el día'], ['morning', 'Mañana (hasta las 14:00)'], ['afternoon', 'Tarde (desde las 14:00)']]
const tomorrow = () => { const d = new Date(Date.now() + 86400000); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10) }

/** Send a WhatsApp reminder to everyone with an appointment on a day + shift, optionally one specialty or one doctor. */
export default function BulkReminders() {
  const q = typeof window !== 'undefined' ? new URLSearchParams(window.location.search) : new URLSearchParams()
  const [day, setDay] = useState(q.get('day') || tomorrow())
  const [shift, setShift] = useState(q.get('shift') || 'all')
  const [specialty, setSpecialty] = useState(q.get('specialty') || '')
  const [doctor, setDoctor] = useState(q.get('doctor') || '')
  const [picked, setPicked] = useState<Set<number>>(new Set())
  const [template, setTemplate] = useState<string | null>(null)
  const [resend, setResend] = useState(false)
  const [result, setResult] = useState<any>(null)
  const act = useAction()

  const qs = new URLSearchParams({ day, shift, ...(specialty && { specialty }), ...(doctor && { doctor_id: doctor }) }).toString()
  const prev = useLoad<any>(`/addons/whatsapp/bulk/preview?${qs}`)
  const history = useLoad<any[]>('/addons/whatsapp/bulk/history')
  const queueActivity = useLoad<any>('/addons/whatsapp/jobs?limit=20')
  const rows: any[] = prev.data?.recipients || []
  const doctors: any[] = prev.data?.doctors || []
  const visibleDoctors = specialty ? doctors.filter((d) => d.specialty === specialty) : doctors

  // by default everyone with a phone who has not been messaged today is selected
  useEffect(() => {
    setPicked(new Set(rows.filter((r) => r.has_phone && !(r.last_sent && r.last_sent.slice(0, 10) === new Date().toISOString().slice(0, 10))).map((r) => r.id)))
    setResult(null)
  }, [prev.data]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    if (!result?.id || result.status === 'completed') return
    let active = true
    const timer = setInterval(async () => {
      try {
        const status = await api<any>(`/addons/whatsapp/bulk/jobs/${result.id}`)
        if (!active) return
        setResult((current: any) => ({ ...current, ...status, skipped: current?.skipped || [] }))
        history.reload()
      } catch {
        // Keep showing the last known state; the next poll can recover from a temporary API error.
      }
    }, 2000)
    return () => { active = false; clearInterval(timer) }
  }, [result?.id, result?.status])

  useEffect(() => {
    const timer = setInterval(() => { void queueActivity.reload() }, 5000)
    return () => clearInterval(timer)
  }, [queueActivity.reload])

  const text = template ?? prev.data?.template ?? ''
  const example = useMemo(() => {
    const first = rows[0]
    return first && prev.data ? text.replace('{nombre}', first.patient || '').replace('{especialidad}', first.specialty || 'consulta').replace('{cuando}', prev.data.when).replace('{hora}', first.time).replace('{fecha}', day.split('-').reverse().join('/')).replace('{enlace}', '') : ''
  }, [rows, text, prev.data, day])

  const toggle = (id: number) => setPicked((s) => { const n = new Set(s); n.has(id) ? n.delete(id) : n.add(id); return n })
  const withPhone = rows.filter((r) => r.has_phone)
  const send = async () => {
    if (!(await confirmDialog(`¿Enviar este WhatsApp a ${picked.size} paciente(s)?`))) return
    act.run(async () => {
      const r = await api<any>('/addons/whatsapp/bulk/send', { method: 'POST', json: {
        day, shift, specialty: specialty || null, doctor_id: doctor ? Number(doctor) : null,
        consultation_ids: Array.from(picked), template: template && template !== prev.data?.template ? template : null, resend } })
      setResult(r)
      prev.reload()
      history.reload()
    })
  }

  return (
    <Card>
      <h2 className="text-base font-semibold text-surface-900">Enviar recordatorio a un turno</h2>
      <p className="text-sm text-surface-500 mb-4">Elige el día y el turno, filtra por especialidad o médico y revisa destinatarios. Los envíos se procesan en el servidor aunque cierres esta página.</p>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-3 items-end">
        <Input label="Día de las citas" type="date" value={day} onChange={(e) => setDay(e.target.value)} />
        <Field label="Turno">
          <select className={inputCls} value={shift} onChange={(e) => setShift(e.target.value)}>{SHIFTS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
        </Field>
        <Combobox label="Especialidad" value={specialty} emptyLabel="Todas" placeholder="Todas" options={(prev.data?.specialties || []).map((s: string) => ({ value: s, label: s }))}
          onChange={(v) => { setSpecialty(v); setDoctor('') }} />
        <Combobox label="Médico" value={doctor} emptyLabel="Todos" placeholder="Todos" options={visibleDoctors.map((d) => ({ value: String(d.id), label: d.name, sub: d.specialty || undefined }))} onChange={setDoctor} />
      </div>

      {prev.error && <Alert variant="error" className="mt-4">{prev.error}</Alert>}
      {prev.loading && !prev.data ? <Spinner /> : (
        <>
          <div className="mt-5 flex items-center justify-between">
            <div className="text-sm text-surface-600"><strong>{rows.length}</strong> cita(s) · <strong>{withPhone.length}</strong> con teléfono · <strong>{picked.size}</strong> seleccionada(s)</div>
            {withPhone.length > 0 && <div className="flex gap-2">
              <Button size="sm" variant="ghost" onClick={() => setPicked(new Set(withPhone.map((r) => r.id)))}>Marcar todos</Button>
              <Button size="sm" variant="ghost" onClick={() => setPicked(new Set())}>Quitar todos</Button>
            </div>}
          </div>

          <div className="mt-2 border border-surface-200 rounded-lg overflow-hidden max-h-96 overflow-y-auto">
            <Table head={['', 'Hora', 'Paciente', 'Teléfono', 'Médico', '']}
              empty={<p className="p-6 text-sm text-surface-500">No hay citas pendientes de ese día y filtros.</p>}>
              {rows.map((r) => (
                <Tr key={r.id}>
                  <Td><input type="checkbox" disabled={!r.has_phone} checked={picked.has(r.id)} onChange={() => toggle(r.id)} /></Td>
                  <Td className="whitespace-nowrap">{r.time}</Td>
                  <Td className="font-medium text-surface-900">{r.patient}</Td>
                  <Td>{r.has_phone ? r.phone : <Badge variant="danger">Sin teléfono</Badge>}</Td>
                  <Td className="text-xs">{r.doctor}<div className="text-surface-500">{r.specialty}</div></Td>
                  <Td className="text-xs text-surface-500">{r.last_sent ? `Enviado ${fmtDateTime(r.last_sent)}` : ''}</Td>
                </Tr>
              ))}
            </Table>
          </div>

          {rows.length > 0 && (
            <div className="mt-5 grid md:grid-cols-2 gap-4">
              <Field label="Mensaje" hint="Variables: {nombre} {especialidad} {cuando} {hora} {fecha}. Si lo cambias, solo vale para este envío.">
                <textarea className={inputCls} rows={4} value={text} onChange={(e) => setTemplate(e.target.value)} />
              </Field>
              <div>
                <span className="block text-sm font-medium text-surface-700 mb-1.5">Así lo verá el primer paciente</span>
                <div className="bg-success-50 border border-success-200 rounded-lg p-3 text-sm text-surface-800 whitespace-pre-wrap">{example}</div>
              </div>
            </div>
          )}

          <div className="mt-4 flex flex-wrap items-center gap-4">
            <Button onClick={send} disabled={act.busy || picked.size === 0}>{act.busy ? 'Encolando…' : `Encolar WhatsApp para ${picked.size} paciente${picked.size === 1 ? '' : 's'}`}</Button>
            <label className="flex items-center gap-2 text-xs text-surface-500"><input type="checkbox" checked={resend} onChange={(e) => setResend(e.target.checked)} />Reenviar también a quien ya recibió un mensaje hoy</label>
          </div>
          {act.error && <Alert variant="error" className="mt-3">{act.error}</Alert>}
        </>
      )}

      {result && (
        <div className="mt-4 space-y-2">
          <Alert variant={result.status === 'completed' && !result.failed_count ? 'success' : result.status === 'completed' ? 'warning' : 'info'}>
            {result.status === 'completed' ? 'Envío terminado.' : `Estado: ${result.status === 'processing' ? 'enviando' : 'en cola'}.`}
            {' '}Entregados: <strong>{result.sent}</strong> de {result.total - (result.skipped_count ?? result.skipped?.length ?? 0)}.
            {result.queued > 0 && ` En cola: ${result.queued}.`}
            {result.failed_count > 0 && ` Fallidos: ${result.failed_count}.`}
            {(result.skipped_count ?? result.skipped?.length ?? 0) > 0 && ` Omitidos: ${result.skipped_count ?? result.skipped.length}.`}
          </Alert>
          {[...(result.failed || []), ...(result.skipped || [])].map((x: any, i: number) => <div key={`${x.id}-${i}`} className="text-xs text-surface-600">· {x.patient}: {x.reason}</div>)}
          {result.sender_account && <p className="text-xs text-surface-500">Remitente: {result.sender_account}</p>}
        </div>
      )}

      <div className="mt-8 pt-5 border-t border-surface-200">
        <h3 className="text-sm font-semibold text-surface-900 mb-2">Últimos envíos</h3>
        <Table head={['Cuándo', 'Quién', 'Citas del día', 'Filtro', 'Estado', 'Remitente', { label: 'Entregados', right: true }, { label: 'En cola', right: true }, { label: 'Fallidos', right: true }]}
          empty={<p className="text-sm text-surface-500">Aún no has enviado ningún recordatorio por turno.</p>}>
          {(history.data || []).map((h) => (
            <Tr key={h.id}><Td className="whitespace-nowrap text-xs">{fmtDateTime(h.at)}</Td><Td>{h.by}</Td><Td>{h.day.split('-').reverse().join('/')}</Td><Td className="text-xs">{h.filters}</Td>
              <Td>{h.status === 'completed' ? 'Terminado' : h.status === 'processing' ? 'Enviando' : 'En cola'}</Td><Td className="text-xs">{h.sender_account || '—'}</Td>
              <Td right>{h.sent}/{Math.max(0, h.total - (h.skipped || 0))}</Td><Td right>{h.queued || '—'}</Td><Td right>{h.failed || '—'}</Td></Tr>
          ))}
        </Table>
      </div>

      <div className="mt-8 pt-5 border-t border-surface-200">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
          <h3 className="text-sm font-semibold text-surface-900">Actividad reciente del servidor</h3>
          <span className="text-xs text-surface-500">En cola: {queueActivity.data?.counts?.queued ?? 0} · Enviando: {queueActivity.data?.counts?.processing ?? 0} · Fallidos históricos: {queueActivity.data?.counts?.failed ?? 0}</span>
        </div>
        {queueActivity.error ? <Alert variant="warning">No se pudo cargar la actividad de la cola.</Alert> : (
          <Table head={['Fecha', 'Paciente', 'Tipo', 'Solicitó', 'Estado', { label: 'Intentos', right: true }, 'Detalle']} empty={<p className="text-sm text-surface-500">Aún no hay trabajos de WhatsApp.</p>}>
            {(queueActivity.data?.jobs || []).map((job: any) => (
              <Tr key={job.id}>
                <Td className="whitespace-nowrap text-xs">{fmtDateTime(job.created_at)}</Td>
                <Td>{job.patient}<div className="text-xs text-surface-500">{job.appointment_at ? fmtDateTime(job.appointment_at) : ''}</div></Td>
                <Td className="text-xs">{job.type === 'auto_24h' ? 'Automático · 24 h' : job.type === 'auto_1h' ? 'Automático · 1 h' : job.type === 'bulk' ? 'Por turno' : 'Individual'}</Td>
                <Td>{job.requested_by}</Td>
                <Td>{job.status === 'sent' ? 'Entregado' : job.status === 'failed' ? 'Fallido' : job.status === 'processing' ? 'Enviando' : 'En cola'}</Td>
                <Td right>{job.attempts}/{job.max_attempts}</Td>
                <Td className="text-xs text-danger-700">{job.last_error || (job.sent_at ? `Entregado ${fmtDateTime(job.sent_at)}` : '—')}</Td>
              </Tr>
            ))}
          </Table>
        )}
        {queueActivity.data?.sender_account && <p className="mt-2 text-xs text-surface-500">Remitente activo: {queueActivity.data.sender_account}</p>}
      </div>
    </Card>
  )
}
