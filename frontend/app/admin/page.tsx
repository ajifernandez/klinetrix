'use client'

import Link from 'next/link'
import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { getApiBase, getToken } from '@/lib/api'
import SidebarLayout from '@/components/ui/layout'
import { Card } from '@/components/ui/components'
import {
  IconUsers,
  IconCalendar,
  IconHome,
  IconDollarSign,
  IconFileText,
  IconShield,
  IconActivity,
  IconClipboard,
} from '@/components/ui/icons'

export default function AdminHomePage() {
  const router = useRouter()
  const apiBase = getApiBase()
  const [impersonationInfo, setImpersonationInfo] = useState<{
    impersonatorEmail: string
    targetEmail: string
    startedAt: string
  } | null>(null)

  useEffect(() => {
    const token = getToken()
    if (!token) router.push('/login')
    // Check if we're impersonating
    const info = localStorage.getItem('impersonation_info')
    if (info) {
      try {
        const parsed = JSON.parse(info)
        setImpersonationInfo({
          impersonatorEmail: parsed.impersonator_email,
          targetEmail: parsed.target_user_email,
          startedAt: parsed.started_at,
        })
      } catch {
        // ignore
      }
    }
  }, [router])

  const handleStopImpersonation = async () => {
    const token = getToken()
    if (!token) return
    try {
      await fetch(`${apiBase}/impersonation/stop-impersonation`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      })
    } catch {
      // ignore
    }
    localStorage.removeItem('impersonation_token')
    localStorage.removeItem('impersonation_info')
    setImpersonationInfo(null)
    window.location.href = '/superadmin'
  }

  const logout = () => {
    if (impersonationInfo) {
      handleStopImpersonation()
    } else {
      localStorage.removeItem('admin_token')
      localStorage.removeItem('impersonation_token')
      localStorage.removeItem('impersonation_info')
      router.push('/login')
    }
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome, active: true },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Pagos', href: '/admin/payments', icon: IconDollarSign },
    { label: 'Prescripciones', href: '/admin/prescriptions', icon: IconFileText },
    { label: 'Plantillas', href: '/doctor/templates', icon: IconClipboard },
    { label: 'Audit Logs', href: '/admin/audit-logs', icon: IconShield },
    { label: 'Monitorización', href: '/admin/monitoring', icon: IconActivity },
  ]

  const quickActions = [
    {
      title: 'Personal',
      description: 'Altas, roles, especialidad, activar/desactivar',
      href: '/it/medical-professionals',
      icon: <IconUsers className="w-6 h-6" />,
      color: 'bg-brand-50 text-brand-600',
    },
    {
      title: 'Pacientes',
      description: 'Listado y búsqueda por nombre/email',
      href: '/admin/patients',
      icon: <IconUsers className="w-6 h-6" />,
      color: 'bg-success-50 text-success-600',
    },
    {
      title: 'Consultas',
      description: 'Citas por día, reasignación, estado',
      href: '/admin/consultations',
      icon: <IconCalendar className="w-6 h-6" />,
      color: 'bg-warning-50 text-warning-600',
    },
    {
      title: 'Pagos',
      description: 'Transacciones, cobros y pendientes',
      href: '/admin/payments',
      icon: <IconDollarSign className="w-6 h-6" />,
      color: 'bg-brand-50 text-brand-600',
    },
    {
      title: 'Prescripciones',
      description: 'Recetas electrónicas y medicamentos',
      href: '/admin/prescriptions',
      icon: <IconFileText className="w-6 h-6" />,
      color: 'bg-success-50 text-success-600',
    },
    {
      title: 'Plantillas clínicas',
      description: 'Plantillas de historia clínica reutilizables',
      href: '/doctor/templates',
      icon: <IconClipboard className="w-6 h-6" />,
      color: 'bg-brand-50 text-brand-600',
    },
    {
      title: 'Audit Logs',
      description: 'Registro de auditoría RGPD',
      href: '/admin/audit-logs',
      icon: <IconShield className="w-6 h-6" />,
      color: 'bg-warning-50 text-warning-600',
    },
    {
      title: 'Monitorización',
      description: 'Métricas del sistema y uso',
      href: '/admin/monitoring',
      icon: <IconActivity className="w-6 h-6" />,
      color: 'bg-danger-50 text-danger-600',
    },
  ]

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Gestión operativa"
      navItems={navItems}
      onLogout={logout}
      impersonationBanner={impersonationInfo ? {
        impersonatorEmail: impersonationInfo.impersonatorEmail,
        targetEmail: impersonationInfo.targetEmail,
        startedAt: impersonationInfo.startedAt,
        onStop: handleStopImpersonation,
      } : undefined}
      rightActions={
        <Link href="/" className="text-sm text-surface-600 hover:text-surface-900 transition-colors">
          Inicio
        </Link>
      }
    >
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {quickActions.map((action) => (
          <Link key={action.href} href={action.href}>
            <Card className="hover:shadow-md transition-shadow cursor-pointer h-full">
              <div className={`w-12 h-12 rounded-xl ${action.color} flex items-center justify-center mb-4`}>
                {action.icon}
              </div>
              <h3 className="text-base font-semibold text-surface-900">{action.title}</h3>
              <p className="text-sm text-surface-500 mt-1">{action.description}</p>
            </Card>
          </Link>
        ))}
      </div>
    </SidebarLayout>
  )
}
