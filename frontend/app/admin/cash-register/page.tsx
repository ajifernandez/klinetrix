'use client'

import { useEffect, useState } from 'react'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card, EmptyState, Input, Spinner, StatCard, Table, Td, Tr } from '@/components/ui/components'
import { api, fmtDate, money } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

const localToday = () => {
  const date = new Date()
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset())
  return date.toISOString().slice(0, 10)
}

export default function CashRegisterPage() {
  const { session } = useSession()
  const [businessDate, setBusinessDate] = useState(localToday())
  const [openingBalance, setOpeningBalance] = useState('0')
  const [withdrawals, setWithdrawals] = useState('0')
  const [countedBalance, setCountedBalance] = useState('')
  const [notes, setNotes] = useState('')
  const data = useLoad<any>(`/clinic/cash-register?business_date=${businessDate}`)
  const action = useAction()
  const canClose = can(session, 'billing.manage')

  useEffect(() => {
    if (!data.data || data.data.close) return
    const previousClose = (data.data.recent_closes || []).find((row: any) => row.business_date < businessDate)
    setOpeningBalance(String(previousClose?.counted_balance ?? 0))
  }, [businessDate, data.data])

  const closeRegister = () => action.run(async () => {
    await api('/clinic/cash-register/close', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        business_date: businessDate,
        opening_balance: Number(openingBalance),
        withdrawals: Number(withdrawals),
        counted_balance: Number(countedBalance),
        notes: notes || null,
      }),
    })
    data.reload()
  })

  const close = data.data?.close
  const difference = Number(close?.difference || 0)

  return (
    <SidebarLayout title="Caja diaria" subtitle="Efectivo recibido, saldo esperado y cierre contado">
      {action.error && <Alert variant="error" className="mb-4">{action.error}</Alert>}
      <div className="flex flex-col sm:flex-row gap-4 mb-6">
        <div className="w-48"><Input label="Día de caja" type="date" value={businessDate} onChange={(e) => setBusinessDate(e.target.value)} /></div>
      </div>
      {data.loading || !data.data ? <Spinner /> : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
            <StatCard label="Efectivo registrado" value={money(data.data.cash_received)} color="success" />
            <StatCard label="Saldo esperado" value={close ? money(close.expected_balance) : 'Pendiente de cierre'} />
            <StatCard label="Diferencia" value={close ? money(close.difference) : '—'} color={close && difference !== 0 ? 'warning' : 'brand'} />
          </div>

          {close ? (
            <Card className="mb-6">
              <h2 className="font-semibold text-surface-900 mb-3">Caja cerrada · {fmtDate(close.business_date)}</h2>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                <div><div className="text-surface-500">Fondo inicial</div><div className="font-medium">{money(close.opening_balance)}</div></div>
                <div><div className="text-surface-500">Entradas en efectivo</div><div className="font-medium">{money(close.cash_received)}</div></div>
                <div><div className="text-surface-500">Retiradas</div><div className="font-medium">{money(close.withdrawals)}</div></div>
                <div><div className="text-surface-500">Recuento físico</div><div className="font-medium">{money(close.counted_balance)}</div></div>
              </div>
              {close.notes && <p className="text-sm text-surface-600 mt-3">{close.notes}</p>}
              {difference !== 0 && <Alert variant="warning" className="mt-4">El recuento difiere del saldo esperado en {money(difference)}.</Alert>}
            </Card>
          ) : canClose ? (
            <Card className="mb-6">
              <h2 className="font-semibold text-surface-900 mb-1">Cerrar caja</h2>
              <p className="text-sm text-surface-500 mb-4">El cierre queda guardado como registro histórico y no se puede modificar.</p>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                <Input label="Fondo inicial (€)" type="number" min="0" step="0.01" value={openingBalance} onChange={(e) => setOpeningBalance(e.target.value)} />
                <Input label="Retiradas de efectivo (€)" type="number" min="0" step="0.01" value={withdrawals} onChange={(e) => setWithdrawals(e.target.value)} />
                <Input label="Efectivo contado (€)" type="number" min="0" step="0.01" value={countedBalance} onChange={(e) => setCountedBalance(e.target.value)} />
              </div>
              <div className="mt-4"><Input label="Notas" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Incidencias o explicación de diferencias" /></div>
              <div className="mt-4 flex justify-end">
                <Button onClick={closeRegister} disabled={action.busy || countedBalance === ''}>{action.busy ? 'Guardando…' : 'Guardar cierre de caja'}</Button>
              </div>
            </Card>
          ) : null}

          <Card padding={false}>
            <div className="px-5 py-4 border-b border-surface-200"><h2 className="font-semibold text-surface-900">Cierres recientes</h2></div>
            <Table head={['Fecha', { label: 'Esperado', right: true }, { label: 'Contado', right: true }, { label: 'Diferencia', right: true }, 'Notas']}
              empty={<EmptyState title="Sin cierres" description="Los cierres diarios aparecerán aquí." />}>
              {(data.data.recent_closes || []).map((row: any) => (
                <Tr key={row.id}>
                  <Td>{fmtDate(row.business_date)}</Td>
                  <Td right>{money(row.expected_balance)}</Td>
                  <Td right>{money(row.counted_balance)}</Td>
                  <Td right className={Number(row.difference) === 0 ? 'text-success-700' : 'text-warning-700'}>{money(row.difference)}</Td>
                  <Td className="max-w-xs truncate">{row.notes || '—'}</Td>
                </Tr>
              ))}
            </Table>
          </Card>
          <p className="text-xs text-surface-500 mt-3">El saldo esperado suma el fondo inicial y los pagos en efectivo registrados, y resta las retiradas declaradas. Las tarjetas y los importes de aseguradoras no forman parte de la caja física.</p>
        </>
      )}
    </SidebarLayout>
  )
}