import './globals.css'
import CookieBanner from '@/components/CookieBanner'
import { ThemeProvider } from '@/lib/useTheme'
import type { Metadata } from 'next'
import { Inter } from 'next/font/google'

const inter = Inter({ subsets: ['latin'] })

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
    <html lang="en" suppressHydrationWarning>
      <body className={`${inter.className} bg-surface-50 text-surface-900 dark:bg-surface-900 dark:text-surface-100 transition-colors`}>
        <ThemeProvider>
          <main className="min-h-screen">
            {children}
          </main>
          <CookieBanner />
        </ThemeProvider>
      </body>
    </html>
  )
}
