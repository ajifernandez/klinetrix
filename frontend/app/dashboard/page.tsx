'use client'

import { useEffect } from 'react'
import { Spinner } from '@/components/ui/components'
import { useSession } from '@/lib/session'

/** Legacy URL: send each user to the home of their role. */
export default function DashboardRedirect() {
  const { session } = useSession()
  useEffect(() => { if (session) window.location.replace(session.home) }, [session])
  return <Spinner label="Redirigiendo…" />
}
