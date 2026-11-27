'use client'

import { useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Spinner, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconPlus } from '@/components/ui/icons'
import { api, fmtDate, openFile } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { NewPrescription } from '@/components/patient/NewPrescription'
import { can, useSession } from '@/lib/session'
import { confirmDialog } from '@/components/ui/confirm'

export default function PrescriptionsPage() {
  const { session } = useSession()
  const list = useLoad<any[]>('/prescriptions?limit=300')
  const [modal, setModal] = useState(false)
  const [q, setQ] = useState('')
  const act = useAction()
  const rows = (list.data || []).filter((p) => `${p.patient_name} ${p.items.map((i: any) => i.medication_name).join(' ')}`.toLowerCase().includes(q.toLowerCase()))

  const cancel = async (p: any) => (await confirmDialog('¿Anular esta receta?')) && act.run(async () => { await api(`/prescriptions/${p.id}/cancel`, { method: 'POST' }); list.reload() })

  return (
    <SidebarLayout title="Recetas" subtitle={session?.role === 'specialist' ? 'Tus recetas electrónicas' : 'Recetas de la clínica'}
      rightActions={can(session, 'clinical.write') && <Button size="sm" onClick={() => setModal(true)}><IconPlus className="w-4 h-4" />Nueva receta</Button>}>
      {act.error && <Alert variant="error" className="mb-4">{act.error}</Alert>}
      <div className="max-w-md mb-4"><Input placeholder="Buscar paciente o medicamento…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
      <Card padding={false}>
        {list.loading ? <Spinner /> : (
          <Table head={['Fecha', 'Paciente', 'Medicamentos', 'Médico', { label: 'Estado', center: true }, '']}
            empty={<EmptyState title="Sin recetas" description="Crea la primera receta desde aquí o desde la historia del paciente." />}>
            {rows.map((p) => (
              <Tr key={p.id}>
                <Td className="whitespace-nowrap">{fmtDate(p.prescription_date)}</Td>
                <Td className="font-medium text-surface-900">{p.patient_name}<div className="text-xs font-normal text-surface-500">{p.diagnosis}</div></Td>
                <Td>{p.items.map((i: any) => `${i.medication_name} ${i.dosage}`).join(', ')}</Td>
                <Td>{p.doctor_name}</Td>
                <Td center><StatusBadge status={p.status === 'active' ? 'confirmed' : 'cancelled'} /></Td>
                <Td right><div className="flex gap-2 justify-end"><Button size="sm" variant="secondary" onClick={() => openFile(`/prescriptions/${p.id}/pdf`)}>PDF</Button>{p.status === 'active' && can(session, 'clinical.write') && <Button size="sm" variant="ghost" onClick={() => cancel(p)}>Anular</Button>}</div></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      {modal && <NewPrescription onClose={() => setModal(false)} onDone={() => { setModal(false); list.reload() }} />}
    </SidebarLayout>
  )
}
