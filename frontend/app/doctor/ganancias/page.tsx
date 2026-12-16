'use client'

import SidebarLayout from '@/components/ui/layout'
import { useCallback, useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getToken } from '@/lib/api'
import { getIntlLocale } from '@/lib/locale'
import { useI18n } from '@/lib/i18n'

type PatientRevenue = {
  patient_id: number
  patient_name: string
  consultation_count: number
  total_amount: number
}

type MonthlyRevenue = {
  month: string
  consultation_count: number
  total_amount: number
}

type FinancialSummary = {
  total_revenue: number
  pending_revenue: number
  completed_consultations: number
  pending_consultations: number
  patient_revenue: PatientRevenue[]
  monthly_revenue: MonthlyRevenue[]
}

function formatCurrency(amount: number) {
  return new Intl.NumberFormat(getIntlLocale(), {
    style: 'currency',
    currency: 'EUR',
  }).format(amount)
}

function formatDate(iso: string) {
  const parts = iso.split('-')
  if (parts.length === 2) {
    const date = new Date(`${iso}-01T00:00:00`)
    return date.toLocaleDateString(getIntlLocale(), { month: 'short', year: 'numeric' })
  }
  return iso
}

export default function GainsPage() {
  useI18n()
  const router = useRouter()
  const [summary, setSummary] = useState<FinancialSummary | null>(null)
  const [loading, setLoading] = useState(true)
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const fetchSummary = useCallback(async () => {
    setLoading(true)
    const token = getToken()
    if (!token) return

    let url = '/api/v1/financial/summary'
    const params = new URLSearchParams()
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    if (params.toString()) url += '?' + params.toString()

    try {
      const res = await fetch(url, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setSummary(data)
      }
    } catch (e) {
      console.error('Failed to fetch financial summary', e)
    } finally {
      setLoading(false)
    }
  }, [startDate, endDate])

  useEffect(() => {
    const token = getToken()
    if (!token) {
      router.push('/login')
      return
    }
    void fetchSummary()
  }, [fetchSummary, router])

  function handleExportCSV() {
    const token = getToken()
    if (!token) return

    let url = '/api/v1/financial/export/csv'
    const params = new URLSearchParams()
    if (startDate) params.set('start_date', startDate)
    if (endDate) params.set('end_date', endDate)
    if (params.toString()) url += '?' + params.toString()

    window.open(url + '&token=' + token, '_blank')
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-surface-50 flex items-center justify-center">
        <div className="text-surface-500">Cargando resumen de ganancias...</div>
      </div>
    )
  }

  return (
    <SidebarLayout title="Mis ganancias" subtitle="Vista financiera de tus consultas y cobros">
      <div>
        {/* Filters */}
        <div className="bg-white rounded-lg shadow p-4 mb-6">
          <div className="flex flex-wrap items-end gap-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">
                Desde
              </label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="border border-surface-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">
                Hasta
              </label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="border border-surface-300 rounded-md px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
            <button
              onClick={handleExportCSV}
              className="bg-success-600 text-white px-4 py-2 rounded-md text-sm hover:bg-success-700 transition-colors"
            >
              Exportar CSV
            </button>
          </div>
        </div>

        {/* Summary Cards */}
        {summary && (
          <>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
              <div className="bg-white rounded-lg shadow p-6">
                <p className="text-sm text-surface-500">Ingresos totales</p>
                <p className="text-2xl font-bold text-success-600 mt-1">
                  {formatCurrency(summary.total_revenue)}
                </p>
              </div>
              <div className="bg-white rounded-lg shadow p-6">
                <p className="text-sm text-surface-500">Pendiente de cobro</p>
                <p className="text-2xl font-bold text-warning-600 mt-1">
                  {formatCurrency(summary.pending_revenue)}
                </p>
              </div>
              <div className="bg-white rounded-lg shadow p-6">
                <p className="text-sm text-surface-500">Consultas completadas</p>
                <p className="text-2xl font-bold text-brand-600 mt-1">
                  {summary.completed_consultations}
                </p>
              </div>
              <div className="bg-white rounded-lg shadow p-6">
                <p className="text-sm text-surface-500">Consultas pendientes</p>
                <p className="text-2xl font-bold text-surface-600 mt-1">
                  {summary.pending_consultations}
                </p>
              </div>
            </div>

            {/* Monthly Revenue */}
            {summary.monthly_revenue.length > 0 && (
              <div className="bg-white rounded-lg shadow mb-8">
                <div className="px-6 py-4 border-b border-surface-200">
                  <h2 className="text-lg font-semibold text-surface-900">
                    Ingresos por mes
                  </h2>
                </div>
                <div className="divide-y divide-surface-200">
                  {summary.monthly_revenue.map((item) => (
                    <div
                      key={item.month}
                      className="px-6 py-4 flex items-center justify-between"
                    >
                      <div>
                        <p className="font-medium text-surface-900">
                          {formatDate(item.month)}
                        </p>
                        <p className="text-sm text-surface-500">
                          {item.consultation_count} consulta
                          {item.consultation_count !== 1 ? 's' : ''}
                        </p>
                      </div>
                      <p className="text-lg font-semibold text-success-600">
                        {formatCurrency(item.total_amount)}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Patient Revenue */}
            {summary.patient_revenue.length > 0 && (
              <div className="bg-white rounded-lg shadow">
                <div className="px-6 py-4 border-b border-surface-200">
                  <h2 className="text-lg font-semibold text-surface-900">
                    Ingresos por paciente
                  </h2>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full">
                    <thead className="bg-surface-50">
                      <tr>
                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">
                          Paciente
                        </th>
                        <th className="px-6 py-3 text-left text-xs font-medium text-surface-500 uppercase tracking-wider">
                          Consultas
                        </th>
                        <th className="px-6 py-3 text-right text-xs font-medium text-surface-500 uppercase tracking-wider">
                          Total
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-surface-200">
                      {summary.patient_revenue.map((item) => (
                        <tr key={item.patient_id}>
                          <td className="px-6 py-4 text-sm text-surface-900">
                            {item.patient_name}
                          </td>
                          <td className="px-6 py-4 text-sm text-surface-500">
                            {item.consultation_count}
                          </td>
                          <td className="px-6 py-4 text-sm text-right font-medium text-success-600">
                            {formatCurrency(item.total_amount)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Empty state */}
            {summary.patient_revenue.length === 0 &&
              summary.monthly_revenue.length === 0 && (
                <div className="bg-white rounded-lg shadow p-12 text-center">
                  <p className="text-surface-500">
                    No hay datos financieros para el período seleccionado.
                  </p>
                </div>
              )}
          </>
        )}
      </div>
    </SidebarLayout>
  )
}
