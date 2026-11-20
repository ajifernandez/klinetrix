'use client'

import { useEffect } from 'react'
import { useRouter } from 'next/navigation'

export default function SuperadminLoginRedirect() {
  const router = useRouter()

  useEffect(() => {
    router.replace('/login')
  }, [router])

  return null
}
