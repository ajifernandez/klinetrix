'use client'

import { useState, useMemo, useCallback } from 'react'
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
  const [formDate, setFormDate] = useState(new Date().toISOString().slice(0, 10))
  const [formAmount, setFormAmount] = useState('')
  const [formReference, setFormReference] = useState('')
  const [formNotes, setFormNotes] = useState('')

  // Batch form — checklist style
  const [batchDate, setBatchDate] = useState(new Date().toISOString().slice(0, 10))
  const [batchReference, setBatchReference] = useState('')
  const [batchFilterDate, setBatchFilterDate] = useState('')
  const [batchFilterMonth, setBatchFilterMonth] = useState('')
  const [selectedConsultations, setSelectedConsultations] = useState<Set<number>>(new Set())
  const [batchAmounts, setBatchAmounts] = useState<Record<number, string>>({})

  const collections = useLoad<any[]>(`/clinic/insurance-collections?month=${month}${insurerFilter ? `&insurer_id=${insurerFilter}` : ''}`)
  const insurers = useLoad<any[]>('/clinic/insurers')
  // Load issued insurer invoices with an outstanding balance.
  const batchQuery = batchFilterDate
    ? `/clinic/consultations/completed?date=${batchFilterDate}&exclude_collected=true`
    : batchFilterMonth
      ? `/clinic/consultations/completed?month=${batchFilterMonth}&exclude_collected=true`
      : '/clinic/consultations/completed?exclude_collected=true'
  const consultations = useLoad<any[]>(batchQuery)

  // Group consultations by date for the batch checklist
  const groupedByDate = useMemo(() => {
    const groups: Record<string, any[]> = {}
    ;(consultations.data || []).forEach((c: any) => {
      const d = c.scheduled_date || ''
      if (!groups[d]) groups[d] = []
      groups[d].push(c)
    })
    return groups
  }, [consultations.data])

  const toggleConsultation = useCallback((id: number) => {
    setSelectedConsultations(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }, [])

  const selectAllDay = useCallback((dateStr: string) => {
    const dayConsultations = groupedByDate[dateStr] || []
    const ids = dayConsultations.map(c => c.id)
    setSelectedConsultations(prev => {
      const next = new Set(prev)
      ids.forEach(id => next.add(id))
      return next
    })
  }, [groupedByDate])

  const deselectAllDay = useCallback((dateStr: string) => {
    const dayConsultations = groupedByDate[dateStr] || []
    const ids = dayConsultations.map(c => c.id)
    setSelectedConsultations(prev => {
      const next = new Set(prev)
      ids.forEach(id => next.delete(id))
      return next
    })
  }, [groupedByDate])

  const selectAllMonth = useCallback(() => {
    const allIds = (consultations.data || []).map((c: any) => c.id)
    setSelectedConsultations(prev => {
      const next = new Set(prev)
      allIds.forEach(id => next.add(id))
      return next
    })
  }, [consultations.data])

  const deselectAll = useCallback(() => {
    setSelectedConsultations(new Set())
  }, [])

  const setAmount = useCallback((id: number, amount: string) => {
    setBatchAmounts(prev => ({ ...prev, [id]: amount }))
  }, [])

  // Stats
  const totalCollected = (collections.data || []).reduce((s, c) => s + c.amount, 0)
  const byInsurer = (collections.data || []).filter(c => c.insurer_id)

  const registerSingle = () => act.run(async () => {
    await api('/clinic/insurance-collections', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        invoice_id: parseInt(formConsultation),
        consultation_id: selectedInvoice?.consultation_id,
        insurer_id: selectedInvoice?.insurer_id,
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
    const items = Array.from(selectedConsultations).map(id => {
      const invoice = (consultations.data || []).find((c: any) => c.invoice_id === id)
      return {
        invoice_id: id,
        consultation_id: invoice?.consultation_id,
        insurer_id: invoice?.insurer_id,
        amount: parseFloat(batchAmounts[id] || '0'),
        notes: null,
      }
    }).filter(i => i.consultation_id && i.amount > 0)
    if (items.length === 0) {
      setMsg('Selecciona al menos una consulta con importe')
      return
    }
    const insurerIds = new Set(items.map((item) => item.insurer_id ?? null))
    if (insurerIds.size > 1) {
      setMsg('Un lote debe corresponder a una sola aseguradora. Separa los cobros por pagador.')
      return
    }
    const insurerId = items[0].insurer_id ?? null
    await api('/clinic/insurance-collections/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        insurer_id: insurerId,
        collection_date: batchDate,
        reference: batchReference || null,
        items: items.map(({ invoice_id, consultation_id, amount, notes }) => ({ invoice_id, consultation_id, amount, notes })),
      }),
    })
    setMsg(`${items.length} cobros registrados correctamente`)
    setShowBatch(false)
    setSelectedConsultations(new Set())
    setBatchAmounts({})
    setBatchReference('')
    setBatchFilterDate('')
    setBatchFilterMonth('')
    collections.reload()
    consultations.reload()
  })

  const removeCollection = (id: number) => act.run(async () => {
    await api(`/clinic/insurance-collections/${id}`, { method: 'DELETE' })
    collections.reload()
  })

  const completedConsultations = consultations.data || []
  const selectedInvoice = completedConsultations.find((c: any) => String(c.invoice_id) === formConsultation)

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
          <StatCard label="Recibos registrados" value={collections.data.length} />
          <StatCard label="Por aseguradora" value={byInsurer.length} color="warning" />
        </div>
      )}

      <Card padding={false}>
        {collections.loading ? <Spinner /> : (
          <Table
            head={['Fecha cobro', 'Aseguradora', 'Factura', 'Consulta', 'Paciente', 'Médico', 'Fecha consulta', { label: 'Importe', right: true }, 'Ref.', { label: '', right: true }]}
            empty={<EmptyState title="Sin cobros registrados" description="Registra manualmente el dinero que pagan las aseguradoras. Puedes hacerlo uno a uno o por lote." />}>
            {(collections.data || []).map((c: any) => (
              <Tr key={c.id}>
                <Td className="font-medium">{c.collection_date ? fmtDate(c.collection_date) : '—'}</Td>
                <Td>{c.insurer_name || '—'}</Td>
                <Td>{c.invoice_number || '—'}</Td>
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
            <label className="block text-sm font-medium text-surface-700 mb-1">Factura de aseguradora *</label>
            <select className="w-full rounded-lg border border-surface-300 px-3 py-2 text-sm"
              value={formConsultation} onChange={(e) => setFormConsultation(e.target.value)}>
              <option value="">Seleccionar factura...</option>
              {completedConsultations.map((c: any) => (
                <option key={c.invoice_id} value={c.invoice_id}>
                  {c.invoice_number} — {money(c.amount_due)} pendientes — {c.patient?.full_name || 'Paciente'} — {c.scheduled_at ? fmtDate(c.scheduled_at) : ''} — Dr/a. {c.doctor?.full_name || ''}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div className="text-sm text-surface-600">{selectedInvoice ? `Aseguradora: ${selectedInvoice.insurer_name || '—'} · Pendiente: ${money(selectedInvoice.amount_due)}` : 'El cobro se asociará a la factura seleccionada.'}</div>
            <div>
              <Input label="Fecha de cobro *" type="date" value={formDate} onChange={(e) => setFormDate(e.target.value)} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <Input label={`Importe recibido (€) · pendiente ${selectedInvoice ? money(selectedInvoice.amount_due) : '—'}`} type="number" min="0.01" max={selectedInvoice?.amount_due} step="0.01" value={formAmount} onChange={(e) => setFormAmount(e.target.value)} />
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

      {/* Batch collection modal — checklist style */}
      <Modal open={showBatch} onClose={() => { setShowBatch(false); setSelectedConsultations(new Set()); setBatchAmounts({}); setBatchFilterDate(''); setBatchFilterMonth(''); }} title="Registrar cobro por lote" size="xl">
        <div className="space-y-4">
          <p className="text-sm text-surface-600">
            Selecciona facturas de una sola aseguradora y registra solo el importe realmente recibido. El importe no puede superar el saldo pendiente de cada factura.
          </p>

          {/* Common fields */}
          <div className="grid grid-cols-2 gap-4">
            <Input label="Fecha de cobro *" type="date" value={batchDate} onChange={(e) => setBatchDate(e.target.value)} />
            <Input label="Referencia del lote" value={batchReference} onChange={(e) => setBatchReference(e.target.value)} />
          </div>

          {/* Filters */}
          <div className="flex flex-col sm:flex-row gap-3 items-end">
            <div className="w-48">
              <Input label="Filtrar por día" type="date" value={batchFilterDate}
                onChange={(e) => { setBatchFilterDate(e.target.value); setBatchFilterMonth(''); consultations.reload(); }} />
            </div>
            <div className="w-48">
              <Input label="Filtrar por mes" type="month" value={batchFilterMonth}
                onChange={(e) => { setBatchFilterMonth(e.target.value); setBatchFilterDate(''); consultations.reload(); }} />
            </div>
            <div className="flex gap-2">
              <Button size="sm" variant="secondary" onClick={() => { setBatchFilterDate(''); setBatchFilterMonth(''); consultations.reload(); }}>
                Ver todas
              </Button>
            </div>
          </div>

          {/* Selection controls */}
          <div className="flex items-center gap-3">
            <span className="text-sm font-medium text-surface-700">
              {selectedConsultations.size} seleccionada{selectedConsultations.size !== 1 ? 's' : ''} de {(consultations.data || []).length} disponibles
            </span>
            <div className="flex gap-2 ml-auto">
              <Button size="sm" variant="secondary" onClick={selectAllMonth}>Seleccionar todas del filtro</Button>
              <Button size="sm" variant="secondary" onClick={deselectAll}>Deseleccionar todas</Button>
            </div>
          </div>

          {/* Checklist grouped by date */}
          {consultations.loading ? (
            <Spinner />
          ) : Object.keys(groupedByDate).length === 0 ? (
            <EmptyState title="Sin consultas pendientes" description="No hay consultas finalizadas sin cobro registrado. Si filtras por día o mes, intenta cambiar el filtro." />
          ) : (
            <div className="border border-surface-200 rounded-lg overflow-hidden max-h-96 overflow-y-auto">
              {Object.entries(groupedByDate).sort((a, b) => b[0].localeCompare(a[0])).map(([dateStr, items]) => {
                const daySelected = items.every(c => selectedConsultations.has(c.id))
                const daySome = items.some(c => selectedConsultations.has(c.id))
                return (
                  <div key={dateStr} className="border-b border-surface-200 last:border-b-0">
                    {/* Date header */}
                    <div className="flex items-center gap-2 px-3 py-2 bg-surface-50 border-b border-surface-200">
                      <input type="checkbox" checked={daySelected}
                        onChange={() => daySelected ? deselectAllDay(dateStr) : selectAllDay(dateStr)}
                        className="h-4 w-4 rounded border-surface-300 text-brand-600" />
                      <span className="text-sm font-semibold text-surface-800">
                        {dateStr ? fmtDate(dateStr) : 'Sin fecha'}
                      </span>
                      <span className="text-xs text-surface-500">({items.length} factura{items.length !== 1 ? 's' : ''})</span>
                      <div className="ml-auto flex gap-1">
                        <Button size="sm" variant="ghost" onClick={() => selectAllDay(dateStr)} className="text-xs">
                          Seleccionar día
                        </Button>
                        <Button size="sm" variant="ghost" onClick={() => deselectAllDay(dateStr)} className="text-xs text-surface-500">
                          Quitar día
                        </Button>
                      </div>
                    </div>
                    {/* Consultations */}
                    {items.map((c: any) => (
                      <div key={c.id} className={`flex items-center gap-3 px-4 py-2 ${selectedConsultations.has(c.id) ? 'bg-brand-50' : ''}`}>
                        <input type="checkbox" checked={selectedConsultations.has(c.id)}
                          onChange={() => toggleConsultation(c.id)}
                          className="h-4 w-4 rounded border-surface-300 text-brand-600" />
                        <div className="flex-1 min-w-0">
                          <span className="text-sm font-medium text-surface-800">
                            {c.invoice_number} · {c.insurer_name || 'Aseguradora'} · {c.patient?.full_name || 'Paciente'} · pendiente {money(c.amount_due)}
                          </span>
                          <span className="text-xs text-surface-500 ml-2">
                            Dr/a. {c.doctor?.full_name || ''}
                          </span>
                        </div>
                        <input type="number" step="0.01" min="0.01" max={c.amount_due}
                          className="w-24 rounded border border-surface-300 px-2 py-1 text-sm text-right"
                          value={batchAmounts[c.id] || ''}
                          onChange={(e) => setAmount(c.id, e.target.value)}
                          placeholder="Importe recibido" />
                      </div>
                    ))}
                  </div>
                )
              })}
            </div>
          )}

          {/* Footer */}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowBatch(false)}>Cancelar</Button>
            <Button onClick={registerBatch} disabled={act.busy || selectedConsultations.size === 0}>
              {act.busy ? 'Guardando...' : `Registrar ${selectedConsultations.size} cobros`}
            </Button>
          </div>
        </div>
      </Modal>
    </SidebarLayout>
  )
}
