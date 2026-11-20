'use client'

import { useState } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Spinner, StatusBadge } from '@/components/ui/components'
import { IconAlertTriangle, IconPlus } from '@/components/ui/icons'
import { api, fmtDate, fmtDateTime, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { NewPrescription } from './NewPrescription'

/** First thing the doctor sees: allergies, current medication, recent visits, insurance, active prescriptions. */
export function SummaryAlerts({ patientId }: { patientId: number }) {
  const { data: s, loading } = useLoad<any>(`/doctor/patients/${patientId}/summary`)
  if (loading) return <Spinner />
  if (!s) return null
  const noAllergy = !s.allergies || /sin alergias|ninguna|no conocidas/i.test(s.allergies)
  return (
    <div className="space-y-4 mb-6">
      <div className={`flex items-start gap-3 rounded-xl border px-4 py-3 ${noAllergy ? 'bg-success-50 border-success-200' : 'bg-danger-50 border-danger-200'}`}>
        <IconAlertTriangle className={`w-5 h-5 mt-0.5 ${noAllergy ? 'text-success-600' : 'text-danger-600'}`} />
        <div className="text-sm">
          <div className={`font-semibold ${noAllergy ? 'text-success-800' : 'text-danger-800'}`}>Alergias</div>
          <div className={noAllergy ? 'text-success-700' : 'text-danger-700'}>{s.allergies || 'Sin alergias registradas'}</div>
        </div>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Medicación actual</h3><p className="text-sm text-surface-600 whitespace-pre-wrap">{s.medications || 'Ninguna registrada'}</p></Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Seguro</h3>
          {s.insurances.length ? s.insurances.map((i: any) => <div key={i.id} className="text-sm text-surface-600">{i.provider_name} · {i.coverage_percentage}%</div>) : <p className="text-sm text-surface-500">Paciente privado</p>}</Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Recetas activas</h3>
          {s.active_prescriptions.length ? s.active_prescriptions.map((p: any) => <div key={p.id} className="text-sm text-surface-600">{fmtDate(p.date)}: {p.items.join(', ')}</div>) : <p className="text-sm text-surface-500">Ninguna</p>}</Card>
        <Card><h3 className="text-sm font-semibold text-surface-900 mb-2">Últimas visitas</h3>
          {s.recent_visits.length ? s.recent_visits.map((v: any) => <div key={v.id} className="text-sm text-surface-600 flex justify-between gap-2"><span>{fmtDateTime(v.scheduled_at)}</span><StatusBadge status={v.status} /></div>) : <p className="text-sm text-surface-500">Sin visitas</p>}</Card>
      </div>
      {!s.consents.includes('data_processing') && <Alert variant="warning">Este paciente no tiene registrado el consentimiento de tratamiento de datos (RGPD). Regístralo en la pestaña “Seguro y consentimientos”.</Alert>}
    </div>
  )
}

export function PatientPrescriptions({ patientId }: { patientId: number }) {
  const list = useLoad<any[]>(`/prescriptions/patient/${patientId}`)
  const [modal, setModal] = useState(false)
  const act = useAction()
  const cancel = (id: number) => confirm('¿Anular esta receta?') && act.run(async () => { await api(`/prescriptions/${id}/cancel`, { method: 'POST' }); list.reload() })
  return (
    <Card>
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-base font-semibold text-surface-900">Recetas</h3>
        <Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva receta</Button>
      </div>
      {act.error && <Alert variant="error" className="mb-3">{act.error}</Alert>}
      {list.loading ? <Spinner /> : (list.data || []).length === 0 ? <EmptyState title="Sin recetas" description="Las recetas emitidas a este paciente aparecerán aquí." /> : (
        <ul className="space-y-3">
          {list.data!.map((p) => (
            <li key={p.id} className="border border-surface-200 rounded-lg p-4">
              <div className="flex items-center justify-between">
                <div className="text-sm font-medium text-surface-800">{fmtDate(p.prescription_date)} · {p.doctor_name} {p.status === 'cancelled' && <Badge variant="neutral">Anulada</Badge>}</div>
                <div className="flex gap-2"><Button size="sm" variant="secondary" onClick={() => openFile(`/prescriptions/${p.id}/pdf`)}>PDF</Button>{p.status === 'active' && <Button size="sm" variant="ghost" onClick={() => cancel(p.id)}>Anular</Button>}</div>
              </div>
              {p.diagnosis && <div className="text-xs text-surface-500 mt-1">{p.diagnosis}</div>}
              <ul className="mt-2 text-sm text-surface-600 list-disc pl-5">{p.items.map((i: any, k: number) => <li key={k}>{i.medication_name} {i.dosage} — {i.frequency}{i.duration && ` (${i.duration})`}</li>)}</ul>
            </li>
          ))}
        </ul>
      )}
      {modal && <NewPrescription patientId={patientId} onClose={() => setModal(false)} onDone={() => { setModal(false); list.reload() }} />}
    </Card>
  )
}
