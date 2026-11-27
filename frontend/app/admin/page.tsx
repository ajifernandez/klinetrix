'use client'

import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Card, Spinner, StatCard, StatusBadge } from '@/components/ui/components'
import { IconCalendar, IconDollarSign, IconUsers, IconClock } from '@/components/ui/icons'
import { fmtDateTime, money } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { buildNav } from '@/lib/nav'
import { can, useSession } from '@/lib/session'

const today = () => new Date().toISOString().slice(0, 10)

export default function AdminHomePage() {
  const { session } = useSession()
  const agenda = useLoad<any[]>(can(session, 'consultations.manage') ? `/admin/consultations?day=${today()}` : null)
  const patients = useLoad<any[]>(can(session, 'patients.read') ? '/admin/patients' : null)
  const billing = useLoad<any>(can(session, 'billing.view') ? '/clinic/billing/summary' : null)
  const onboarding = useLoad<any>(can(session, 'settings.manage') ? '/clinic/onboarding' : null)
  const plan = useLoad<any>(can(session, 'subscription.view') ? '/billing/my-plan' : null)

  const links = buildNav(session).flatMap((s) => s.items).filter((i) => i.href !== session?.home && i.href !== '/doctor/agenda')

  return (
    <SidebarLayout title={`Hola, ${session?.full_name?.split(' ')[0] || ''}`} subtitle={session?.clinic?.name}>
      {onboarding.data && !onboarding.data.complete && (
        <Card className="mb-6 border-brand-200">
          <h2 className="text-base font-semibold text-surface-900 mb-1">Puesta en marcha de tu clínica</h2>
          <p className="text-sm text-surface-500 mb-3">{onboarding.data.steps.filter((s: any) => s.done).length} de {onboarding.data.steps.length} pasos completados</p>
          <ul className="space-y-1.5">
            {onboarding.data.steps.map((s: any) => (
              <li key={s.key} className="flex items-center gap-3 text-sm">
                <span className={`w-5 h-5 rounded-full flex items-center justify-center text-xs ${s.done ? 'bg-success-500 text-white' : 'border-2 border-surface-300'}`}>{s.done ? '✓' : ''}</span>
                {s.done ? <span className="text-surface-500 dark:text-surface-400 line-through">{s.label}</span> : <Link href={s.href} className="text-brand-700 hover:underline">{s.label}</Link>}
              </li>
            ))}
          </ul>
        </Card>
      )}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 mb-6">
        {agenda.data && <StatCard label="Citas hoy" value={agenda.data.length} icon={<IconCalendar className="w-5 h-5" />} />}
        {patients.data && <StatCard label="Pacientes" value={patients.data.length} color="success" icon={<IconUsers className="w-5 h-5" />} />}
        {billing.data && <StatCard label="Pendiente de cobro" value={money(billing.data.pending)} color="warning" icon={<IconClock className="w-5 h-5" />} />}
        {billing.data && <StatCard label="Cobrado" value={money(billing.data.collected)} color="success" icon={<IconDollarSign className="w-5 h-5" />} />}
        {plan.data && <StatCard label={`Plan ${plan.data.plan_name}`} value="Consultas ilimitadas" color="brand" />}
      </div>

      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        {can(session, 'consultations.manage') && (
          <Card className="xl:col-span-2" padding={false}>
            <div className="px-6 py-4 border-b border-surface-200 flex items-center justify-between"><h2 className="text-base font-semibold text-surface-900">Agenda de hoy</h2><Link href="/admin/consultations" className="text-sm text-brand-600 hover:underline">Ver todas</Link></div>
            {agenda.loading ? <Spinner /> : (agenda.data || []).length === 0 ? <p className="p-6 text-sm text-surface-500">No hay citas para hoy.</p> : (
              <ul className="divide-y divide-surface-100">
                {agenda.data!.map((c) => (
                  <li key={c.id} className="px-6 py-3 flex items-center justify-between text-sm">
                    <div><div className="font-medium text-surface-900">{c.patient?.full_name || c.patient?.email}</div><div className="text-xs text-surface-500">{fmtDateTime(c.scheduled_at)} · {c.doctor?.full_name} · {c.specialty}</div></div>
                    <StatusBadge status={c.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
        )}
        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-3">Accesos rápidos</h2>
          <div className="grid grid-cols-1 gap-1">
            {links.map((l) => (
              <Link key={l.href} href={l.href} className="flex items-center gap-3 px-3 py-2 rounded-lg text-sm text-surface-700 hover:bg-surface-100"><l.icon className="w-4 h-4 text-surface-500 dark:text-surface-400" />{l.label}</Link>
            ))}
          </div>
        </Card>
      </div>
    </SidebarLayout>
  )
}
