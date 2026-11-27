'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Field, Input, Modal, Spinner, inputCls } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDate, getApiBase, getToken } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { confirmDialog } from '@/components/ui/confirm'

const FLAG: Record<string, { v: 'success' | 'danger' | 'warning'; t: string }> = { ok: { v: 'success', t: 'Normal' }, high: { v: 'danger', t: 'Alto' }, low: { v: 'warning', t: 'Bajo' } }

function Spark({ points }: { points: { value: number; flag: string }[] }) {
  if (points.length < 2) return null
  const vs = points.map((p) => p.value), min = Math.min(...vs), max = Math.max(...vs), span = max - min || 1
  const xy = points.map((p, i) => `${(i / (points.length - 1)) * 100},${28 - ((p.value - min) / span) * 24}`)
  return (
    <svg viewBox="0 0 100 30" className="w-28 h-8" preserveAspectRatio="none">
      <polyline points={xy.join(' ')} fill="none" stroke="#2563eb" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      {points.map((p, i) => <circle key={i} cx={xy[i].split(',')[0]} cy={xy[i].split(',')[1]} r="2" fill={p.flag === 'ok' ? '#16a34a' : '#dc2626'} />)}
    </svg>
  )
}

/** Add-on lab_integration: trend per parameter, manual entry, results pushed by the laboratory. */
export function PatientLabs({ patientId }: { patientId: number }) {
  const { data, loading, reload } = useLoad<any>(`/labs/patient/${patientId}`)
  const [open, setOpen] = useState(false)
  const [f, setF] = useState({ parameter: '', value: '', unit: '', ref_min: '', ref_max: '', taken_at: new Date().toISOString().slice(0, 10) })
  const act = useAction()
  const num = (s: string) => (s === '' ? null : Number(s))
  const save = () => act.run(async () => {
    await api(`/labs/patient/${patientId}`, { method: 'POST', json: { parameter: f.parameter, value: Number(f.value), unit: f.unit || null, ref_min: num(f.ref_min), ref_max: num(f.ref_max), taken_at: f.taken_at + 'T09:00:00' } })
    setOpen(false)
    reload()
  })
  return (
    <Card>
      <div className="flex items-center justify-between mb-4"><h3 className="text-base font-semibold text-surface-900">Analíticas</h3>
        <Button size="sm" onClick={() => setOpen(true)}><IconPlus className="w-4 h-4" />Añadir resultado</Button></div>
      {loading ? <Spinner /> : !data?.parameters?.length ? <EmptyState title="Sin analíticas" description="Añade resultados a mano o conecta tu laboratorio (Ajustes → Laboratorio)." /> : (
        <div className="divide-y divide-surface-100">
          {data.parameters.map((p: any) => (
            <div key={p.parameter} className="py-3 flex items-center gap-4 flex-wrap">
              <div className="w-40"><div className="font-medium text-surface-900">{p.parameter}</div><div className="text-xs text-surface-500">{p.latest.ref_min ?? '—'} – {p.latest.ref_max ?? '—'} {p.unit}</div></div>
              <Spark points={p.points} />
              <div className="flex items-center gap-2"><span className="text-lg font-semibold">{p.latest.value}</span><span className="text-xs text-surface-500">{p.unit}</span><Badge variant={FLAG[p.latest.flag].v}>{FLAG[p.latest.flag].t}</Badge></div>
              <div className="text-xs text-surface-500 ml-auto">{fmtDate(p.latest.taken_at)} · {p.points.length} medida(s){p.latest.source === 'lab' ? ' · laboratorio' : ''}</div>
            </div>
          ))}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Nuevo resultado">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Parámetro" placeholder="Glucosa" value={f.parameter} onChange={(e) => setF({ ...f, parameter: e.target.value })} />
          <div className="grid grid-cols-2 gap-3"><Input label="Valor" type="number" step="any" value={f.value} onChange={(e) => setF({ ...f, value: e.target.value })} /><Input label="Unidad" value={f.unit} onChange={(e) => setF({ ...f, unit: e.target.value })} /></div>
          <div className="grid grid-cols-3 gap-3"><Input label="Ref. mín." type="number" step="any" value={f.ref_min} onChange={(e) => setF({ ...f, ref_min: e.target.value })} /><Input label="Ref. máx." type="number" step="any" value={f.ref_max} onChange={(e) => setF({ ...f, ref_max: e.target.value })} /><Input label="Fecha" type="date" value={f.taken_at} onChange={(e) => setF({ ...f, taken_at: e.target.value })} /></div>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button><Button onClick={save} disabled={act.busy || !f.parameter || f.value === ''}>Guardar</Button></div>
        </div>
      </Modal>
    </Card>
  )
}

/** Add-on medical_imaging: upload and view radiographs, photos, dermatoscopy. */
export function PatientImaging({ patientId }: { patientId: number }) {
  const list = useLoad<any[]>(`/imaging/patient/${patientId}`)
  const [open, setOpen] = useState(false)
  const [file, setFile] = useState<File | null>(null)
  const [f, setF] = useState({ title: '', modality: 'Rx', notes: '' })
  const [view, setView] = useState<{ id: number; title: string; url: string } | null>(null)
  const [thumbs, setThumbs] = useState<Record<number, string>>({})
  const act = useAction()

  const fetchImg = async (id: number) => {
    const r = await fetch(`${getApiBase()}/imaging/${id}/file`, { headers: { Authorization: `Bearer ${getToken()}` } })
    return URL.createObjectURL(await r.blob())
  }
  const ensureThumb = (id: number) => { if (!thumbs[id]) fetchImg(id).then((u) => setThumbs((p) => ({ ...p, [id]: u }))) }
  const upload = () => act.run(async () => {
    const fd = new FormData()
    fd.append('file', file!); fd.append('title', f.title); fd.append('modality', f.modality); if (f.notes) fd.append('notes', f.notes)
    await api(`/imaging/patient/${patientId}`, { method: 'POST', body: fd })
    setOpen(false); setFile(null); setF({ title: '', modality: 'Rx', notes: '' }); list.reload()
  })
  const del = async (id: number) => (await confirmDialog('¿Eliminar esta imagen?')) && act.run(async () => { await api(`/imaging/${id}`, { method: 'DELETE' }); setView(null); list.reload() })

  return (
    <Card>
      <div className="flex items-center justify-between mb-4"><h3 className="text-base font-semibold text-surface-900">Imágenes</h3>
        <Button size="sm" onClick={() => setOpen(true)}><IconPlus className="w-4 h-4" />Subir imagen</Button></div>
      {act.error && !open && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {list.loading ? <Spinner /> : !(list.data || []).length ? <EmptyState title="Sin imágenes" description="Radiografías, ecografías, fotos clínicas y dermatoscopías (PNG/JPG, máx. 4 MB)." /> : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          {list.data!.map((s) => {
            ensureThumb(s.id)
            return (
              <button key={s.id} onClick={async () => setView({ id: s.id, title: s.title, url: thumbs[s.id] || (await fetchImg(s.id)) })} className="text-left border border-surface-200 rounded-lg overflow-hidden hover:shadow-md">
                <div className="h-28 bg-surface-900 flex items-center justify-center">{thumbs[s.id] ? <img src={thumbs[s.id]} alt={s.title} className="max-h-28 object-contain" /> : <Spinner />}</div>
                <div className="p-2"><div className="text-sm font-medium truncate">{s.title}</div><div className="text-xs text-surface-500">{s.modality} · {fmtDate(s.taken_at)}</div></div>
              </button>
            )
          })}
        </div>
      )}
      <Modal open={open} onClose={() => setOpen(false)} title="Subir imagen">
        <div className="space-y-4">
          {act.error && <Alert variant="error">{act.error}</Alert>}
          <Input label="Título" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} />
          <Input label="Tipo (Rx, Eco, Dermatoscopia, Foto…)" value={f.modality} onChange={(e) => setF({ ...f, modality: e.target.value })} />
          <Field label="Archivo"><input type="file" accept="image/png,image/jpeg,image/webp" onChange={(e) => setFile(e.target.files?.[0] || null)} className="text-sm" /></Field>
          <Field label="Notas"><textarea className={inputCls} rows={2} value={f.notes} onChange={(e) => setF({ ...f, notes: e.target.value })} /></Field>
          <div className="flex justify-end gap-2"><Button variant="secondary" onClick={() => setOpen(false)}>Cancelar</Button><Button onClick={upload} disabled={act.busy || !file || !f.title}>Subir</Button></div>
        </div>
      </Modal>
      <Modal open={!!view} onClose={() => setView(null)} title={view?.title || ''}>
        {view && <div className="space-y-3"><img src={view.url} alt={view.title} className="w-full rounded-lg bg-surface-900" /><div className="flex justify-end"><Button size="sm" variant="ghost" onClick={() => del(view.id)}>Eliminar</Button></div></div>}
      </Modal>
    </Card>
  )
}
