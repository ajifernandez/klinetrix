'use client'

import Link from 'next/link'
import { useState, useEffect } from 'react'
import { getApiBase } from '@/lib/api'
import { IconArrowRight, IconCalendar, IconCheck, IconChevronRight, IconClock, IconUsers } from '@/components/ui/icons'

type PublicAddon = {
  code: string
  name: string
  description: string | null
  monthly_price: number
  pricing_model: string
  included_units: number
  unit_price: number
  unit_label: string | null
}

export default function Home() {
  const [openFaq, setOpenFaq] = useState<number | null>(null)
  const [quoteDoctors, setQuoteDoctors] = useState(3)
  const [quoteWorkstations, setQuoteWorkstations] = useState(2)
  const [addonCatalog, setAddonCatalog] = useState<PublicAddon[] | null>(null)
  const [catalogLoading, setCatalogLoading] = useState(true)

  useEffect(() => {
    let active = true
    fetch(`${getApiBase()}/addons/catalog`)
      .then((response) => {
        if (!response.ok) throw new Error('No se pudo cargar el catálogo')
        return response.json()
      })
      .then((items: PublicAddon[]) => { if (active) setAddonCatalog(items) })
      .catch(() => { if (active) setAddonCatalog([]) })
      .finally(() => { if (active) setCatalogLoading(false) })
    return () => { active = false }
  }, [])

  const features = [
    {
      title: 'Agenda inteligente',
      desc: 'Gestiona la agenda y añade reserva online o recordatorios por WhatsApp solo si los necesitas.',
      icon: (
        <><rect x="3" y="4" width="18" height="18" rx="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></>
      ),
    },
    {
      title: 'Historia clínica en segundos',
      desc: 'Templates reutilizables, recetas electrónicas y notas clínicas para mantener la información organizada.',
      icon: (
        <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14,2 14,8 20,8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /></>
      ),
    },
    {
      title: 'Videoconsulta en validación',
      desc: 'La videoconsulta no está disponible para contratación en esta beta mientras completamos las pruebas de audio y vídeo desde redes externas.',
      icon: (
        <><path d="M23 7l-7 5 7 5V7z" /><rect x="1" y="5" width="15" height="14" rx="2" /></>
      ),
    },
    {
      title: 'Facturación clínica',
      desc: 'Gestiona facturas de pacientes y copagos y registra los cobros. No ofrecemos una pasarela ni conexión automática con aseguradoras.',
      icon: (
        <><line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" /></>
      ),
    },
    {
      title: 'Portal del paciente',
      desc: 'Actívalo como add-on para que tus pacientes accedan a citas, recetas y documentos desde el navegador.',
      icon: (
        <><rect x="4" y="2" width="16" height="20" rx="2" /><path d="M9 22v-4h6v4" /></>
      ),
    },
    {
      title: 'Acceso y trazabilidad',
      desc: 'Controles de acceso por usuario, registro de acciones clínicas y gestión del consentimiento.',
      icon: (
        <><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" /></>
      ),
    },
  ]

  const plans = [
    {
      name: 'Starter',
      price: 29,
      doctors: 2,
      workstations: 1,
      extraDoctor: 8,
      extraWorkstation: 15,
      admins: 2,
      consultations: '∞',
      storage: '10 GB',
      video: 'No disponible en beta',
      portal: 'Opcional',
      reminders: 'Email',
      billing: 'Esencial',
      support: 'Tickets',
      cta: 'Probar gratis',
      href: '/signup',
      popular: false,
    },
    {
      name: 'Professional',
      price: 59,
      doctors: 6,
      workstations: 3,
      extraDoctor: 6,
      extraWorkstation: 14,
      admins: 2,
      consultations: '∞',
      storage: '50 GB',
      video: 'No disponible en beta',
      portal: 'Opcional',
      reminders: 'Email',
      billing: 'Esencial',
      support: 'Tickets',
      cta: 'Probar gratis',
      href: '/signup',
      popular: true,
    },
    {
      name: 'Business',
      price: 119,
      doctors: 12,
      workstations: 6,
      extraDoctor: 5,
      extraWorkstation: 13,
      admins: 2,
      consultations: '∞',
      storage: '200 GB',
      video: 'No disponible en beta',
      portal: 'Opcional',
      reminders: 'Email',
      billing: 'Esencial',
      support: 'Tickets',
      cta: 'Contactar ventas',
      href: '/contact',
      popular: false,
    },
  ]
  const quotes = plans.map((plan) => ({
    ...plan,
    total: plan.price
      + Math.max(0, quoteDoctors - plan.doctors) * plan.extraDoctor
      + Math.max(0, quoteWorkstations - plan.workstations) * plan.extraWorkstation,
  })).sort((a, b) => a.total - b.total)

  const included = [
    'Historial clínico electrónico con templates',
    'Recetas electrónicas',
    'Agenda y gestión de citas',
    'Herramientas de privacidad y gestión de consentimientos',
    'Actualizaciones incluidas',
    'Sin costes de setup ni permanencia',
  ]

  const pricingExamples = [
    {
      detail: 'Starter cubre hasta 2 profesionales y 1 puesto. Un puesto y profesional adicionales se facturan aparte.',
      name: '3 profesionales · 2 puestos',
      plan: 'Starter',
      amount: 52,
    },
    {
      detail: 'Business incluye 12 profesionales y 6 puestos. Se añaden 3 profesionales y 2 puestos.',
      name: '15 profesionales · 8 puestos',
      plan: 'Business',
      amount: 160,
    },
    {
      detail: 'El plan de entrada incluye una cuenta para el propietario y hasta 2 usuarios clínicos nominativos.',
      name: '1 profesional · 1 puesto',
      plan: 'Starter',
      amount: 29,
    },
  ]

  const faqs = [
    {
      q: '¿Necesito tarjeta de crédito para probar?',
      a: 'No. Tienes 14 días para probar el plan Professional y los add-ons disponibles. Sin tarjeta ni compromiso.',
    },
    {
      q: '¿Puedo migrar mis datos desde otro software?',
      a: 'La importación disponible cubre pacientes y consultas CSV. Podemos revisar el formato y el volumen antes de cotizar una puesta en marcha asistida; no es una migración universal de historias clínicas.',
    },
    {
      q: '¿Mis datos están seguros?',
      a: 'Telemed incluye acceso por roles, aislamiento entre clínicas, consentimientos, exportación y registro de auditoría, y cifra los datos de identificación de los pacientes. Aún no ciframos el resto de la historia clínica a nivel de campo. Estamos en fase inicial: antes de tratar datos reales, pídenos el acuerdo de tratamiento y la ubicación de los servidores y revisa la política de privacidad.',
    },
    {
      q: '¿Qué pasa con la videoconsulta? ¿Necesito instalar algo?',
      a: 'La videoconsulta todavía no está habilitada para contratar en esta beta. La publicaremos cuando validemos audio, vídeo y reconexión desde redes externas.',
    },
    {
      q: '¿Puedo cancelar en cualquier momento?',
      a: 'Sí. Sin permanencia, sin penalizaciones. Tus datos los puedes exportar cuando quieras.',
    },
    {
      q: '¿Ofrecéis soporte en español?',
      a: 'Sí: por email y con tickets dentro de la plataforma. Somos un equipo pequeño: no ofrecemos todavía horario garantizado ni plazos de respuesta contractuales.',
    },
    {
      q: '¿Cumple con VeriFactu?',
      a: 'Telemed permite gestionar facturas clínicas. No contrates basándote en una promesa de conformidad VeriFactu: confirma con nosotros el alcance y estado de certificación aplicable a tu caso.',
    },
  ]

  const painPoints = [
    'Las ausencias sin aviso dejan huecos difíciles de reasignar',
    'La gestión de facturas y el seguimiento de citas te obliga a cambiar entre herramientas',
    'Necesitas ajustar el coste a los puestos compartidos y mantener una cuenta por profesional',
    'Las notas repetidas añaden trabajo en cada historia clínica',
    'Consultar los ingresos y la actividad de la clínica requiere reunir información de varios sitios',
  ]

  const addons = addonCatalog || []
  const addonByCode = new Map(addons.map((addon) => [addon.code, addon]))
  const bookingAddon = addonByCode.get('online_booking')
  const portalAddon = addonByCode.get('patient_portal')
  const whatsappAddon = addonByCode.get('whatsapp_reminders')
  const euro = (amount: number) => new Intl.NumberFormat('es-ES', {
    style: 'currency', currency: 'EUR', maximumFractionDigits: 2,
  }).format(amount)
  const addonPriceDetails = (addon: PublicAddon) => {
    if (addon.pricing_model === 'metered') {
      return `${euro(addon.monthly_price)} / mes · ${addon.included_units} ${addon.unit_label || 'unidades'} incluidos; después ${euro(addon.unit_price)} / ${(addon.unit_label || 'unidad').replace(/s$/, '')}`
    }
    if (addon.pricing_model === 'per_user') return `${euro(addon.monthly_price)} / mes por usuario`
    if (addon.pricing_model === 'per_unit') return `${euro(addon.monthly_price)} / mes por unidad licenciada`
    return `${euro(addon.monthly_price)} / mes por clínica`
  }

  return (
    <div className="min-h-screen bg-white">
      <a href="#main-content" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-md focus:bg-white focus:px-4 focus:py-3 focus:text-brand-800 focus:shadow-lg">
        Saltar al contenido
      </a>
      {/* Schema.org JSON-LD */}
      <script
        type="application/ld+json"
        dangerouslySetInnerHTML={{
          __html: JSON.stringify({
            "@context": "https://schema.org",
            "@type": "SoftwareApplication",
            name: "Telemed",
            applicationCategory: "HealthApplication",
            operatingSystem: "Web",
            offers: {
              "@type": "Offer",
              price: "29",
              priceCurrency: "EUR",
            },
          }),
        }}
      />

      {/* Navigation */}
      <nav aria-label="Navegación principal" className="border-b border-surface-200">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-lg font-semibold text-surface-900">Telemed</span>
          </div>
          <div className="flex items-center gap-2 sm:gap-4">
            <Link href="/portal" className="hidden text-sm text-surface-600 transition-colors hover:text-surface-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none md:inline-flex">
              Soy paciente
            </Link>
            <Link href="/login" className="text-sm text-surface-600 transition-colors hover:text-surface-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none">
              Iniciar sesión
            </Link>
            <Link
              href="/signup"
              className="inline-flex items-center rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white transition-colors hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
            >
              Probar 14 días
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section id="main-content" className="bg-white">
        <div className="mx-auto grid max-w-7xl grid-cols-1 items-center gap-12 px-6 py-16 lg:grid-cols-[minmax(0,0.95fr)_minmax(26rem,1.05fr)] lg:gap-16 lg:py-20">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-50 text-brand-700 text-sm font-medium mb-6">
              <span className="w-2 h-2 rounded-full bg-success-500" />
              Prueba de 14 días · Sin tarjeta
            </div>
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-semibold text-surface-900 leading-tight">
              Agenda, historia clínica y cobros para clínicas con equipos compartidos.
            </h1>
            <p className="mt-6 text-lg text-surface-600 leading-relaxed max-w-2xl">
              Cada profesional accede con su propia cuenta. Configura los puestos simultáneos de tu clínica y añade módulos solo cuando los necesites.
            </p>
            <div className="mt-10 flex flex-col sm:flex-row gap-4">
              <Link
                href="/signup"
                className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-8 py-3.5 text-base font-medium text-white transition-colors hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
              >
                Probar 14 días gratis
              </Link>
              <Link
                href="/contact"
                className="inline-flex items-center justify-center rounded-lg border border-surface-300 bg-white px-8 py-3.5 text-base font-medium text-surface-700 transition-colors hover:bg-surface-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
              >
                Solicitar demo
              </Link>
            </div>
            <p className="mt-4 text-sm text-surface-500">
              Sin tarjeta · Prueba de 14 días
            </p>
          </div>
          <div className="relative mx-auto w-full max-w-xl lg:ml-auto">
            <div className="relative rounded-xl border border-surface-200 bg-white p-5 shadow-md shadow-surface-900/5 sm:p-6">
              <div className="flex items-start justify-between gap-4 border-b border-surface-100 pb-4">
                <div>
                  <p className="text-xs font-medium uppercase tracking-wide text-surface-500">Ejemplo de plan Professional</p>
                  <h2 className="mt-1 text-xl font-semibold text-surface-900">Agenda del equipo</h2>
                </div>
                <span className="inline-flex items-center gap-2 rounded-lg border border-surface-200 px-3 py-2 text-sm text-surface-600">
                  <IconCalendar className="h-4 w-4 text-brand-700" aria-hidden="true" />
                  Agenda demo
                </span>
              </div>

              <div className="mt-5 grid grid-cols-2 gap-3">
                <div className="flex items-center gap-3 rounded-xl bg-surface-50 p-3">
                  <IconUsers className="h-5 w-5 shrink-0 text-brand-700" aria-hidden="true" />
                  <div>
                    <p className="text-lg font-semibold tabular-nums text-surface-900">6</p>
                    <p className="text-xs text-surface-500">profesionales</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 rounded-xl bg-surface-50 p-3">
                  <IconClock className="h-5 w-5 shrink-0 text-brand-700" aria-hidden="true" />
                  <div>
                    <p className="text-lg font-semibold tabular-nums text-surface-900">3</p>
                    <p className="text-xs text-surface-500">puestos simultáneos</p>
                  </div>
                </div>
              </div>

              <div className="mt-6 space-y-3" role="img" aria-label="Vista ilustrativa de una agenda con dos consultas ficticias y un hueco disponible">
                <div className="grid grid-cols-[3.5rem_1fr] items-start gap-3">
                  <span className="pt-3 text-xs font-medium tabular-nums text-surface-500">09:00</span>
                  <div className="rounded-lg border-l-2 border-brand-600 bg-brand-50 px-3 py-2.5">
                    <p className="text-sm font-medium text-surface-900">Consulta reservada</p>
                    <p className="mt-0.5 text-xs text-surface-600">30 min · Profesional 1</p>
                  </div>
                </div>
                <div className="grid grid-cols-[3.5rem_1fr] items-start gap-3">
                  <span className="pt-3 text-xs font-medium tabular-nums text-surface-500">10:00</span>
                  <div className="rounded-lg border-l-2 border-brand-600 bg-brand-50 px-3 py-2.5">
                    <p className="text-sm font-medium text-surface-900">Consulta reservada</p>
                    <p className="mt-0.5 text-xs text-surface-600">45 min · Profesional 2</p>
                  </div>
                </div>
                <div className="grid grid-cols-[3.5rem_1fr] items-start gap-3">
                  <span className="pt-3 text-xs font-medium tabular-nums text-surface-500">11:00</span>
                  <div className="rounded-lg border-l-2 border-surface-300 bg-surface-50 px-3 py-2.5">
                    <p className="text-sm font-medium text-surface-700">Hueco disponible</p>
                    <p className="mt-0.5 text-xs text-surface-500">30 min</p>
                  </div>
                </div>
              </div>
              <p className="mt-4 text-xs text-surface-500">Vista ilustrativa · datos ficticios</p>
            </div>
            <div aria-hidden="true" className="pointer-events-none absolute -right-3 -top-3 -z-10 h-24 w-24 rounded-xl border border-brand-100 bg-surface-50 sm:-right-5 sm:-top-5" />
          </div>
        </div>
      </section>

      {/* Pain Points */}
      <section className="max-w-7xl mx-auto px-6 py-16 lg:py-20">
        <div className="max-w-3xl mx-auto text-center mb-10">
          <h2 className="text-3xl font-semibold leading-tight text-surface-900">¿Te suena familiar?</h2>
          <p className="mt-3 text-surface-600">
            Son situaciones habituales en la gestión diaria de una clínica.
          </p>
        </div>
        <div className="mx-auto grid max-w-5xl grid-cols-1 gap-x-10 gap-y-5 md:grid-cols-2">
          {painPoints.map((pain, i) => (
            <div key={i} className="flex items-start gap-3 border-l border-surface-300 py-2 pl-4">
              <span aria-hidden="true" className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-surface-400" />
              <p className="text-base leading-relaxed text-surface-700">{pain}</p>
            </div>
          ))}
        </div>
        <p className="text-center mt-8 text-base sm:text-lg font-medium leading-relaxed text-surface-900">
          Telemed reúne agenda, historia clínica y cobros; puedes añadir módulos opcionales cuando aporten valor a tu equipo.
        </p>
      </section>

      {/* Features */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-16 lg:py-20">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-semibold leading-tight text-surface-900">Herramientas para la gestión clínica diaria</h2>
            <p className="mt-3 text-surface-600 max-w-2xl mx-auto">
              Agenda, historia clínica, cobros y acceso individual para cada profesional, con módulos opcionales.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-5 md:grid-cols-2 lg:grid-cols-4">
            {features.map((f, i) => (
              <div key={i} className={`rounded-xl border border-surface-200 bg-white p-6 ${i < 2 ? 'lg:col-span-2' : ''}`}>
                <div className="w-10 h-10 rounded-lg bg-surface-100 flex items-center justify-center mb-4">
                  <svg aria-hidden="true" className="w-5 h-5 text-brand-700" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                    {f.icon}
                  </svg>
                </div>
                <h3 className="text-lg font-semibold text-surface-900 mb-2">{f.title}</h3>
                <p className="text-base text-surface-600 leading-relaxed">{f.desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing */}
      <section className="max-w-7xl mx-auto px-6 py-16 lg:py-20">
        <div className="text-center mb-10">
          <h2 className="text-3xl font-semibold leading-tight text-surface-900">Planes según el tamaño de tu equipo</h2>
          <p className="mt-3 text-surface-600 max-w-2xl mx-auto">
            Pagas por capacidad simultánea y profesionales con cuenta propia. Los add-ons son opcionales; precios mensuales sin IVA.
          </p>
        </div>

        <div className="grid grid-cols-1 items-stretch gap-5 md:grid-cols-3">
          {plans.map((plan, i) => (
            <div
              key={i}
              className={`flex h-full flex-col rounded-xl border p-6 sm:p-8 ${
                plan.popular
                  ? 'border-brand-600 shadow-md ring-1 ring-brand-600'
                  : 'border-surface-200'
              } bg-white`}
            >
              <div className="mb-3 flex min-h-8 items-center justify-between gap-2">
                <h3 className="text-xl font-semibold text-surface-900">{plan.name}</h3>
                {plan.popular && <span className="rounded-full bg-brand-50 px-3 py-1 text-xs font-medium text-brand-800">Más popular</span>}
              </div>
              <div className="mt-4 flex items-baseline gap-1">
                <span className="text-4xl font-semibold tabular-nums text-surface-900">
                  {euro(plan.price)}
                </span>
                <span className="text-surface-500">/mes</span>
              </div>
              <ul className="mt-6 flex-1 space-y-3 text-[15px] leading-6 text-surface-700">
                <li><strong>{plan.workstations}</strong> puestos de acceso simultáneo</li>
                <li><strong>{plan.doctors}</strong> profesionales con cuenta nominativa</li>
                <li><strong>{plan.admins}</strong> usuarios administrativos + propietario</li>
                <li>Administrativo extra: <strong>{euro(5)}/mes</strong></li>
                <li>Profesional extra: <strong>{euro(plan.extraDoctor)}/mes</strong></li>
                <li>Puesto extra: <strong>{euro(plan.extraWorkstation)}/mes</strong></li>
                <li>Consultas: <strong>{plan.consultations}</strong></li>
                <li>Almacenamiento: <strong>{plan.storage}</strong></li>
                <li>Videoconsulta: <strong>{plan.video}</strong></li>
                <li>Portal paciente: <strong>{plan.portal}</strong></li>
                <li>Recordatorios: <strong>{plan.reminders}</strong></li>
                <li>Facturación: <strong>{plan.billing}</strong></li>
                <li>Soporte: <strong>{plan.support}</strong></li>
              </ul>
              <Link
                href={plan.href}
                className={`mt-8 block rounded-lg px-6 py-3 text-center text-base font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none ${
                  plan.popular
                    ? 'bg-brand-600 text-white hover:bg-brand-700'
                    : 'bg-surface-100 text-surface-700 hover:bg-surface-200'
                }`}
              >
                {plan.cta}
              </Link>
            </div>
          ))}
        </div>

        <div className="mt-10 max-w-4xl mx-auto rounded-xl border border-surface-200 bg-surface-50 p-5 sm:p-6">
          <div className="text-center">
            <h3 className="text-lg font-semibold text-surface-900">Estima la cuota base mensual</h3>
            <p className="mt-1 text-sm text-surface-600">Compara el tamaño del equipo con los accesos simultáneos que necesitas.</p>
          </div>
          <div className="mt-5 grid grid-cols-1 sm:grid-cols-2 gap-4 max-w-xl mx-auto">
            <label className="text-sm text-surface-700">Profesionales clínicos
              <input type="number" min={1} max={500} value={quoteDoctors} onChange={(e) => setQuoteDoctors(Math.max(1, Number(e.target.value)))} className="mt-1 w-full rounded-md border border-surface-300 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600" />
            </label>
            <label className="text-sm text-surface-700">Puestos simultáneos
              <input type="number" min={1} max={500} value={quoteWorkstations} onChange={(e) => setQuoteWorkstations(Math.max(1, Number(e.target.value)))} className="mt-1 w-full rounded-md border border-surface-300 bg-white px-3 py-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600" />
            </label>
          </div>
          <div className="mt-5 grid grid-cols-1 sm:grid-cols-3 gap-3">
            {quotes.map((plan, index) => (
              <div key={plan.name} className={`rounded-lg border p-4 bg-white ${index === 0 ? 'border-brand-500 ring-1 ring-brand-500' : 'border-surface-200'}`}>
                <div className="flex justify-between items-center gap-2">
                  <span className="font-medium text-surface-900">{plan.name}</span>
                  {index === 0 && <span className="text-xs font-medium text-brand-700">Menor cuota estimada</span>}
                </div>
                <div className="mt-2 text-2xl font-semibold tabular-nums text-surface-900">{euro(plan.total)}<span className="text-xs font-normal text-surface-500">/mes</span></div>
                <p className="mt-1 text-xs text-surface-500">Base + extras de profesionales y puestos</p>
              </div>
            ))}
          </div>
          <p className="mt-4 text-center text-xs text-surface-500">Precios antes de IVA; no incluye add-ons ni usuarios administrativos extra (5€/mes). Puestos contractuales, sin bloqueo técnico de sesiones simultáneas.</p>
        </div>

        <div className="mt-8 max-w-6xl mx-auto">
          <h3 className="text-center text-lg font-semibold text-surface-900">Complementos con precio transparente</h3>
          <p className="mt-2 text-center text-sm text-surface-600">Precios de catálogo mensuales sin IVA; cualquier condición especial se confirma antes de activar.</p>
          {catalogLoading ? (
            <p role="status" aria-live="polite" className="mt-6 text-center text-sm text-surface-500">Cargando catálogo vigente…</p>
          ) : addonCatalog?.length ? (
            <>
              <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-2">
                {bookingAddon && portalAddon && (
                <div className="h-full rounded-xl border border-surface-200 bg-surface-50 p-5">
                  <h4 className="font-semibold text-surface-900">Pack Autoservicio del paciente</h4>
                  <p className="mt-1 text-sm text-surface-600">Reserva online + portal del paciente, en una cuota total de {euro(bookingAddon.monthly_price + portalAddon.monthly_price)}/mes.</p>
                  <Link href="/contact" className="mt-3 inline-flex items-center gap-1 rounded-sm text-sm font-medium text-brand-700 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Solicitar una prueba del pack <IconArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
                </div>
              )}
                {whatsappAddon && (
                <div className="h-full rounded-xl border border-surface-200 bg-white p-5">
                  <h4 className="font-semibold text-surface-900">{whatsappAddon.name}</h4>
                  <p className="mt-1 text-sm text-surface-600">{addonPriceDetails(whatsappAddon)}. Requiere vincular una cuenta mediante QR; funciona con automatización de WhatsApp Web, no con la API oficial de Meta.</p>
                </div>
                )}
              </div>
              <div className="mt-6 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
                {addons.map((addon) => (
                  <div key={addon.code} className="rounded-lg border border-surface-200 p-4">
                    <strong>{addon.name}</strong>
                    <p className="mt-1 text-surface-600">{addon.description}</p>
                    <p className="mt-2 font-medium text-surface-800">{addonPriceDetails(addon)}</p>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <p role="alert" className="mt-6 text-center text-sm text-surface-600">No se pudo cargar el catálogo. Solicita el precio vigente antes de contratar.</p>
          )}
          <div className="mt-4 rounded-lg border border-surface-200 bg-surface-50 p-4 text-sm text-surface-700">
            <strong>Videoconsulta:</strong> temporalmente no disponible en esta beta; se habilitará comercialmente cuando completemos las pruebas desde redes externas.
          </div>
          <div className="mt-4 rounded-lg border border-surface-200 p-4 text-sm text-surface-700">
            <strong>Puesta en marcha y migración asistida:</strong> podemos revisar un CSV de pacientes y consultas para estimar el trabajo. No es una migración universal de historias clínicas ni de archivos. <Link href="/contact" className="inline-flex items-center gap-1 font-medium text-brand-600 hover:underline">Consultar alcance <IconArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
          </div>
          <p className="mt-3 text-center text-xs text-surface-500">Los complementos publicados se incluyen durante los 14 días de prueba; al terminar, solo continúan si la clínica los contrata.</p>
        </div>

        <div className="mt-12 text-center">
          <p className="text-sm text-surface-500 mb-4">¿Gestionas varias consultas o un grupo médico? Consulta las condiciones comerciales.</p>
          <Link href="/contact" className="rounded-sm text-sm font-medium text-brand-600 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">
            <span className="inline-flex items-center gap-1">Contactar ventas <IconArrowRight className="h-4 w-4" aria-hidden="true" /></span>
          </Link>
        </div>

        <div className="mt-10 max-w-xl mx-auto">
          <p className="text-center text-sm font-medium text-surface-700 mb-3">Todos los planes incluyen:</p>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
            {included.map((item, i) => (
              <div key={i} className="flex items-center gap-2 text-sm text-surface-600">
                <IconCheck className="h-4 w-4 shrink-0 text-brand-700" aria-hidden="true" /> {item}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Pricing examples */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-16 lg:py-20">
          <div className="text-center mb-10">
            <h2 className="text-3xl font-semibold leading-tight text-surface-900">Ejemplos de cuota mensual</h2>
            <p className="mt-3 text-surface-600">Importes ilustrativos antes de IVA según el número de profesionales y puestos contratados.</p>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {pricingExamples.map((example) => (
              <div key={example.name} className="rounded-xl border border-surface-200 bg-white p-6">
                <p className="text-base leading-relaxed text-surface-700">{example.detail}</p>
                <div className="mt-4 pt-4 border-t border-surface-100">
                  <p className="text-base font-semibold text-surface-900">{example.name}</p>
                  <p className="mt-1 text-sm text-surface-500">{example.plan} · {euro(example.amount)}/mes antes de IVA</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* FAQ */}
      <section className="max-w-3xl mx-auto px-6 py-16 lg:py-20">
        <div className="text-center mb-10">
          <h2 className="text-3xl font-semibold leading-tight text-surface-900">Preguntas frecuentes</h2>
        </div>
        <div className="space-y-3">
          {faqs.map((faq, i) => (
            <div key={i} className="border border-surface-200 rounded-lg overflow-hidden">
              <button
                type="button"
                onClick={() => setOpenFaq(openFaq === i ? null : i)}
                aria-expanded={openFaq === i}
                aria-controls={`faq-answer-${i}`}
                className="flex w-full items-center justify-between p-5 text-left transition-colors hover:bg-surface-50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-brand-600"
              >
                <span id={`faq-question-${i}`} className="pr-4 text-base font-semibold text-surface-900">{faq.q}</span>
                <IconChevronRight className={`h-4 w-4 shrink-0 text-surface-500 transition-transform motion-reduce:transition-none ${openFaq === i ? '-rotate-90' : 'rotate-90'}`} aria-hidden="true" />
              </button>
              <div id={`faq-answer-${i}`} role="region" aria-labelledby={`faq-question-${i}`} hidden={openFaq !== i} className="px-5 pb-5">
                <p className="text-base text-surface-600 leading-relaxed">{faq.a}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Support Section */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-16">
          <div className="text-center mb-10">
            <h2 className="text-3xl font-semibold leading-tight text-surface-900">¿Tienes una pregunta sobre la beta?</h2>
            <p className="mt-2 text-surface-600 max-w-xl mx-auto">
              Escríbenos para consultar la configuración, solicitar una demo o compartir feedback. También puedes abrir un ticket desde la aplicación.
            </p>
          </div>
          <div className="grid grid-cols-1 gap-6 max-w-md mx-auto">
            <a href="mailto:info@telemed.familia-jimenez.es" className="flex flex-col items-center rounded-xl border border-surface-200 bg-white p-6 text-center transition-[border-color,box-shadow] duration-150 hover:border-brand-300 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none">
              <div className="w-12 h-12 rounded-full bg-brand-100 flex items-center justify-center mb-4">
                <svg aria-hidden="true" className="w-6 h-6 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
              </div>
              <h3 className="font-semibold text-surface-900">Email</h3>
              <p className="text-sm text-surface-600 mt-1">info@telemed.familia-jimenez.es</p>
              <p className="text-xs text-surface-500 mt-1">Los tiempos de respuesta pueden variar durante la beta</p>
            </a>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-3xl mx-auto px-6 py-16 lg:py-20 text-center">
          <h2 className="text-3xl font-semibold leading-tight text-surface-900">Prueba Telemed con tu equipo</h2>
          <p className="mt-3 text-surface-600 max-w-xl mx-auto">
            Recorre las funciones y cuéntanos qué mejorarías. Utiliza únicamente datos sintéticos durante esta beta.
          </p>
          <div className="mt-8 flex flex-col sm:flex-row justify-center gap-4">
            <Link
              href="/signup"
              className="inline-flex items-center justify-center rounded-lg bg-brand-600 px-8 py-3.5 text-base font-medium text-white transition-colors hover:bg-brand-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
            >
              Probar 14 días gratis
            </Link>
            <Link
              href="/contact"
              className="inline-flex items-center justify-center rounded-lg border border-surface-300 bg-white px-8 py-3.5 text-base font-medium text-surface-700 transition-colors hover:bg-surface-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
            >
              Hablar con ventas
            </Link>
          </div>
          <p className="mt-4 text-sm text-surface-500">
            Sin tarjeta · 14 días de prueba
          </p>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p className="text-sm text-surface-500">© 2026 Telemed. Todos los derechos reservados.</p>
          <p className="text-sm text-surface-500">
            <a href="/privacidad" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Privacidad</a> ·{' '}
            <a href="/terminos" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Términos</a> ·{' '}
            <Link href="/status" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Estado del sistema</Link>
          </p>
        </div>
      </footer>

    </div>
  )
}
