'use client'

import { usePathname } from 'next/navigation'
import LanguageSelector from '@/components/ui/LanguageSelector'

export default function PublicLanguageSelector() {
  const pathname = usePathname() || '/'
  const usesSidebar = /^\/(admin|doctor|superadmin|it|account)(\/|$)/.test(pathname)
    && !pathname.endsWith('/login')

  if (usesSidebar) {
    return (
      <div className="fixed bottom-16 right-4 z-40 rounded-lg bg-white shadow-md dark:bg-surface-900 sm:hidden">
        <LanguageSelector />
      </div>
    )
  }

  return (
    <div className="fixed bottom-16 right-4 z-40 rounded-lg bg-white shadow-md dark:bg-surface-900">
      <LanguageSelector />
    </div>
  )
}