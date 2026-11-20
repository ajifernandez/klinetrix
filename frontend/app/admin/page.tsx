'use client'

import Link from 'next/link'
import { useEffect } from 'react'
import { useRouter } from 'next/navigation'
import SidebarLayout from '@/components/ui/layout'
import { Card } from '@/components/ui/components'
import {
  IconUsers,
  IconCalendar,
  IconSettings,
  IconHome,
} from '@/components/ui/icons'

export default function AdminHomePage() {
  const router = useRouter()

  useEffect(() => {
    const token = localStorage.getItem('admin_token')
    if (!token) router.push('/')
  }, [router])

  const logout = () => {
    localStorage.removeItem('admin_token')
    router.push('/')
  }

  const navItems = [
    { label: 'Dashboard', href: '/admin', icon: IconHome },
    { label: 'Personal', href: '/it/medical-professionals', icon: IconUsers },
    { label: 'Pacientes', href: '/admin/patients', icon: IconUsers },
    { label: 'Consultas', href: '/admin/consultations', icon: IconCalendar },
    { label: 'Configuración', href: '/admin', icon: IconSettings },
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
      title: 'Citas / Consultas',
      description: 'Lista por día, reasignación, estado',
      href: '/admin/consultations',
      icon: <IconCalendar className="w-6 h-6" />,
      color: 'bg-warning-50 text-warning-600',
    },
  ]

  return (
    <SidebarLayout
      title="Administración Clínica"
      subtitle="Gestión operativa"
      navItems={navItems}
      onLogout={logout}
      rightActions={
        <Link href="/" className="text-sm text-surface-600 hover:text-surface-900 transition-colors">
          Inicio
        </Link>
      }
    >
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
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
