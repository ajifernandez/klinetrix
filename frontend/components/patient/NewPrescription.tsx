'use client'

import { useState } from 'react'
import { Alert, Button, Field, Input, Modal, Select, inputCls } from '@/components/ui/components'
import { api } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

type Item = { medication_name: string; dosage: string; frequency: string; duration: string; route: string; instructions: string }
const BLANK: Item = { medication_name: '', dosage: '', frequency: '', duration: '', route: 'oral', instructions: '' }

export function NewPrescription({ patientId, onClose, onDone }: { patientId?: number; onClose: () => void; onDone: () => void }) {
  const patients = useLoad<any[]>(patientId ? null : '/doctor/patients')
  const [pid, setPid] = useState(patientId ? String(patientId) : '')
  const [diagnosis, setDiagnosis] = useState('')
  const [notes, setNotes] = useState('')
  const [items, setItems] = useState<Item[]>([{ ...BLANK }])
  const act = useAction()
  const set = (i: number, patch: Partial<Item>) => setItems(items.map((it, k) => (k === i ? { ...it, ...patch } : it)))

  const submit = () => act.run(async () => {
    await api('/prescriptions', { method: 'POST', json: { patient_id: Number(pid), diagnosis, notes, items: items.filter((i) => i.medication_name) } })
    onDone()
  })

  return (
    <Modal open onClose={onClose} title="Nueva receta">
      <div className="space-y-4">
        {act.error && <Alert variant="error">{act.error}</Alert>}
        {!patientId && <Select label="Paciente" value={pid} onChange={(e) => setPid(e.target.value)} options={[{ value: '', label: 'Selecciona…' }, ...(patients.data || []).map((p) => ({ value: String(p.id), label: p.full_name || p.email }))]} />}
        <Input label="Diagnóstico" value={diagnosis} onChange={(e) => setDiagnosis(e.target.value)} />
        {items.map((it, i) => (
          <div key={i} className="border border-surface-200 rounded-lg p-3 space-y-2">
            <Input label="Medicamento" value={it.medication_name} onChange={(e) => set(i, { medication_name: e.target.value })} />
            <div className="grid grid-cols-3 gap-2">
              <Input label="Dosis" placeholder="500 mg" value={it.dosage} onChange={(e) => set(i, { dosage: e.target.value })} />
              <Input label="Pauta" placeholder="cada 8 h" value={it.frequency} onChange={(e) => set(i, { frequency: e.target.value })} />
              <Input label="Duración" placeholder="7 días" value={it.duration} onChange={(e) => set(i, { duration: e.target.value })} />
            </div>
          </div>
        ))}
        <Button variant="ghost" size="sm" onClick={() => setItems([...items, { ...BLANK }])}>+ Añadir medicamento</Button>
        <Field label="Indicaciones"><textarea className={inputCls} rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} /></Field>
        <div className="flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancelar</Button>
          <Button onClick={submit} disabled={act.busy || !pid || !items.some((i) => i.medication_name && i.dosage && i.frequency)}>Emitir receta</Button></div>
      </div>
    </Modal>
  )
}
