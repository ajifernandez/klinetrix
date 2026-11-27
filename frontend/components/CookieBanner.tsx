'use client'

import { useEffect, useState } from 'react'
import Link from 'next/link'

/** Technical cookies only (session). The banner informs and records the user has seen it. */
export default function CookieBanner() {
  const [show, setShow] = useState(false)
  useEffect(() => { setShow(!localStorage.getItem('cookies_ack')) }, [])
  if (!show) return null
  return (
    <div role="region" aria-label="Aviso de cookies" className="fixed bottom-0 inset-x-0 z-50 bg-surface-900 text-surface-100 text-xs sm:text-sm px-3 py-2 sm:px-4 sm:py-3 flex flex-wrap items-center justify-center gap-x-3 gap-y-1.5">
      <span>Solo usamos almacenamiento técnico para tu sesión. Sin cookies publicitarias ni de seguimiento.</span>
      <Link href="/privacidad" className="underline">Más información</Link>
      <button className="px-3 py-1.5 rounded-md bg-brand-600 hover:bg-brand-700 text-white" onClick={() => { localStorage.setItem('cookies_ack', '1'); setShow(false) }}>Entendido</button>
    </div>
  )
}
