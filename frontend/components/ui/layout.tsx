'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { IconStethoscope, IconLogOut, IconMenu, IconMask, IconAlertTriangle, IconSun, IconMoon, IconSettings } from './icons'
import { Button } from './components'
import { useSession, can, logout, changeActiveClinic } from '@/lib/session'
import { useTheme } from '@/lib/useTheme'
import { buildNav, guardFor, isActive } from '@/lib/nav'
import { useClinicConfigForSession } from '@/lib/useClinicConfig'
import { alertDialog } from '@/components/ui/confirm'
import { APP_BRAND_NAME } from '@/lib/brand'
import {
  clearExplicitLanguageSelection,
  getIntlLocale,
  getStoredLanguage,
  hasExplicitLanguageSelection,
} from '@/lib/locale'
import { localizeNode, useI18n } from '@/lib/i18n'
import LanguageSelector from '@/components/ui/LanguageSelector'

const ROLE_LABEL: Record<string, string> = {
  owner: 'Propietario', medical_admin: 'Admin médico', administration: 'Administración',
  reception: 'Recepción', specialist: 'Médico', it_admin: 'Superadmin',
}

type SidebarLayoutProps = {
  children: React.ReactNode
  title: string
  subtitle?: string
  rightActions?: React.ReactNode
  /** Legacy props: menu, logout and impersonation banner now come from the session, not from each page. */
  navItems?: unknown
  logoHref?: string
  logoutHref?: string
  onLogout?: () => void
  impersonationBanner?: unknown
}

type ImpersonationInfo = { mode: string; impersonator: string; target: string; clinicName: string; expiresAt: string }

function readImpersonation(): ImpersonationInfo | null {
  if (typeof window === 'undefined' || !localStorage.getItem('impersonation_token')) return null
  try {
    const i = JSON.parse(localStorage.getItem('impersonation_info') || '{}')
    return {
      mode: i.mode || 'impersonation',
      impersonator: i.impersonator_email,
      target: i.target_user_email,
      clinicName: i.clinic_name || '',
      expiresAt: i.expires_at || '',
    }
  } catch {
    return { mode: 'impersonation', impersonator: '', target: '', clinicName: '', expiresAt: '' }
  }
}

/** The single application shell: every authenticated screen renders inside it. */
export default function SidebarLayout({ children, title, subtitle, rightActions }: SidebarLayoutProps) {
  const pathname = usePathname() || ''
  const { session, loading } = useSession()
  const { language, setLanguage, syncLanguage, t } = useI18n()
  const clinicConfig = useClinicConfigForSession(session, loading)
  const { theme, toggle: toggleTheme } = useTheme()
  const [open, setOpen] = useState(true)
  const [mobile, setMobile] = useState(false)
  const sidebarCollapsed = !open && !mobile
  const [collapsedSections, setCollapsedSections] = useState<Set<string>>(() => new Set())
  const [shortViewport, setShortViewport] = useState(false)
  const [switchingClinic, setSwitchingClinic] = useState(false)
  const [now, setNow] = useState<number | null>(null)
  const sections = buildNav(session)
  const flat = sections.flatMap((s) => s.items)
  const sectionTitles = sections.flatMap((section) => section.title ? [section.title] : [])
  const sectionKey = sections.filter((section) => section.title).map((section) => section.title).join('|')
  const activeSection = sections.find((section) => section.title && section.items.some((item) => isActive(pathname, item, flat)))?.title
  const [imp, setImp] = useState<ImpersonationInfo | null>(null)
  const guard = guardFor(pathname)
  const allowed = !session || (
    can(session, guard?.perm)
    && (!guard?.addon || session.addons.includes(guard.addon) || session.is_superuser)
    && (!guard?.module || clinicConfig.isEnabled(guard.module))
  )
  const roleLabel = session?.role === 'specialist'
    ? clinicConfig.terminology.practitioner
    : ROLE_LABEL[session?.role || ''] || session?.role
  const brand = session?.clinic?.name || APP_BRAND_NAME
  const b = session?.billing
  const locked = !!session && !session.is_superuser && session.clinic?.status === 'suspended'
  const readOnly = !session?.is_superuser && session?.clinic?.access_mode === 'read_only'
  const onBilling = pathname.startsWith('/admin/subscription')
  const trialDays = b?.trial_ends_at && now !== null
    ? Math.ceil((new Date(b.trial_ends_at).getTime() - now) / 86400000)
    : null
  const needCard = !!b && !b.has_card && !locked && !readOnly && !b.is_free
  const readOnlyUntil = session?.clinic?.read_only_until
    ? new Date(session.clinic.read_only_until.endsWith('Z') ? session.clinic.read_only_until : `${session.clinic.read_only_until}Z`).toLocaleString(getIntlLocale(language))
    : null

  useEffect(() => {
    if (!session?.preferred_language) return
    const localLanguage = getStoredLanguage()
    if (hasExplicitLanguageSelection() && localLanguage !== session.preferred_language) {
      setLanguage(localLanguage)
      return
    }
    clearExplicitLanguageSelection()
    syncLanguage(session.preferred_language)
  }, [session?.id, session?.preferred_language, setLanguage, syncLanguage])

  useEffect(() => {
    setNow(Date.now())
  }, [])

  useEffect(() => {
    setImp(readImpersonation())
  }, [])

  useEffect(() => {
    document.title = `${t(title)} | ${APP_BRAND_NAME}`
  }, [title, t])

  useEffect(() => {
    const updateViewport = () => setShortViewport(window.innerHeight < 1300)
    updateViewport()
    window.addEventListener('resize', updateViewport)
    return () => window.removeEventListener('resize', updateViewport)
  }, [])

  useEffect(() => {
    if (!mobile) return
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setMobile(false) }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [mobile])

  useEffect(() => {
    if (loading || !session) return
    const titles = sectionKey ? sectionKey.split('|').filter((title) => title !== activeSection) : []
    setCollapsedSections(shortViewport ? new Set(titles) : new Set())
  }, [loading, session?.id, session?.role, session?.is_superuser, shortViewport, sectionKey, activeSection])

  return (
    <div className="h-screen overflow-hidden bg-surface-50 dark:bg-surface-950 flex">
      {mobile && <div className="fixed inset-0 bg-surface-900/50 z-30 lg:hidden" onClick={() => setMobile(false)} />}
      <aside
        className={`${open ? 'w-64' : 'lg:w-20'} ${mobile ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'} fixed lg:static inset-y-0 left-0 z-40 w-64 min-h-0 overflow-hidden bg-surface-900 text-white flex flex-col transition-all duration-200 flex-shrink-0`}
      >
        <div className={`h-16 flex items-center ${sidebarCollapsed ? 'justify-center px-0' : 'px-4'} border-b border-surface-700`}>
          <Link
            href={session?.home || '/'}
            aria-label={sidebarCollapsed ? brand : undefined}
            title={sidebarCollapsed ? brand : undefined}
            className={`flex items-center gap-3 flex-1 min-w-0 ${sidebarCollapsed ? 'justify-center' : ''}`}
          >
            {session?.clinic?.logo_url ? (
              // eslint-disable-next-line @next/next/no-img-element
              <img src={session.clinic.logo_url} alt="" className="w-8 h-8 rounded-lg object-contain bg-white flex-shrink-0" />
            ) : (
              <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center flex-shrink-0">
                <IconStethoscope className="w-5 h-5 text-white" />
              </div>
            )}
            {(open || mobile) && (
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate">{brand}</div>
                <div className="text-[10px] text-surface-400 truncate">{APP_BRAND_NAME}</div>
              </div>
            )}
          </Link>
        </div>

        <nav className="flex-1 min-h-0 py-3 overflow-hidden">
          {loading && !session && <div className="px-5 py-3 text-xs text-surface-400">{t('Cargando…')}</div>}
          {sections.map((sec, sectionIndex) => {
            const sectionId = `sidebar-section-${sectionIndex}`
            const collapsed = !!sec.title && (open || mobile) && collapsedSections.has(sec.title)
            return (
              <div key={sec.title || 'home'} className="mb-2">
                {sec.title && (open || mobile) && (
                  <button
                    type="button"
                    aria-expanded={!collapsed}
                    aria-controls={sectionId}
                    onClick={() => setCollapsedSections((current) => {
                      if (shortViewport) {
                        return new Set(current.has(sec.title) ? sectionTitles.filter((title) => title !== sec.title) : sectionTitles)
                      }
                      const next = new Set(current)
                      if (next.has(sec.title)) next.delete(sec.title)
                      else next.add(sec.title)
                      return next
                    })}
                    className="flex w-full items-center justify-between px-5 pt-3 pb-1 text-left text-xs font-semibold uppercase tracking-wider text-surface-200 hover:text-white"
                  >
                    <span>{t(sec.title)}</span>
                    <span aria-hidden="true" className={`text-sm transition-transform ${collapsed ? 'rotate-180' : ''}`}>⌄</span>
                  </button>
                )}
                <ul id={sectionId} className={`${collapsed ? 'hidden' : ''} ${sidebarCollapsed ? 'space-y-1' : 'space-y-0.5'} px-2`}>
                  {sec.items.map((item) => {
                    const active = isActive(pathname, item, flat)
                    return (
                      <li key={item.href}>
                        <Link
                          href={item.href}
                          onClick={() => setMobile(false)}
                          title={sidebarCollapsed ? t(item.label) : undefined}
                          aria-label={sidebarCollapsed ? t(item.label) : undefined}
                          className={`flex items-center gap-3 ${sidebarCollapsed ? 'justify-center px-2' : 'px-3'} py-2 rounded-lg text-sm transition-colors group ${
                            active ? 'bg-brand-600 text-white' : 'text-surface-300 hover:bg-surface-800 hover:text-white'
                          }`}
                        >
                          <item.icon className={`w-5 h-5 flex-shrink-0 ${active ? 'text-white' : 'text-surface-400 group-hover:text-white'}`} />
                          {(open || mobile) && <span className="flex-1 truncate">{t(item.label)}</span>}
                        </Link>
                      </li>
                    )
                  })}
                </ul>
              </div>
            )
          })}
        </nav>

        <div className="border-t border-surface-700 p-3">
          {session && (
            <div className="px-2 pb-2">
              {(open || mobile) && (
                <>
                  <div className="text-sm font-medium truncate">{session.full_name || session.email}</div>
                  <div className="text-xs text-surface-400 truncate">
                    {session.support_access
                      ? t('Superadmin · Acceso de soporte')
                      : session.is_superuser ? t('Superadmin') : t(roleLabel || '')}
                  </div>
                </>
              )}
              <Link
                href="/account/security"
                title={open || mobile ? undefined : t('Seguridad de la cuenta')}
                aria-label={t('Seguridad de la cuenta')}
                className="mt-2 flex items-center justify-center gap-2 rounded-lg px-2 py-1.5 text-xs text-surface-300 hover:bg-surface-800 hover:text-white"
              >
                <IconSettings className="h-4 w-4" />
                {(open || mobile) && <span>{t('Seguridad de la cuenta')}</span>}
              </Link>
            </div>
          )}
          <button
            onClick={() => setOpen(!open)}
            aria-label={t(open ? 'Colapsar' : 'Expandir')}
            aria-expanded={open}
            title={t(open ? 'Colapsar' : 'Expandir')}
            className="hidden lg:flex w-full items-center justify-center gap-2 px-3 py-2 rounded-lg text-surface-400 hover:text-white hover:bg-surface-800 transition-colors"
          >
            <IconMenu className="w-5 h-5" />
            {open && <span className="text-sm">{t('Colapsar')}</span>}
          </button>
        </div>
      </aside>

      <div className="h-screen min-h-0 overflow-hidden flex-1 flex flex-col min-w-0">
        <header className="h-16 bg-white dark:bg-surface-900 border-b border-surface-200 dark:border-surface-700 flex items-center justify-between px-4 sm:px-6 flex-shrink-0">
          <div className="flex items-center gap-3 min-w-0">
            <button className="lg:hidden p-2 -ml-2 text-surface-600 dark:text-surface-300" onClick={() => setMobile(true)} aria-label={t('Menú')} aria-expanded={mobile}>
              <IconMenu className="w-5 h-5" />
            </button>
            <div className="min-w-0">
              <h1 className="text-lg font-semibold text-surface-900 dark:text-surface-100 truncate">{t(title)}</h1>
              {subtitle && <p className="text-xs text-surface-500 dark:text-surface-400 mt-0.5 truncate">{t(subtitle)}</p>}
            </div>
          </div>
          <div className="flex items-center gap-2">
            {(session?.memberships?.length || 0) > 1 && (
              <select
                aria-label={t('Cambiar clínica')}
                className="max-w-40 rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-800 px-2 py-2 text-xs text-surface-700 dark:text-surface-200"
                value={session?.membership_id || ''}
                disabled={switchingClinic}
                onChange={(event) => {
                  const membershipId = Number(event.target.value)
                  if (!membershipId || membershipId === session?.membership_id) return
                  setSwitchingClinic(true)
                  changeActiveClinic(membershipId).catch((error) => {
                    alertDialog(error?.message || 'No se pudo cambiar de clínica')
                    setSwitchingClinic(false)
                  })
                }}
              >
                {session?.memberships.map((membership) => (
                  <option key={membership.membership_id} value={membership.membership_id}>{membership.clinic_name}</option>
                ))}
              </select>
            )}
            {localizeNode(rightActions, t)}
            <LanguageSelector className="hidden sm:block" />
            <button
              onClick={toggleTheme}
              className="flex items-center gap-2 px-3 py-2 text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-surface-100 hover:bg-surface-100 dark:hover:bg-surface-800 rounded-lg transition-colors"
              title={t(theme === 'dark' ? 'Modo claro' : 'Modo oscuro')}
              aria-label={t('Cambiar tema')}
            >
              {theme === 'dark' ? <IconSun className="w-4 h-4" /> : <IconMoon className="w-4 h-4" />}
            </button>
            <button
              onClick={() => logout(!!imp)}
              className="flex items-center gap-2 px-3 py-2 text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-surface-100 hover:bg-surface-100 dark:hover:bg-surface-800 rounded-lg transition-colors"
            >
              <IconLogOut className="w-4 h-4" />
              <span className="hidden sm:inline">
                {t(imp?.mode === 'support_access' ? 'Finalizar acceso' : imp ? 'Salir de la suplantación' : 'Cerrar sesión')}
              </span>
            </button>
          </div>
        </header>

        {imp && (
          <div className="bg-warning-100 dark:bg-warning-900/30 border-b border-warning-500/20 px-4 sm:px-6 py-3 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3 text-sm min-w-0">
              <IconMask className="w-5 h-5 text-warning-600 dark:text-warning-400 flex-shrink-0" />
              <span className="font-medium text-warning-800 dark:text-warning-200">
                {t(imp.mode === 'support_access' ? 'Acceso de soporte activo' : 'Suplantación de usuario activa')}
              </span>
              <span className="text-warning-700 dark:text-warning-300 truncate">
                {imp.mode === 'support_access'
                  ? <>{t('Clínica')} <strong>{imp.clinicName}</strong> · {t('Operador')} <strong>{imp.impersonator}</strong>. {t('Los cambios quedan auditados con tu identidad')}{imp.expiresAt ? ` hasta ${new Date(imp.expiresAt.endsWith('Z') ? imp.expiresAt : `${imp.expiresAt}Z`).toLocaleString(getIntlLocale(language))}` : ''}.</>
                  : <>{t('Actúas como')} <strong>{imp.target}</strong></>}
              </span>
            </div>
            <Button
              size="sm"
              onClick={() => logout(true)}
              aria-label={t(imp.mode === 'support_access' ? 'Finalizar acceso de soporte' : 'Detener suplantación')}
              className="bg-warning-600 hover:bg-warning-700 focus:ring-warning-500"
            >
              {t(imp.mode === 'support_access' ? 'Finalizar acceso' : 'Detener suplantación')}
            </Button>
          </div>
        )}

        {b?.is_free && !onBilling && (
          <div className="border-b border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-900/30 text-brand-800 dark:text-brand-200 px-4 sm:px-6 py-2.5 flex items-center justify-between gap-3 text-sm">
            <span>{t('Estás en el')} <strong>{t('plan gratuito')}</strong> {t('(límite de 2 facultativos y 2 usuarios administrativos). Cuando quieras más, pasa a un plan de pago.')}</span>
            <Link href="/admin/subscription"><Button size="sm">Ver planes</Button></Link>
          </div>
        )}
        {needCard && !onBilling && (
          <div className={`border-b px-4 sm:px-6 py-2.5 flex items-center justify-between gap-3 text-sm ${trialDays !== null && trialDays <= 3 ? 'bg-danger-50 dark:bg-danger-900/30 border-danger-200 dark:border-danger-800 text-danger-800 dark:text-danger-200' : 'bg-brand-50 dark:bg-brand-900/30 border-brand-200 dark:border-brand-800 text-brand-800 dark:text-brand-200'}`}>
            <span>
              {trialDays !== null ? (trialDays > 0 ? `${t('Te quedan')} ${trialDays} ${t('día(s) de prueba.')}` : t('Tu prueba ha terminado. ')) : ''}
              <strong>{t('Añade la tarjeta de la clínica')}</strong> {t('para activar la suscripción: es la que usaremos para cobrar el servicio.')}
            </span>
            <Link href="/admin/subscription"><Button size="sm">Añadir tarjeta</Button></Link>
          </div>
        )}
        {readOnly && (
          <div className="border-b border-warning-300 dark:border-warning-800 bg-warning-50 dark:bg-warning-900/30 text-warning-900 dark:text-warning-100 px-4 sm:px-6 py-3 flex items-center justify-between gap-3 text-sm">
            <span>
              <strong>{t('Acceso de solo lectura por impago.')}</strong> {t('Puedes consultar los datos, pero no crear ni modificar registros.')}
              {readOnlyUntil ? ` ${t('Regulariza el pago antes del')} ${readOnlyUntil}; ${t('después se suspenderá el acceso.')}` : ` ${t('Regulariza el pago dentro del plazo de gracia para evitar la suspensión.')}`}
            </span>
            {b && <Link href="/admin/subscription"><Button size="sm">Pagar factura</Button></Link>}
          </div>
        )}
        <main className="flex-1 min-h-0 p-4 sm:p-6 overflow-y-auto">
          {locked && !onBilling ? (
            <div className="max-w-lg mx-auto mt-16 text-center">
              <IconAlertTriangle className="w-10 h-10 text-danger-500 mx-auto" />
              <h2 className="mt-4 text-lg font-semibold text-surface-900 dark:text-surface-100">{t('La cuenta de la clínica está suspendida')}</h2>
              <p className="mt-2 text-sm text-surface-600 dark:text-surface-400">{b?.suspension_reason || session?.clinic?.name + ': el servicio está suspendido por un pago pendiente.'}</p>
              {b ? (
                <Link href="/admin/subscription"><Button className="mt-5">Actualizar tarjeta y pagar</Button></Link>
              ) : (
                <p className="mt-3 text-sm text-surface-500 dark:text-surface-400">{t('Contacta con el propietario de la clínica para regularizar el pago.')}</p>
              )}
            </div>
          ) : allowed ? (
            <>{localizeNode(children, t)}</>
          ) : (
            <div className="max-w-md mx-auto mt-16 text-center">
              <IconAlertTriangle className="w-10 h-10 text-warning-500 mx-auto" />
              <h2 className="mt-4 text-lg font-semibold text-surface-900 dark:text-surface-100">{t('No tienes acceso a esta sección')}</h2>
              <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">
                {t('Tu rol no incluye este módulo')}{guard?.addon ? t(' o tu clínica no tiene contratado el add-on') : ''}.
              </p>
              <Link href={session?.home || '/'} className="inline-block mt-5 text-sm text-brand-600 dark:text-brand-400 hover:underline">
                {t('Volver al inicio')}
              </Link>
            </div>
          )}
        </main>
      </div>
    </div>
  )
}
