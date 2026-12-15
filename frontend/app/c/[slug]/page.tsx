'use client'

import { useParams } from 'next/navigation'
import Link from 'next/link'
import { useEffect, useState } from 'react'
import { Badge, Button, Card, Spinner } from '@/components/ui/components'
import { IconStethoscope } from '@/components/ui/icons'
import { getApiBase, money } from '@/lib/api'
import { LocalizedTree, useI18n } from '@/lib/i18n'

export default function ClinicPublicPage() {
  useI18n()
  const { slug } = useParams() as { slug: string }
  const [c, setC] = useState<any>(null)
  const [missing, setMissing] = useState(false)
  useEffect(() => { fetch(`${getApiBase()}/public/c/${slug}`).then((r) => (r.ok ? r.json() : Promise.reject())).then(setC).catch(() => setMissing(true)) }, [slug])
  if (missing) return <LocalizedTree><div className="min-h-screen flex items-center justify-center text-surface-500">Clínica no encontrada</div></LocalizedTree>
  if (!c) return <Spinner />
  return (
    <LocalizedTree>
    <div className="min-h-screen bg-surface-50">
      <header className="bg-white border-b border-surface-200"><div className="max-w-4xl mx-auto px-6 h-16 flex items-center justify-between">
        <div className="flex items-center gap-3">{c.logo_url ? <img src={c.logo_url} alt="" className="w-9 h-9 object-contain" /> : <div className="w-9 h-9 bg-brand-600 rounded-lg flex items-center justify-center"><IconStethoscope className="w-5 h-5 text-white" /></div>}<span className="text-lg font-semibold text-surface-900">{c.name}</span></div>
        <div className="flex gap-2">{c.portal && <Link href="/portal"><Button variant="secondary" size="sm">Mi portal</Button></Link>}{c.booking && <Link href={`/booking?clinic=${c.slug}`}><Button size="sm">Pedir cita</Button></Link>}</div>
      </div></header>
      <main className="max-w-4xl mx-auto px-6 py-10 space-y-8">
        <section className="grid md:grid-cols-3 gap-4 text-sm">
          <Card><div className="text-xs uppercase text-surface-500">Dirección</div><div className="mt-1 text-surface-800">{c.address || '—'}</div></Card>
          <Card><div className="text-xs uppercase text-surface-500">Contacto</div><div className="mt-1 text-surface-800">{c.phone || ''}<br />{c.email || ''}</div></Card>
          <Card><div className="text-xs uppercase text-surface-500">Horario</div><div className="mt-1 text-surface-800">{c.hours}</div></Card>
        </section>
        {c.services.length > 0 && <section><h2 className="text-lg font-semibold text-surface-900 mb-3">Servicios y tarifas</h2>
          <div className="grid sm:grid-cols-2 gap-3">{c.services.map((s: any) => (
            <Card key={s.name}><div className="flex justify-between gap-3"><div><div className="font-medium text-surface-900">{s.name}</div><div className="text-xs text-surface-500">{s.duration} min</div></div><div className="text-right"><div className="font-semibold">{money(s.price)}</div>{s.first_visit_discount_pct > 0 && <Badge variant="success">{s.first_visit_discount_pct === 100 ? 'Primera visita gratis' : `Primera visita -${s.first_visit_discount_pct}%`}</Badge>}</div></div></Card>))}</div></section>}
        {c.team.length > 0 && <section><h2 className="text-lg font-semibold text-surface-900 mb-3">Nuestro equipo</h2>
          <div className="grid sm:grid-cols-3 gap-3">{c.team.map((t: any) => (<Card key={t.name}><div className="w-10 h-10 rounded-full bg-brand-100 text-brand-700 font-semibold flex items-center justify-center">{t.name?.[0]}</div><div className="mt-2 font-medium text-surface-900">{t.name}</div><div className="text-xs text-surface-500">{t.specialty || 'Medicina general'}</div></Card>))}</div></section>}
        <p className="text-xs text-surface-400 text-center"><Link href="/privacidad" className="underline">Privacidad</Link> · <Link href="/terminos" className="underline">Términos</Link></p>
      </main>
    </div>
    </LocalizedTree>
  )
}
