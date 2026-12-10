'use client'

import { usePathname, useRouter } from 'next/navigation'
import { useEffect, useState } from 'react'
import { api, clearSession, getToken } from '@/lib/api'

const PUBLIC_PATHS = new Set([
  '/',
  '/contact',
  '/login',
  '/signup',
  '/forgot-password',
  '/reset-password',
  '/status',
  '/privacidad',
  '/terminos',
  '/booking',
  '/booking/confirm',  // opened from the verification email, no account
  '/reserva',
  '/waiting-room',  // patients arrive with a token link, no account
  '/video-room',    // backend validates patient capability links and issues short-lived media credentials
  '/portal',
  '/portal/verify',
  '/portal/home',
  '/invitations/accept',
  '/admin/login',
  '/doctor/login',
  '/it/login',
  '/superadmin/login',
])

function isPublicPath(pathname: string) {
  const path = pathname === '/' ? '/' : pathname.replace(/\/+$/, '')
  return PUBLIC_PATHS.has(path) || /^\/c\/[^/]+$/.test(path)
}

export default function RouteAuthGuard({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || '/'
  const router = useRouter()
  const [verified, setVerified] = useState<{ pathname: string; token: string } | null>(null)
  const [failedPath, setFailedPath] = useState<string | null>(null)
  const [retry, setRetry] = useState(0)
  const token = getToken()
  const publicPath = isPublicPath(pathname)

  useEffect(() => {
    if (publicPath) return

    let active = true
    const currentToken = getToken()
    if (!currentToken) {
      clearSession()
      router.replace('/login')
      return () => { active = false }
    }

    setFailedPath(null)
    api<any>('/auth/me')
      .then((currentUser) => {
        if (!active) return
        if (pathname.startsWith('/superadmin') && !currentUser.is_superuser) {
          router.replace(currentUser.home || '/admin')
          return
        }
        setVerified({ pathname, token: currentToken })
      })
      .catch(() => {
        if (!active) return
        if (!getToken()) router.replace('/login')
        else setFailedPath(pathname)
      })

    return () => { active = false }
  }, [pathname, publicPath, retry, router])

  if (publicPath) return children

  if (failedPath === pathname && token) {
    return (
      <div role="alert" className="flex min-h-[40vh] flex-col items-center justify-center gap-3 px-6 text-center">
        <p className="text-sm text-surface-600">No se pudo verificar la sesión. Comprueba tu conexión e inténtalo de nuevo.</p>
        <button
          type="button"
          onClick={() => setRetry((value) => value + 1)}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700"
        >
          Reintentar
        </button>
      </div>
    )
  }

  if (!token || verified?.pathname !== pathname || verified.token !== token) {
    return (
      <div role="status" aria-label="Comprobando sesión" className="flex min-h-[40vh] items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </div>
    )
  }

  return children
}