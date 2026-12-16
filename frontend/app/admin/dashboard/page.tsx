'use client'

import SidebarLayout from '@/components/ui/layout'
import { Card, Spinner, StatCard } from '@/components/ui/components'
import {
  IconActivity,
  IconCalendar,
  IconDollarSign,
  IconUsers,
  IconClock,
} from '@/components/ui/icons'
import { money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { buildNav } from '@/lib/nav'
import { can, useSession } from '@/lib/session'

export default function AdminDashboardPage() {
  const { session } = useSession()
  const stats = useLoad<any>(can(session, 'billing.view') ? '/financial/dashboard-stats' : null)
  const links = buildNav(session).flatMap((s) => s.items)

  const trend = stats.data?.monthly_trend || []
  const maxCompleted = Math.max(1, ...trend.map((t: any) => t.completed))

  if (stats.loading) {
    return (
      <SidebarLayout title="Analytics" subtitle={session?.clinic?.name}>
        <Spinner label="Cargando métricas..." />
      </SidebarLayout>
    )
  }

  if (!stats.data) {
    return (
      <SidebarLayout title="Analytics" subtitle={session?.clinic?.name}>
        <Card>
          <p className="text-sm text-surface-500">No tienes permisos para ver el dashboard de analytics.</p>
        </Card>
      </SidebarLayout>
    )
  }

  const s = stats.data
  const consultationTrend =
    s.consultations_last_month > 0
      ? Math.round(((s.consultations_this_month - s.consultations_last_month) / s.consultations_last_month) * 100)
      : 0

  const noShowTrend =
    s.no_show_rate_last_month > 0
      ? Math.round(s.no_show_rate_this_month - s.no_show_rate_last_month)
      : 0

  return (
    <SidebarLayout title="Analytics" subtitle={session?.clinic?.name}>
      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4 mb-6">
        <StatCard
          label="Consultas este mes"
          value={s.consultations_this_month}
          icon={<IconCalendar className="w-5 h-5" />}
          color="brand"
          trend={{
            value: consultationTrend,
            label: `${Math.abs(consultationTrend)}% vs mes anterior`,
          }}
        />
        <StatCard
          label="No-shows"
          value={`${s.no_show_rate_this_month}%`}
          icon={<IconClock className="w-5 h-5" />}
          color={s.no_show_rate_this_month > 10 ? 'danger' : s.no_show_rate_this_month > 5 ? 'warning' : 'success'}
          trend={{
            value: -noShowTrend,
            label: noShowTrend <= 0
              ? `${Math.abs(noShowTrend)}pp menos vs mes anterior`
              : `${noShowTrend}pp más vs mes anterior`,
          }}
        />
        <StatCard
          label="Ingresos"
          value={money(s.revenue_this_month)}
          icon={<IconDollarSign className="w-5 h-5" />}
          color="success"
        />
        <StatCard
          label="Pacientes activos"
          value={s.active_patients_this_month}
          icon={<IconUsers className="w-5 h-5" />}
          color="brand"
          trend={{
            value: s.new_patients_this_month,
            label: `+${s.new_patients_this_month} nuevos este mes`,
          }}
        />
        <StatCard
          label="Duración media"
          value={`${s.avg_duration_minutes} min`}
          icon={<IconActivity className="w-5 h-5" />}
          color="warning"
        />
      </div>

      {/* Charts row */}
      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
        {/* Monthly trend bar chart */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-4">Consultas completadas (6 meses)</h2>
          <div className="flex items-end gap-3 h-40">
            {trend.map((m: any) => (
              <div key={m.month} className="flex-1 flex flex-col items-center gap-1">
                <span className="text-xs font-medium text-surface-600">{m.completed}</span>
                <div
                  className="w-full bg-brand-500 rounded-t-md transition-all"
                  style={{ height: `${(m.completed / maxCompleted) * 100}%`, minHeight: m.completed > 0 ? '8px' : '2px' }}
                />
                <span className="text-xs text-surface-500 dark:text-surface-400">{m.month.slice(5)}</span>
              </div>
            ))}
          </div>
        </Card>

        {/* Quick links */}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-3">Accesos rápidos</h2>
          <div className="grid grid-cols-1 gap-1">
            {links
              .filter((l) => ['/admin/agenda', '/admin/patients', '/admin/payments', '/admin/consultations'].includes(l.href))
              .map((l) => (
                <a
                  key={l.href}
                  href={l.href}
                  className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-surface-700 hover:bg-surface-100"
                >
                  <l.icon className="w-4 h-4 text-surface-500 dark:text-surface-400" />
                  {l.label}
                </a>
              ))}
          </div>
        </Card>
      </div>
    </SidebarLayout>
  )
}
