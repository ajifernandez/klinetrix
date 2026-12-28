import './globals.css'
import CookieBanner from '@/components/CookieBanner'
import BetaBanner from '@/components/ui/BetaBanner'
import RouteAuthGuard from '@/components/auth/RouteAuthGuard'
import { ConfirmHost } from '@/components/ui/confirm'
import { ThemeProvider } from '@/lib/useTheme'
import { I18nProvider } from '@/lib/i18n'
import PublicLanguageSelector from '@/components/ui/PublicLanguageSelector'
import type { Metadata } from 'next'
import { APP_BRAND_NAME, APP_DESCRIPTION, APP_PUBLIC_URL } from '@/lib/brand'

// Use system fonts instead of Google Fonts to work offline
const fontClass = 'font-sans'

export const metadata: Metadata = {
  metadataBase: new URL(APP_PUBLIC_URL),
  title: {
    default: APP_DESCRIPTION,
    template: `%s | ${APP_BRAND_NAME}`,
  },
  description: APP_DESCRIPTION,
  openGraph: {
    type: 'website',
    locale: 'es_ES',
    url: APP_PUBLIC_URL,
    siteName: APP_BRAND_NAME,
    title: APP_DESCRIPTION,
    description: APP_DESCRIPTION,
  },
  manifest: '/manifest.json',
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
        <I18nProvider>
          <ThemeProvider>
            <main className="min-h-screen">
              <BetaBanner />
              <RouteAuthGuard>{children}</RouteAuthGuard>
            </main>
            <PublicLanguageSelector />
            <CookieBanner />
            <ConfirmHost />
          </ThemeProvider>
        </I18nProvider>
      </body>
    </html>
  )
}
