import './globals.css'
import CookieBanner from '@/components/CookieBanner'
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
    <html lang="en">
      <body className={inter.className}>
        <main className="min-h-screen bg-surface-50 text-surface-900">
            {children}
        </main>
        <CookieBanner />
      </body>
    </html>
  )
}
