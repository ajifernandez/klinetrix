'use client'

import SidebarLayout from '@/components/ui/layout'
import { Badge, Card, EmptyState, Spinner, StatCard, Table, Td, Tr } from '@/components/ui/components'
import { IconBuilding, IconDollarSign, IconTrendingUp, IconUsers } from '@/components/ui/icons'
import { money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'

export default function SaaSAnalyticsPage() {
  const d = useLoad<any>('/platform/analytics')

  if (d.loading) {
    return (
      <SidebarLayout title="Analytics SaaS" subtitle="Métricas de negocio de la plataforma">
        <Spinner label="Cargando métricas..." />
      </SidebarLayout>
    )
  }

  const data = d.data
  if (!data) {
    return (
      <SidebarLayout title="Analytics SaaS" subtitle="Métricas de negocio de la plataforma">
        <Card><p className="text-sm text-surface-500">No se pudieron cargar las métricas.</p></Card>
      </SidebarLayout>
    )
  }

  const s = data.summary
  const planDist = data.plan_distribution || []
  const statusDist = data.status_distribution || []
  const trialConv = data.trial_conversion || {}
  const cohort = data.signup_cohort || []
  const topClinics = data.top_clinics || []
  const topAddons = data.top_addons || []
  const churn = data.churn_metrics || []
  const mrrTrend = data.mrr_trend || []

  const maxMrr = Math.max(1, ...mrrTrend.map((m: any) => m.mrr))
  const maxCohort = Math.max(1, ...cohort.map((c: any) => c.clinics))
  const maxPlan = Math.max(1, ...planDist.map((p: any) => p.clinics))

  // Trial conversion trend
  const trialTrend = trialConv.total_completed > 0
    ? trialConv.conversion_rate
    : 0

  return (
    <SidebarLayout title="Analytics SaaS" subtitle="Métricas de negocio de la plataforma">
      {/* Summary KPIs */}
      <div className="grid grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        <StatCard
          label="MRR actual"
          value={money(s.current_mrr)}
          color="success"
          icon={<IconDollarSign className="w-5 h-5" />}
        />
        <StatCard
          label="Clínicas totales"
          value={s.total_clinics}
          icon={<IconBuilding className="w-5 h-5" />}
          color="brand"
        />
        <StatCard
          label="Usuarios totales"
          value={s.total_users}
          icon={<IconUsers className="w-5 h-5" />}
        />
        <StatCard
          label="Conversión trial"
          value={`${trialTrend}%`}
          icon={<IconTrendingUp className="w-5 h-5" />}
          color={trialTrend >= 50 ? 'success' : trialTrend >= 25 ? 'warning' : 'danger'}
        />
      </div>

      {/* MRR Trend */}
      {mrrTrend.length > 0 && (
        <Card className="mb-6">
          <h2 className="text-base font-semibold text-surface-900 mb-4">Evolución del MRR (6 meses)</h2>
          <div className="flex items-end gap-3 h-40">
            {mrrTrend.map((m: any) => (
              <div key={m.month} className="flex-1 flex flex-col items-center gap-1">
                <span className="text-xs font-medium text-surface-600">{money(m.mrr)}</span>
                <div
                  className="w-full bg-success-500 rounded-t-md transition-all"
                  style={{ height: `${(m.mrr / maxMrr) * 100}%`, minHeight: m.mrr > 0 ? '8px' : '2px' }}
                />
                <span className="text-xs text-surface-500 dark:text-surface-400">{m.month.slice(5)}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Signup Cohort */}
      {cohort.length > 0 && (
        <Card className="mb-6">
          <h2 className="text-base font-semibold text-surface-900 mb-4">Clínicas registradas por mes (12 meses)</h2>
          <div className="flex items-end gap-2 h-32">
            {cohort.map((c: any) => (
              <div key={c.month} className="flex-1 flex flex-col items-center gap-1">
                <span className="text-xs font-medium text-surface-600">{c.clinics}</span>
                <div
                  className="w-full bg-brand-400 rounded-t-md transition-all"
                  style={{ height: `${(c.clinics / maxCohort) * 100}%`, minHeight: c.clinics > 0 ? '6px' : '2px' }}
                />
                <span className="text-[10px] text-surface-500 dark:text-surface-400">{c.month.slice(5)}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      {/* Plan & Status Distribution */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 mb-6">
        {/* Plan Distribution */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Distribución por plan</h2>
          {planDist.length === 0 ? (
            <p className="text-sm text-surface-500">Sin clínicas asignadas a planes.</p>
          ) : (
            <div className="space-y-3">
              {planDist.map((p: any) => (
                <div key={p.plan_id}>
                  <div className="flex justify-between text-sm mb-1">
                    <span className="font-medium text-surface-700">{p.plan_name}</span>
                    <span className="text-surface-500">{p.clinics} clínica(s) · {money(p.monthly_price)}/mes</span>
                  </div>
                  <div className="h-3 bg-surface-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-brand-500 rounded-full"
                      style={{ width: `${(p.clinics / maxPlan) * 100}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        {/* Status Distribution + Trial Conversion */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Estado de clínicas</h2>
          {statusDist.length === 0 ? (
            <p className="text-sm text-surface-500">Sin clínicas.</p>
          ) : (
            <div className="space-y-3 mb-6">
              {statusDist.map((st: any) => {
                const colorMap: Record<string, string> = {
                  active: 'bg-success-500',
                  trial: 'bg-brand-400',
                  suspended: 'bg-danger-400',
                }
                const labelMap: Record<string, string> = {
                  active: 'Activas',
                  trial: 'En trial',
                  suspended: 'Suspendidas',
                }
                return (
                  <div key={st.status} className="flex items-center gap-3">
                    <div className={`w-3 h-3 rounded-full ${colorMap[st.status] || 'bg-surface-300'}`} />
                    <span className="text-sm text-surface-700 flex-1">{labelMap[st.status] || st.status}</span>
                    <Badge variant={st.status === 'active' ? 'success' : st.status === 'trial' ? 'info' : 'danger'}>
                      {st.clinics}
                    </Badge>
                  </div>
                )
              })}
            </div>
          )}

          <h3 className="text-sm font-semibold text-surface-700 mb-3">Conversión de trial</h3>
          <div className="grid grid-cols-2 gap-3 text-sm">
            <div className="p-3 bg-success-50 rounded-lg">
              <div className="text-success-700 font-semibold text-lg">{trialConv.converted || 0}</div>
              <div className="text-success-600">Convertidas a activo</div>
            </div>
            <div className="p-3 bg-danger-50 rounded-lg">
              <div className="text-danger-700 font-semibold text-lg">{trialConv.expired || 0}</div>
              <div className="text-danger-600">Expiradas / suspendidas</div>
            </div>
            <div className="p-3 bg-brand-50 rounded-lg">
              <div className="text-brand-700 font-semibold text-lg">{trialConv.active_trials || 0}</div>
              <div className="text-brand-600">En trial ahora</div>
            </div>
            <div className="p-3 bg-surface-50 rounded-lg">
              <div className="text-surface-700 font-semibold text-lg">{trialConv.conversion_rate || 0}%</div>
              <div className="text-surface-500">Tasa de conversión</div>
            </div>
          </div>
        </Card>
      </div>

      {/* Churn Metrics */}
      {churn.length > 0 && (
        <Card className="mb-6">
          <h2 className="text-base font-semibold text-surface-900 mb-4">Churn (facturas perdidas, 3 meses)</h2>
          <Table head={['Mes', { label: 'Facturas perdidas', right: true }, { label: 'Importe perdido', right: true }]}>
            {churn.map((c: any) => (
              <Tr key={c.month}>
                <Td>{c.month}</Td>
                <Td right>{c.lost_count}</Td>
                <Td right className={c.lost_amount > 0 ? 'text-danger-600 font-medium' : ''}>{money(c.lost_amount)}</Td>
              </Tr>
            ))}
          </Table>
        </Card>
      )}

      {/* Top Clinics & Top Add-ons */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Top Clinics */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Top 10 clínicas por ingreso</h2>
          {topClinics.length === 0 ? (
            <EmptyState title="Sin clínicas" description="Las clínicas aparecerán aquí cuando tengan un plan activo." />
          ) : (
            <Table head={['Clínica', 'Plan', { label: 'Ingreso/mes', right: true }]}>
              {topClinics.map((c: any, i: number) => (
                <Tr key={c.clinic_id}>
                  <Td>
                    <span className={i === 0 ? 'font-semibold text-surface-900' : ''}>{c.name}</span>
                    <div className="text-xs text-surface-500 dark:text-surface-400">{c.status}</div>
                  </Td>
                  <Td><Badge variant="info">{c.plan}</Badge></Td>
                  <Td right className="font-medium">{money(c.monthly_revenue)}</Td>
                </Tr>
              ))}
            </Table>
          )}
        </Card>

        {/* Top Add-ons */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Add-ons más rentables</h2>
          {topAddons.length === 0 ? (
            <EmptyState title="Sin add-ons" description="Los add-ons activos aparecerán aquí." />
          ) : (
            <Table head={['Add-on', { label: 'Clínicas', right: true }, { label: 'Ingreso/mes', right: true }]}>
              {topAddons.map((a: any) => (
                <Tr key={a.code}>
                  <Td className="font-medium">{a.name}</Td>
                  <Td right>{a.clinics}</Td>
                  <Td right className="font-medium text-success-600">{money(a.revenue)}</Td>
                </Tr>
              ))}
            </Table>
          )}
        </Card>
      </div>
    </SidebarLayout>
  )
}
