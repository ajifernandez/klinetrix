'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Button, Card, EmptyState, Input, Spinner, StatCard, Table, Td, Tr } from '@/components/ui/components'
import { openFile, money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'

export default function SettlementsPage() {
  const [month, setMonth] = useState(new Date().toISOString().slice(0, 7))
  const { data, loading } = useLoad<any>(`/clinic/settlements?month=${month}`)

  return (
    <SidebarLayout title="Liquidaciones a profesionales" subtitle="Lo cobrado por cada médico × su porcentaje pactado"
      rightActions={<div className="flex gap-2"><Link href="/admin/self-invoices"><Button size="sm">Autofacturas</Button></Link><Button size="sm" variant="secondary" onClick={() => openFile(`/clinic/settlements/export/csv?month=${month}`, `liquidaciones_${month}.csv`)}>Exportar CSV</Button></div>}>
      <div className="flex items-end gap-4 mb-6">
        <div className="w-48"><Input label="Mes" type="month" value={month} onChange={(e) => setMonth(e.target.value)} /></div>
      </div>
      {data && (
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
          <StatCard label="Cobrado en el mes" value={money(data.totals.collected)} />
          <StatCard label="A liquidar a profesionales" value={money(data.totals.doctor_share)} color="warning" />
          <StatCard label="Margen de la clínica" value={money(data.totals.clinic_share)} color="success" />
        </div>
      )}
      <Card padding={false}>
        {loading ? <Spinner /> : (
          <Table
            head={[
              'Profesional', 'Especialidad',
              { label: 'Consultas', right: true },
              { label: 'Pagos directos', right: true },
              { label: 'Aseguradoras', right: true },
              { label: 'Cobrado total', right: true },
              { label: '% comisión', right: true },
              { label: 'A liquidar', right: true },
              { label: 'Clínica', right: true },
              { label: 'Pendiente', right: true },
            ]}
            empty={<EmptyState title="Sin profesionales" description="Marca a tus médicos como profesionales en Equipo y fija su porcentaje." />}>
            {(data?.rows || []).map((r: any) => (
              <Tr key={r.doctor_id}>
                <Td className="font-medium text-surface-900">{r.doctor_name}</Td>
                <Td>{r.specialty || '—'}</Td>
                <Td right title={`${r.consultations_payments || 0} pagos + ${r.consultations_insurance || 0} aseguradoras`}>{r.consultations}</Td>
                <Td right className="text-surface-600">{money(r.collected_payments || 0)}</Td>
                <Td right className="text-brand-600">{money(r.collected_insurance || 0)}</Td>
                <Td right className="font-semibold">{money(r.collected)}</Td>
                <Td right>{r.commission_pct}%</Td>
                <Td right className="font-semibold text-brand-700">{money(r.doctor_share)}</Td>
                <Td right>{money(r.clinic_share)}</Td>
                <Td right className="text-warning-700" title={`Pagos: ${money(r.pending_payments || 0)} · Aseguradoras: ${money(r.pending_insurer || 0)}`}>{money(r.pending_collection)}</Td>
              </Tr>
            ))}
          </Table>
        )}
      </Card>
      <p className="text-xs text-surface-500 mt-3">
        Solo cuenta lo efectivamente cobrado: pagos directos (tarjeta/efectivo) y cobros de aseguradoras registrados en{" "}
        <a href="/admin/insurance-collections" className="text-brand-600 underline">Cobros de aseguradoras</a>.
        El porcentaje de cada profesional se edita en Equipo.
      </p>
    </SidebarLayout>
  )
}
