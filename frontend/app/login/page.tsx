'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import Link from 'next/link'
import { getApiBase } from '@/lib/api'

export default function UnifiedLoginPage() {
  const router = useRouter()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  const apiBase = getApiBase()

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')

    try {
      const res = await fetch(`${apiBase}/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })

      if (!res.ok) {
        const detail = await res.text()
        throw new Error(detail || 'Credenciales inválidas')
      }

      const data = await res.json()
      console.log('Login response:', data) // Debug log
      const { access_token, dashboard_url } = data

      if (!dashboard_url) {
        console.error('dashboard_url is undefined:', data)
        throw new Error('No se pudo determinar el dashboard correspondiente')
      }

      // Store token in appropriate storage based on dashboard
      if (dashboard_url.startsWith('/admin')) {
        localStorage.setItem('admin_token', access_token)
      } else if (dashboard_url.startsWith('/doctor')) {
        localStorage.setItem('doctor_token', access_token)
      } else if (dashboard_url.startsWith('/it')) {
        localStorage.setItem('it_token', access_token)
      } else {
        // Default fallback
        localStorage.setItem('default_token', access_token)
      }

      // Redirect to the appropriate dashboard
      router.push(dashboard_url)
    } catch (e: any) {
      setError(e?.message || 'Error al iniciar sesión')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex">
      {/* Left panel - branding */}
      <div className="hidden lg:flex lg:w-1/2 bg-surface-900 relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-brand-900 via-surface-900 to-surface-950" />
        <div className="absolute inset-0 opacity-10">
          <div className="absolute top-1/4 left-1/4 w-96 h-96 bg-brand-500 rounded-full blur-3xl" />
          <div className="absolute bottom-1/4 right-1/4 w-64 h-64 bg-brand-400 rounded-full blur-3xl" />
        </div>
        <div className="relative z-10 flex flex-col justify-between p-12 w-full">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
              <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-xl font-semibold text-white">Telemed</span>
          </div>
          <div>
            <h2 className="text-3xl font-bold text-white leading-tight">
              Telemedicina profesional
              <br />segura y eficiente
            </h2>
            <p className="mt-4 text-surface-400 text-lg max-w-md">
              Plataforma integral para clínicas y profesionales de la salud con cumplimiento RGPD.
            </p>
          </div>
          <div className="flex items-center gap-6 text-sm text-surface-500">
            <div className="flex items-center gap-2">
              <svg className="w-4 h-4 text-success-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="20,6 9,17 4,12" />
              </svg>
              Datos encriptados
            </div>
            <div className="flex items-center gap-2">
              <svg className="w-4 h-4 text-success-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <polyline points="20,6 9,17 4,12" />
              </svg>
              RGPD compliant
            </div>
          </div>
        </div>
      </div>

      {/* Right panel - form */}
      <div className="flex-1 flex items-center justify-center px-6 bg-white">
        <div className="w-full max-w-md">
          {/* Mobile logo */}
          <div className="lg:hidden flex items-center gap-3 mb-8">
            <div className="w-10 h-10 bg-brand-600 rounded-xl flex items-center justify-center">
              <svg className="w-6 h-6 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-xl font-semibold text-surface-900">Telemed</span>
          </div>

          <div className="mb-8">
            <h1 className="text-2xl font-bold text-surface-900">Iniciar sesión</h1>
            <p className="mt-2 text-sm text-surface-500">
              Accede a tu panel. Se redirigirá según tu rol.
            </p>
          </div>

          {error && (
            <div className="mb-6 px-4 py-3 bg-danger-50 border border-danger-200 rounded-lg text-sm text-danger-700">
              {error}
            </div>
          )}

          <form onSubmit={handleLogin} className="space-y-5">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1.5">
                Email
              </label>
              <input
                type="email"
                required
                className="w-full px-3 py-2.5 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-colors"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="tu@email.com"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1.5">
                Contraseña
              </label>
              <input
                type="password"
                required
                className="w-full px-3 py-2.5 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 transition-colors"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full bg-brand-600 text-white py-2.5 rounded-lg text-sm font-medium hover:bg-brand-700 disabled:opacity-50 transition-colors"
            >
              {loading ? 'Iniciando sesión...' : 'Iniciar sesión'}
            </button>
          </form>

          <div className="mt-8 text-center">
            <Link href="/" className="text-sm text-surface-500 hover:text-surface-700 transition-colors">
              ← Volver al inicio
            </Link>
          </div>

          {/* Quick links */}
          <div className="mt-8 pt-6 border-t border-surface-200">
            <p className="text-xs text-surface-400 mb-3 font-medium uppercase tracking-wider">Accesos directos</p>
            <div className="grid grid-cols-2 gap-2">
              <Link href="/superadmin/login" className="flex items-center gap-2 px-3 py-2 rounded-lg border border-surface-200 text-xs text-surface-600 hover:bg-surface-50 transition-colors">
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
                </svg>
                Superadmin
              </Link>
              <Link href="/admin/login" className="flex items-center gap-2 px-3 py-2 rounded-lg border border-surface-200 text-xs text-surface-600 hover:bg-surface-50 transition-colors">
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <rect x="4" y="2" width="16" height="20" rx="2" />
                  <path d="M9 22v-4h6v4" />
                </svg>
                Clínica
              </Link>
              <Link href="/doctor/login" className="flex items-center gap-2 px-3 py-2 rounded-lg border border-surface-200 text-xs text-surface-600 hover:bg-surface-50 transition-colors">
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                  <circle cx="20" cy="16" r="2" />
                </svg>
                Doctor
              </Link>
              <Link href="/it/login" className="flex items-center gap-2 px-3 py-2 rounded-lg border border-surface-200 text-xs text-surface-600 hover:bg-surface-50 transition-colors">
                <svg className="w-3.5 h-3.5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                  <circle cx="12" cy="12" r="3" />
                  <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33" />
                </svg>
                IT Admin
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
