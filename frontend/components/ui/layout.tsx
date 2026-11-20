'use client'

import { useState, useCallback } from 'react'
import Link from 'next/link'
import { useRouter } from 'next/navigation'
import {
  IconStethoscope,
  IconUsers,
  IconCalendar,
  IconClipboard,
  IconDollarSign,
  IconSettings,
  IconLogOut,
  IconMenu,
  IconChevronRight,
  IconBuilding,
  IconShield,
  IconBarChart,
  IconHome,
  IconMask,
  IconVideo,
  IconFileText,
  IconTrendingUp,
} from './icons'

export type NavItem = {
  label: string
  href: string
  icon: React.ComponentType<{ className?: string }>
  badge?: string
}

type SidebarLayoutProps = {
  children: React.ReactNode
  title: string
  subtitle?: string
  navItems: NavItem[]
  logoHref?: string
  logoutHref?: string
  onLogout?: () => void
  rightActions?: React.ReactNode
  impersonationBanner?: {
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
    onStop: () => void
  }
}

export default function SidebarLayout({
  children,
  title,
  subtitle,
  navItems,
  logoHref,
  logoutHref,
  onLogout,
  rightActions,
  impersonationBanner,
}: SidebarLayoutProps) {
  const router = useRouter()
  const [sidebarOpen, setSidebarOpen] = useState(true)

  const handleLogoClick = useCallback(() => {
    // If explicit logoHref is provided, use it
    if (logoHref) {
      router.push(logoHref)
      return
    }
    // Determine dashboard from stored token
    if (typeof window === 'undefined') return
    if (localStorage.getItem('superadmin_token')) {
      router.push('/superadmin')
    } else if (localStorage.getItem('admin_token')) {
      router.push('/admin')
    } else if (localStorage.getItem('doctor_token')) {
      router.push('/doctor')
    } else if (localStorage.getItem('it_token')) {
      router.push('/it/medical-professionals')
    } else if (localStorage.getItem('impersonation_token')) {
      // Check impersonation info for target role
      const info = localStorage.getItem('impersonation_info')
      if (info) {
        try {
          const parsed = JSON.parse(info)
          const role = parsed?.target_user_role || parsed?.role
          if (role === 'specialist') {
            router.push('/doctor')
          } else if (role === 'it_admin') {
            router.push('/it/medical-professionals')
          } else {
            router.push('/admin')
          }
          return
        } catch {
          // fall through
        }
      }
      router.push('/admin')
    } else {
      router.push('/')
    }
  }, [logoHref, router])

  return (
    <div className="min-h-screen bg-surface-50 flex">
      {/* Sidebar */}
      <aside
        className={`${
          sidebarOpen ? 'w-64' : 'w-20'
        } bg-surface-900 text-white flex flex-col transition-all duration-300 ease-in-out flex-shrink-0`}
      >
        {/* Logo */}
        <div className="h-16 flex items-center px-4 border-b border-surface-700">
          <button onClick={handleLogoClick} className="flex items-center gap-3 flex-1 min-w-0 cursor-pointer">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center flex-shrink-0">
              <IconStethoscope className="w-5 h-5 text-white" />
            </div>
            {sidebarOpen && (
              <span className="text-lg font-semibold truncate">Telemed</span>
            )}
          </button>
        </div>

        {/* Navigation */}
        <nav className="flex-1 py-4 overflow-y-auto">
          <ul className="space-y-1 px-2">
            {navItems.map((item) => (
              <li key={item.href}>
                <Link
                  href={item.href}
                  className={`flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition-colors group relative ${
                    item.badge
                      ? ''
                      : ''
                  }`}
                  title={!sidebarOpen ? item.label : undefined}
                >
                  <item.icon className="w-5 h-5 text-surface-400 group-hover:text-white flex-shrink-0" />
                  {sidebarOpen && (
                    <>
                      <span className="flex-1 truncate">{item.label}</span>
                      {item.badge && (
                        <span className="px-2 py-0.5 bg-brand-600 rounded-full text-xs">
                          {item.badge}
                        </span>
                      )}
                    </>
                  )}
                  {!sidebarOpen && item.badge && (
                    <span className="absolute top-1 right-1 w-2 h-2 bg-brand-500 rounded-full" />
                  )}
                </Link>
              </li>
            ))}
          </ul>
        </nav>

        {/* Toggle */}
        <div className="border-t border-surface-700 p-2">
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg text-surface-400 hover:text-white hover:bg-surface-800 transition-colors"
          >
            <IconMenu className="w-5 h-5" />
            {sidebarOpen && <span className="text-sm">Colapsar</span>}
          </button>
        </div>
      </aside>

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top bar */}
        <header className="h-16 bg-white border-b border-surface-200 flex items-center justify-between px-6 flex-shrink-0">
          <div>
            <h1 className="text-lg font-semibold text-surface-900">{title}</h1>
            {subtitle && (
              <p className="text-xs text-surface-500 mt-0.5">{subtitle}</p>
            )}
          </div>
          <div className="flex items-center gap-3">
            {rightActions}
            {onLogout && (
              <button
                onClick={onLogout}
                className="flex items-center gap-2 px-3 py-2 text-sm text-surface-600 hover:text-surface-900 hover:bg-surface-100 rounded-lg transition-colors"
              >
                <IconLogOut className="w-4 h-4" />
                <span>Cerrar sesión</span>
              </button>
            )}
            {logoutHref && (
              <Link
                href={logoutHref}
                onClick={() => onLogout && onLogout()}
                className="flex items-center gap-2 px-3 py-2 text-sm text-surface-600 hover:text-surface-900 hover:bg-surface-100 rounded-lg transition-colors"
              >
                <IconLogOut className="w-4 h-4" />
                <span>Cerrar sesión</span>
              </Link>
            )}
          </div>
        </header>

        {/* Impersonation banner */}
        {impersonationBanner && (
          <div className="bg-warning-100 border-b border-warning-500/20 px-6 py-3 flex items-center justify-between">
            <div className="flex items-center gap-3">
              <IconMask className="w-5 h-5 text-warning-600" />
              <div className="text-sm">
                <span className="font-medium text-warning-800">Emulación activa</span>
                <span className="text-warning-600 mx-2">·</span>
                <span className="text-warning-700">
                  Actúas como <strong>{impersonationBanner.targetEmail}</strong>
                </span>
                <span className="text-warning-600 mx-2">·</span>
                <span className="text-warning-600">
                  Superadmin: <strong>{impersonationBanner.impersonatorEmail}</strong>
                </span>
              </div>
            </div>
            <button
              onClick={impersonationBanner.onStop}
              className="px-3 py-1.5 bg-warning-600 text-white text-sm rounded-lg hover:bg-warning-700 transition-colors"
            >
              Detener emulación
            </button>
          </div>
        )}

        {/* Page content */}
        <main className="flex-1 p-6 overflow-y-auto">
          {children}
        </main>
      </div>
    </div>
  )
}
