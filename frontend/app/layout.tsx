import './globals.css'
import '@livekit/components-styles'
import CookieBanner from '@/components/CookieBanner'
import RouteAuthGuard from '@/components/auth/RouteAuthGuard'
import { ConfirmHost } from '@/components/ui/confirm'
import { ThemeProvider } from '@/lib/useTheme'
import type { Metadata } from 'next'

// Use system fonts instead of Google Fonts to work offline
const fontClass = 'font-sans'

export const metadata: Metadata = {
  title: 'Telemed — Plataforma de Telemedicina',
  description: 'Plataforma segura de telemedicina para profesionales sanitarios',
  icons: {
    icon: '/favicon.svg',
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="es" suppressHydrationWarning>
      <body className={`${fontClass} bg-surface-50 text-surface-900 dark:bg-surface-900 dark:text-surface-100 transition-colors`}>
        <ThemeProvider>
          <main className="min-h-screen">
            <RouteAuthGuard>{children}</RouteAuthGuard>
          </main>
          <CookieBanner />
          <ConfirmHost />
        </ThemeProvider>
      </body>
    </html>
  )
}
