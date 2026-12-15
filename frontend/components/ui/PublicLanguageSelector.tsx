'use client'

import { useEffect, useState } from 'react'
import { usePathname } from 'next/navigation'
import LanguageSelector from '@/components/ui/LanguageSelector'

export default function PublicLanguageSelector() {
  const pathname = usePathname() || '/'
  const [mounted, setMounted] = useState(false)
  useEffect(() => setMounted(true), [])
  const usesSidebar = /^\/(admin|doctor|superadmin|it|account)(\/|$)/.test(pathname)
    && !pathname.endsWith('/login')

  if (!mounted) return null

  if (usesSidebar) {
    return (
      <div data-testid="public-language-selector" className="fixed bottom-16 right-4 z-40 rounded-lg bg-white shadow-md dark:bg-surface-900 sm:hidden">
        <LanguageSelector />
      </div>
    )
  }

  return (
    <div data-testid="public-language-selector" className="fixed bottom-16 right-4 z-40 rounded-lg bg-white shadow-md dark:bg-surface-900">
      <LanguageSelector />
    </div>
  )
}