'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Modal, Select, Spinner, StatCard, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

export default function InsuranceCollectionsPage() {
  const { session } = useSession()
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const [insurerFilter, setInsurerFilter] = useState('')
  const [showRegister, setShowRegister] = useState(false)
  const [showBatch, setShowBatch] = useState(false)
  const [msg, setMsg] = useState('')
  const act = useAction()

  // Single collection form
  const [formConsultation, setFormConsultation] = useState('')
  const [formInsurer, setFormInsurer] = useState('')
  const [formDate, setFormDate] = useState(new Date().toISOString().slice(0, 10))
  const [formAmount, setFormAmount] = useState('')
  const [formReference, setFormReference] = useState('')
  const [formNotes, setFormNotes] = useState('')

  // Batch form
  const [batchInsurer, setBatchInsurer] = useState('')
  const [batchDate, setBatchDate] = useState(new Date().toISOString().slice(0, 10))
  const [batchReference, setBatchReference] = useState('')
  const [batchItems, setBatchItems] = useState<{ consultation_id: string; amount: string; notes: string }[]>([])

  const collections = useLoad<any[]>(`/clinic/insurance-collections?month=${month}${insurerFilter ? `&insurer_id=${insurerFilter}` : ''}`)
  const insurers = useLoad<any[]>('/clinic/insurers')
  const consultations = useLoad<any[]>('/clinic/consultations/completed')

  // Stats
  const totalCollected = (collections.data || []).reduce((s, c) => s + c.amount, 0)
  const byInsurer = (collections.data || []).filter(c => c.insurer_id)

  const registerSingle = () => act.run(async () => {
    await api('/clinic/insurance-collections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        consultation_id: parseInt(formConsultation),
        insurer_id: formInsurer ? parseInt(formInsurer) : null,
        collection_date: formDate,
        amount: parseFloat(formAmount),
        reference: formReference || null,
        notes: formNotes || null,
      }),
    })
    setMsg('Cobro registrado correctamente')
    setShowRegister(false)
    setFormConsultation('')
    setFormAmount('')
    setFormReference('')
    setFormNotes('')
    collections.reload()
  })

  const registerBatch = () => act.run(async () => {
    const items = batchItems.filter(i => i.consultation_id && i.amount)
    await api('/clinic/insurance-collections/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        insurer_id: batchInsurer ? parseInt(batchInsurer) : null,
        collection_date: batchDate,
        reference: batchReference || null,
        items: items.map(i => ({
          consultation_id: parseInt(i.consultation_id),
          amount: parseFloat(i.amount),
          notes: i.notes || null,
        })),
      }),
    })
    setMsg(`${items.length} cobros registrados correctamente`)
    setShowBatch(false)
    setBatchItems([])
    setBatchReference('')
    collections.reload()
  })

  const removeCollection = (id: number) => act.run(async () => {
    await api(`/clinic/insurance-collections/${id}`, { method: 'DELETE' })
    collections.reload()
  })

  const completedConsultations = consultations.data || []

  return (
    <SidebarLayout title="Cobros de aseguradoras" subtitle="Registra el dinero que pagan las aseguradoras por día, incluso meses después de la consulta"
      rightActions={can(session, 'settlements.view') && (
        <div className="flex gap-2">
          <Button size="sm" variant="secondary" onClick={() => setShowBatch(true)}>Registro por lote</Button>
          <Button size="sm" onClick={() => setShowRegister(true)}>Registrar cobro</Button>
        </div>
      )}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      {msg && <Alert variant="success" className="mb-4">{msg}</Alert>}

      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="w-48"><Input label="Mes de cobro" type="month" value={month} onChange={(e) => { setMonth(e.target.value); setMsg('') }} /></div>
        {insurers.data && (
          <div className="w-64">
            <Select label="Aseguradora" value={insurerFilter}
              onChange={(e) => { setInsurerFilter(e.target.value); setMsg('') }}
              options={[
                { value: '', label: 'Todas las aseguradoras' },
                ...(insurers.data || []).map((i) => ({ value: String(i.id), label: i.name })),
              ]} />
          </div>
        )}
      </div>

      {collections.data && collections.data.length > 0 && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
          <StatCard label="Total cobrado en el mes" value={money(totalCollected)} color="success" />
          <StatCard label="Consultas cobradas" value={collections.data.length} />
          <StatCard label="Por aseguradora" value={byInsurer.length} color="warning" />
        </div>
      )}

      <Card padding={false}>
        {collections.loading ? <Spinner /> : (
          <Table
            head={['Fecha cobro', 'Aseguradora', 'Consulta', 'Paciente', 'Médico', 'Fecha consulta', { label: 'Importe', right: true }, 'Ref.', { label: '', right: true }]}
            empty={<EmptyState title="Sin cobros registrados" description="Registra manualmente el dinero que pagan las aseguradoras. Puedes hacerlo uno a uno o por lote." />}>
            {(collections.data || []).map((c: any) => (
              <Tr key={c.id}>
                <Td className="font-medium">{c.collection_date ? fmtDate(c.collection_date) : '—'}</Td>
                <Td>{c.insurer_name || '—'}</Td>
                <Td>#{c.consultation_id}</Td>
                <Td>{c.patient_name || '—'}</Td>
                <Td>{c.doctor_name || '—'}</Td>
                <Td>{c.consultation_date ? fmtDate(c.consultation_date) : '—'}</Td>
                <Td right className="font-semibold text-success-700">{money(c.amount)}</Td>
                <Td className="max-w-[120px] truncate">{c.reference || '—'}</Td>
                <Td right>
                  <Button size="sm" variant="ghost" onClick={() => removeCollection(c.id)} className="text-danger-600 hover:text-danger-700">Eliminar</Button>
                </Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>

      <p className="text-xs text-surface-500 mt-3">
        Las aseguradoras pagan por días, a veces semanas o meses después de la consulta. Registra aquí el dinero recibido para que las liquidaciones a profesionales reflejen lo cobrado de verdad.
      </p>

      {/* Single collection modal */}
      <Modal open={showRegister} onClose={() => setShowRegister(false)} title="Registrar cobro de aseguradora" size="lg">
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">Consulta *</label>
            <select className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
              value={formConsultation} onChange={(e) => setFormConsultation(e.target.value)}>
              <option value="">Seleccionar consulta...</option>
              {completedConsultations.map((c: any) => (
                <option key={c.id} value={c.id}>
                  #{c.id} — {c.patient?.full_name || 'Paciente'} — {c.scheduled_at ? fmtDate(c.scheduled_at) : ''} — Dr/a. {c.doctor?.full_name || ''}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">Aseguradora</label>
              <select className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                value={formInsurer} onChange={(e) => setFormInsurer(e.target.value)}>
                <option value="">Sin aseguradora</option>
                {(insurers.data || []).map((i: any) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </div>
            <div>
              <Input label="Fecha de cobro *" type="date" value={formDate} onChange={(e) => setFormDate(e.target.value)} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Input label="Importe cobrado (€) *" type="number" step="0.01" value={formAmount} onChange={(e) => setFormAmount(e.target.value)} />
            <Input label="Referencia del pago" value={formReference} onChange={(e) => setFormReference(e.target.value)} placeholder="Nº lote, referencia..." />
          </div>
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">Notas</label>
            <textarea className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm" rows={2}
              value={formNotes} onChange={(e) => setFormNotes(e.target.value)} placeholder="Notas sobre este cobro..." />
          </div>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowRegister(false)}>Cancelar</Button>
            <Button onClick={registerSingle} disabled={act.busy || !formConsultation || !formAmount}>
              {act.busy ? 'Guardando...' : 'Registrar cobro'}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Batch collection modal */}
      <Modal open={showBatch} onClose={() => setShowBatch(false)} title="Registrar cobro por lote" size="xl">
        <div className="space-y-4">
          <p className="text-sm text-surface-600">
            Registra varios cobros a la vez. Útil cuando la aseguradora envía un pago por lote con varias consultas.
          </p>
          <div className="grid grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">Aseguradora</label>
              <select className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
                value={batchInsurer} onChange={(e) => setBatchInsurer(e.target.value)}>
                <option value="">Sin aseguradora</option>
                {(insurers.data || []).map((i: any) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </div>
            <Input label="Fecha de cobro *" type="date" value={batchDate} onChange={(e) => setBatchDate(e.target.value)} />
            <Input label="Referencia del lote" value={batchReference} onChange={(e) => setBatchReference(e.target.value)} />
          </div>

          <div className="border border-surface-200 rounded-lg overflow-hidden">
            <table className="w-full text-sm">
              <thead>
                <tr className="bg-surface-100">
                  <th className="text-left px-3 py-2">Consulta</th>
                  <th className="text-right px-3 py-2 w-32">Importe</th>
                  <th className="text-left px-3 py-2 w-48">Notas</th>
                  <th className="px-3 py-2 w-10"></th>
                </tr>
              </thead>
              <tbody>
                {batchItems.map((item, idx) => (
                  <tr key={idx} className="border-t border-surface-200">
                    <td className="px-3 py-2">
                      <select className="w-full rounded border border-surface-300 px-2 py-1 text-sm"
                        value={item.consultation_id} onChange={(e) => {
                          const updated = [...batchItems]
                          updated[idx] = { ...updated[idx], consultation_id: e.target.value }
                          setBatchItems(updated)
                        }}>
                        <option value="">Seleccionar...</option>
                        {completedConsultations.map((c: any) => (
                          <option key={c.id} value={c.id}>
                            #{c.id} — {c.patient?.full_name || ''} — {c.scheduled_at ? fmtDate(c.scheduled_at) : ''}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-3 py-2">
                      <input type="number" step="0.01" className="w-full rounded border border-surface-300 px-2 py-1 text-sm text-right"
                        value={item.amount} onChange={(e) => {
                          const updated = [...batchItems]
                          updated[idx] = { ...updated[idx], amount: e.target.value }
                          setBatchItems(updated)
                        }} placeholder="0.00" />
                    </td>
                    <td className="px-3 py-2">
                      <input type="text" className="w-full rounded border border-surface-300 px-2 py-1 text-sm"
                        value={item.notes} onChange={(e) => {
                          const updated = [...batchItems]
                          updated[idx] = { ...updated[idx], notes: e.target.value }
                          setBatchItems(updated)
                        }} placeholder="Notas..." />
                    </td>
                    <td className="px-3 py-2 text-center">
                      <button onClick={() => {
                        const updated = batchItems.filter((_, i) => i !== idx)
                        setBatchItems(updated)
                      }} className="text-danger-600 hover:text-danger-700 text-sm">✕</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <Button size="sm" variant="secondary" onClick={() => setBatchItems([...batchItems, { consultation_id: '', amount: '', notes: '' }])}>
            + Añadir consulta
          </Button>

          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowBatch(false)}>Cancelar</Button>
            <Button onClick={registerBatch} disabled={act.busy || batchItems.length === 0}>
              {act.busy ? 'Guardando...' : `Registrar ${batchItems.filter(i => i.consultation_id && i.amount).length} cobros`}
            </Button>
          </div>
        </div>
      </Modal>
    </SidebarLayout>
  )
}
