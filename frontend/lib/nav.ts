import type { ComponentType } from 'react'
import {
  IconActivity, IconBarChart, IconBuilding, IconCalendar, IconClipboard, IconDollarSign,
  IconFileText, IconHome, IconMail, IconSettings, IconShield, IconStethoscope,
  IconTrendingUp, IconUsers,
} from '@/components/ui/icons'
import { can, type Session } from './session'
import { isModuleEnabled } from './clinic-config'

type Icon = ComponentType<{ className?: string }>

export type NavDef = {
  label: string
  href: string
  icon: Icon
  perm?: string | string[]
  addon?: string
  module?: string | string[]
  /** also highlights/guards these extra path prefixes */
  also?: string[]
}

export type NavSection = { title: string; items: NavDef[] }

// One registry for every role: items appear only when the user holds the permission
// (and, for add-ons, only on clinics the superadmin enabled it for).
const CLINIC: NavSection[] = [
  {
    title: 'Atención',
    items: [
      { label: 'Mi agenda', href: '/doctor/agenda', icon: IconCalendar, perm: 'consultations.own', module: ['agenda_by_practitioner', 'agenda_by_chair'], also: ['/doctor/new-consultation', '/waiting-room'] },
      { label: 'Pacientes', href: '/doctor/patients', icon: IconStethoscope, perm: 'clinical.read' },
      { label: 'Plantillas clínicas', href: '/doctor/templates', icon: IconClipboard, perm: 'templates.manage', module: 'clinical_notes' },
    ],
  },
  {
    title: 'Recepción',
    items: [
      { label: 'Agenda de la clínica', href: '/admin/agenda', icon: IconCalendar, perm: 'consultations.manage', module: ['agenda_by_practitioner', 'agenda_by_chair'], also: ['/admin/consultations'] },
      { label: 'Pacientes', href: '/admin/patients', icon: IconUsers, perm: 'consultations.manage' },
    ],
  },
  {
    title: 'Facturación',
    items: [
      { label: 'Cobros', href: '/admin/payments', icon: IconDollarSign, perm: 'billing.view', module: ['standard_billing', 'installment_billing'] },
      { label: 'Caja diaria', href: '/admin/cash-register', icon: IconDollarSign, perm: 'billing.view', module: ['standard_billing', 'installment_billing'] },
      { label: 'Aseguradoras', href: '/admin/insurers', icon: IconShield, perm: ['insurance.manage', 'billing.view'], module: 'standard_billing' },
      { label: 'Facturas aseguradoras', href: '/admin/invoices', icon: IconFileText, perm: 'billing.view', module: ['standard_billing', 'installment_billing'] },
      { label: 'Tarifas y servicios', href: '/admin/services', icon: IconClipboard, perm: 'services.manage', module: ['standard_billing', 'installment_billing'] },
      { label: 'Cobros de aseguradoras', href: '/admin/insurance-collections', icon: IconShield, perm: 'settlements.view', module: 'standard_billing' },
      { label: 'Liquidaciones', href: '/admin/settlements', icon: IconBarChart, perm: 'settlements.view', module: 'standard_billing' },
      { label: 'Autofacturas', href: '/admin/self-invoices', icon: IconFileText, perm: ['settlements.view', 'earnings.own'] },
    ],
  },
  {
    title: 'Clínica',
    items: [
      { label: 'Analytics', href: '/admin/dashboard', icon: IconBarChart, perm: 'billing.view' },
      { label: 'Equipo', href: '/admin/personal', icon: IconUsers, perm: 'staff.manage' },
      { label: 'Datos de la clínica', href: '/admin/settings', icon: IconBuilding, perm: 'settings.manage' },
      { label: 'Facturación y tarjeta', href: '/admin/subscription', icon: IconSettings, perm: 'subscription.view' },
    ],
  },
  {
    title: 'Datos y herramientas',
    items: [
      { label: 'Importar datos (CSV)', href: '/admin/import', icon: IconSettings, perm: 'settings.manage' },
      { label: 'Guía de onboarding', href: '/docs/ONBOARDING.md', icon: IconClipboard, perm: 'subscription.view' },
      { label: 'Emails pendientes (demo)', href: '/admin/pending-emails', icon: IconMail, perm: 'subscription.view' },
      { label: 'Recordatorios WhatsApp', href: '/admin/whatsapp', icon: IconMail, perm: ['settings.manage', 'consultations.manage'], addon: 'whatsapp_reminders', module: 'whatsapp_reminders' },
      { label: 'Perfiles por especialidad', href: '/admin/specialty-profiles', icon: IconStethoscope, perm: 'settings.manage' },
    ],
  },
  {
    title: 'Control y soporte',
    items: [
      { label: 'Auditoría RGPD', href: '/admin/audit-logs', icon: IconShield, perm: 'audit.view' },
      { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity, perm: 'monitoring.view' },
      { label: 'Soporte', href: '/admin/support', icon: IconMail },
    ],
  },
]

const PLATFORM: NavSection[] = [
  {
    title: 'Plataforma',
    items: [
      { label: 'Resumen', href: '/superadmin', icon: IconHome },
      { label: 'Analytics', href: '/superadmin/analytics', icon: IconTrendingUp },
      { label: 'Usuarios', href: '/superadmin/users', icon: IconUsers },
      { label: 'Facturación', href: '/superadmin/billing', icon: IconDollarSign },
      { label: 'Planes', href: '/superadmin/plans', icon: IconBarChart },
      { label: 'Add-ons', href: '/superadmin/addons', icon: IconSettings },
      { label: 'Datos fiscales', href: '/superadmin/issuer', icon: IconBuilding },
      { label: 'Registro DPO (RGPD)', href: '/superadmin/dpo-register', icon: IconShield },
      { label: 'Tickets soporte', href: '/superadmin/support', icon: IconMail },
      { label: 'Estado del sistema', href: '/superadmin/status', icon: IconActivity },
    ],
  },
]

/** Menu for this session. Superadmins get the platform menu only (clinic pages need impersonation). */
export function buildNav(s: Session | null): NavSection[] {
  if (!s) return []
  if (s.is_superuser) return PLATFORM
  const home: NavDef = { label: 'Inicio', href: s.home, icon: IconHome }
  const clinic = CLINIC.map((sec) => ({
    ...sec,
    items: sec.items.filter((i) =>
      can(s, i.perm)
      && (!i.addon || s.addons.includes(i.addon))
      && (!i.module || isModuleEnabled(s.clinic?.enabled_modules, s.clinic?.clinic_type, i.module)),
    ),
  })).filter((sec) => sec.items.length)
  return [{ title: '', items: [home] }, ...clinic]
}

/** Required permission for a path (undefined = open to any logged-in user). */
export function guardFor(pathname: string): { perm?: string | string[]; addon?: string; module?: string | string[] } | undefined {
  if (pathname.startsWith('/superadmin')) return undefined // enforced by the API (superuser only)
  const all = CLINIC.flatMap((s) => s.items)
  const hit = all
    .flatMap((i) => [i.href, ...(i.also || [])].map((p) => ({ p, i })))
    .filter(({ p }) => pathname === p || pathname.startsWith(p + '/'))
    .sort((a, b) => b.p.length - a.p.length)[0]
  if (hit) return { perm: hit.i.perm, addon: hit.i.addon, module: hit.i.module }
  if (pathname.startsWith('/doctor') && pathname !== '/doctor') return { perm: 'clinical.read' }
  return undefined
}

export const isActive = (pathname: string, item: NavDef, siblings: NavDef[]) => {
  const prefixes = [item.href, ...(item.also || [])]
  const matches = prefixes.some((p) => pathname === p || (p !== '/' && pathname.startsWith(p + '/')))
  if (!matches) return false
  // a more specific sibling (e.g. /superadmin/billing vs /superadmin) wins
  return !siblings.some((o) => o !== item && o.href.length > item.href.length && (pathname === o.href || pathname.startsWith(o.href + '/')) && o.href.startsWith(item.href))
}
