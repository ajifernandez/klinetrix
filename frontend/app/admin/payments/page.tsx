'use client'

import { useMemo, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Card, EmptyState, Input, Select, Spinner, StatCard, StatusBadge, Table, Td, Tr } from '@/components/ui/components'
import { IconCheck, IconClock, IconDollarSign } from '@/components/ui/icons'
import { fmtDateTime, money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'

const METHOD: Record<string, string> = { card: 'Tarjeta', cash: 'Efectivo', transfer: 'Transferencia', insurance: 'Aseguradora' }

export default function AdminPaymentsPage() {
  const { data, loading } = useLoad<any[]>('/clinic/payments')
  const [q, setQ] = useState('')
  const [status, setStatus] = useState('')

  const rows = useMemo(
    () => (data || []).filter((p) => (!status || p.status === status) &&
      `${p.patient_name} ${p.doctor_name} ${p.specialty} ${p.payment_reference}`.toLowerCase().includes(q.toLowerCase())),
    [data, q, status],
  )
  const sum = (st: string[]) => rows.filter((p) => st.includes(p.status)).reduce((t, p) => t + p.amount, 0)

  return (
    <SidebarLayout title="Cobros" subtitle="Pagos de pacientes registrados contra factura; las aseguradoras tienen un registro separado">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="Cobrado" value={money(sum(['completed']))} color="success" icon={<IconCheck className="w-5 h-5" />} />
        <StatCard label="Pendiente" value={money(sum(['pending', 'processing']))} color="warning" icon={<IconClock className="w-5 h-5" />} />
        <StatCard label="Transacciones" value={rows.length} icon={<IconDollarSign className="w-5 h-5" />} />
      </div>
      <div className="flex flex-wrap gap-3 mb-4">
        <div className="flex-1 min-w-[220px]"><Input placeholder="Buscar paciente, médico o especialidad…" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div className="w-48"><Select value={status} onChange={(e) => setStatus(e.target.value)} options={[{ value: '', label: 'Todos los estados' }, { value: 'completed', label: 'Completados' }, { value: 'pending', label: 'Pendientes' }, { value: 'failed', label: 'Fallidos' }]} /></div>
      </div>
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table head={['Paciente', 'Médico', 'Especialidad', 'Fecha', 'Método', 'Referencia', { label: 'Importe', right: true }, { label: 'Estado', center: true }]}
            empty={<EmptyState title="Sin cobros" description="Aún no hay pagos registrados." />}>
            {rows.map((p) => (
              <Tr key={p.id}>
                <Td className="font-medium text-surface-900">{p.patient_name || '—'}</Td>
                <Td>{p.doctor_name || '—'}</Td>
                <Td>{p.specialty || '—'}</Td>
                <Td>{fmtDateTime(p.completed_at || p.created_at)}</Td>
                <Td>{METHOD[p.method] || p.method || '—'}</Td>
                <Td className="max-w-[160px] truncate">{p.payment_reference || '—'}</Td>
                <Td right className="font-medium">{money(p.amount, p.currency)}</Td>
                <Td center><StatusBadge status={p.status} /></Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
    </SidebarLayout>
  )
}
