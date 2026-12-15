'use client'

import Link from 'next/link'
import { useState, useEffect } from 'react'
import { getApiBase, getIntlLocale } from '@/lib/api'
import { IconArrowRight, IconCalendar, IconCheck, IconChevronRight, IconClock, IconUsers } from '@/components/ui/icons'
import type { ClinicProfile, ClinicType } from '@/lib/clinic-config'
import { useClinicProfiles } from '@/lib/useClinicProfiles'
import { APP_BRAND_NAME, SUPPORT_EMAIL } from '@/lib/brand'
import { LocalizedTree } from '@/lib/i18n'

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

type PublicPlan = {
  name: string
  description: string | null
  monthly_price: number
  currency: string
  consultations_limit: number
  doctors_limit: number
  included_workstations: number
  storage_limit_gb: number
  included_users: number
  excess_user_price: number
  excess_doctor_price: number
  excess_workstation_price: number
  is_free: boolean
}

export default function Home() {
  const [openFaq, setOpenFaq] = useState<number | null>(null)
  const [quoteDoctors, setQuoteDoctors] = useState(3)
  const [quoteWorkstations, setQuoteWorkstations] = useState(2)
  const [addonCatalog, setAddonCatalog] = useState<PublicAddon[] | null>(null)
  const [catalogLoading, setCatalogLoading] = useState(true)
  const [planCatalog, setPlanCatalog] = useState<PublicPlan[]>([])
  const [plansLoading, setPlansLoading] = useState(true)
  const [selectedClinicType, setSelectedClinicType] = useState<ClinicType>('dental')
  const { profiles, moduleCatalog, loading: profilesLoading, error: profilesError } = useClinicProfiles()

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
    fetch(`${getApiBase()}/billing/catalog/plans`)
      .then((response) => {
        if (!response.ok) throw new Error('No se pudo cargar el catálogo de planes')
        return response.json()
      })
      .then((items: PublicPlan[]) => { if (active) setPlanCatalog(items) })
      .catch(() => { if (active) setPlanCatalog([]) })
      .finally(() => { if (active) setPlansLoading(false) })
    return () => { active = false }
  }, [])

  const features = [
    {
      title: 'Agenda inteligente',
      desc: 'Organiza citas por profesional, gabinete o sillón, con disponibilidad clara y recordatorios automáticos por WhatsApp.',
      icon: (
        <><rect x="3" y="4" width="18" height="18" rx="2" /><line x1="16" y1="2" x2="16" y2="6" /><line x1="8" y1="2" x2="8" y2="6" /><line x1="3" y1="10" x2="21" y2="10" /></>
      ),
    },
    {
      title: 'Historia clínica en segundos',
      desc: 'Historias clínicas especializadas, plantillas reutilizables y notas de evolución para cada disciplina.',
      icon: (
        <><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" /><polyline points="14,2 14,8 20,8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /></>
      ),
    },
    {
      title: 'Facturación clínica',
      desc: 'Emite facturas a pacientes y registra manualmente los ingresos recibidos de aseguradoras. No ofrecemos una pasarela ni conexión automática con aseguradoras.',
      icon: (
        <><line x1="12" y1="1" x2="12" y2="23" /><path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" /></>
      ),
    },
    {
      title: 'Portal del paciente',
      desc: 'Actívalo como add-on para que tus pacientes accedan a citas y documentos desde el navegador.',
      icon: (
        <><rect x="4" y="2" width="16" height="20" rx="2" /><path d="M9 22v-4h6v4" /></>
      ),
    },
    {
      title: 'Acceso y trazabilidad',
      desc: 'Gestiona consentimientos con firma digital, permisos por usuario y trazabilidad de acciones clínicas.',
      icon: (
        <><path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" /></>
      ),
    },
  ]

  const plans = planCatalog.map((plan) => ({
    ...plan,
    price: plan.monthly_price,
    doctors: plan.doctors_limit,
    workstations: plan.included_workstations,
    extraDoctor: plan.excess_doctor_price,
    extraWorkstation: plan.excess_workstation_price,
    admins: plan.included_users,
    consultations: plan.consultations_limit === 0 ? 'Ilimitadas' : plan.consultations_limit.toLocaleString(getIntlLocale()),
    storage: `${plan.storage_limit_gb} GB`,
    portal: 'Opcional',
    reminders: 'Email',
    billing: 'Esencial',
    support: 'Tickets',
    cta: 'Probar 14 días',
    href: '/signup',
  }))
  const quotes = plans.map((plan) => ({
    ...plan,
    total: (plan.is_free ? 0 : plan.price)
      + Math.max(0, quoteDoctors - plan.doctors) * plan.extraDoctor
      + Math.max(0, quoteWorkstations - plan.workstations) * plan.extraWorkstation,
  })).sort((a, b) => a.total - b.total)
  const featuredPlan = plans[0]

  const included = [
    'Historial clínico electrónico con templates',
    'Agenda y gestión de citas',
    'Herramientas de privacidad y gestión de consentimientos',
    'Actualizaciones incluidas',
    'Sin costes de setup ni permanencia',
  ]

  const faqs = [
    {
      q: '¿Necesito tarjeta de crédito para probar?',
      a: 'No. La prueba de 14 días no requiere tarjeta ni compromiso e incluye el plan y los complementos disponibles.',
    },
    {
      q: '¿Puedo migrar mis datos desde otro software?',
      a: 'La importación disponible cubre pacientes y consultas CSV. Podemos revisar el formato y el volumen antes de cotizar una puesta en marcha asistida; no es una migración universal de historias clínicas.',
    },
    {
      q: '¿Mis datos están seguros?',
      a: `${APP_BRAND_NAME} incluye acceso por roles, aislamiento entre clínicas, consentimientos, exportación y registro de auditoría, y cifra los datos de identificación de los pacientes. Aún no ciframos el resto de la historia clínica a nivel de campo. Estamos en fase inicial: antes de tratar datos reales, pídenos el acuerdo de tratamiento y la ubicación de los servidores y revisa la política de privacidad.`,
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
      a: `${APP_BRAND_NAME} permite gestionar facturas clínicas. No contrates basándote en una promesa de conformidad VeriFactu: confirma con nosotros el alcance y estado de certificación aplicable a tu caso.`,
    },
  ]

  const painPoints = [
    'Las ausencias sin aviso dejan huecos difíciles de reasignar',
    'La gestión de facturas y el seguimiento de citas te obliga a cambiar entre herramientas',
    'Necesitas ajustar el coste a los puestos compartidos y mantener una cuenta por profesional',
    'Las notas repetidas añaden trabajo en cada historia clínica',
    'Consultar los ingresos y la actividad de la clínica requiere reunir información de varios sitios',
  ]

  const selectedSolution = profiles.find((profile) => profile.code === selectedClinicType)
    ?? profiles.find((profile) => profile.availability === 'available')
  const availabilityLabel = (profile: ClinicProfile) => ({
    available: 'Disponible',
    pilot: 'Piloto',
    planned: 'Planificado',
  })[profile.availability]
  const signupHref = selectedSolution && selectedSolution.availability !== 'available'
    ? `/contact?clinic_specialty=${encodeURIComponent(selectedSolution.code)}`
    : selectedSolution
      ? `/signup?clinic_type=${encodeURIComponent(selectedSolution.code)}&clinic_specialties=${encodeURIComponent(selectedSolution.code)}`
      : '/signup'

  const addons = addonCatalog || []
  const addonByCode = new Map(addons.map((addon) => [addon.code, addon]))
  const bookingAddon = addonByCode.get('online_booking')
  const portalAddon = addonByCode.get('patient_portal')
  const whatsappAddon = addonByCode.get('whatsapp_reminders')
  const euro = (amount: number, currency = 'EUR') => new Intl.NumberFormat(getIntlLocale(), {
    style: 'currency', currency, maximumFractionDigits: 2,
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
    <LocalizedTree>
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
            name: APP_BRAND_NAME,
            applicationCategory: "HealthApplication",
            operatingSystem: "Web",
            offers: plans.length ? {
              "@type": "AggregateOffer",
              lowPrice: Math.min(...plans.map((plan) => plan.price)),
              highPrice: Math.max(...plans.map((plan) => plan.price)),
              priceCurrency: plans[0]?.currency,
            } : undefined,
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
            <span className="text-lg font-semibold tracking-tight text-surface-900">{APP_BRAND_NAME}</span>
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
              La plataforma integral de gestión para clínicas presenciales.
            </h1>
            <p className="mt-6 text-lg text-surface-600 leading-relaxed max-w-2xl">
              Gestiona agendas y gabinetes o sillones, historias clínicas especializadas, consentimientos y facturación. Automatiza recordatorios por WhatsApp para ayudar a reducir ausencias, con herramientas de privacidad que apoyan el cumplimiento del RGPD.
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
                  <p className="text-xs font-medium uppercase tracking-wide text-surface-500">Ejemplo de plan {featuredPlan?.name || 'clínico'}</p>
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
                    <p className="text-lg font-semibold tabular-nums text-surface-900">{featuredPlan?.doctors ?? '—'}</p>
                    <p className="text-xs text-surface-500">profesionales</p>
                  </div>
                </div>
                <div className="flex items-center gap-3 rounded-xl bg-surface-50 p-3">
                  <IconClock className="h-5 w-5 shrink-0 text-brand-700" aria-hidden="true" />
                  <div>
                    <p className="text-lg font-semibold tabular-nums text-surface-900">{featuredPlan?.workstations ?? '—'}</p>
                    <p className="text-xs text-surface-500">puestos simultáneos</p>
                  </div>
                </div>
              </div>

              <div className="mt-6 space-y-3" role="img" aria-label="Vista ilustrativa de una agenda con dos consultas ficticias y un hueco disponible">
                <div className="grid grid-cols-[3.5rem_1fr] items-start gap-3">
                  <span className="pt-3 text-xs font-medium tabular-nums text-surface-500">09:00</span>
                  <div className="rounded-lg border-l-2 border-brand-600 bg-brand-50 px-3 py-2.5">
                    <p className="text-sm font-medium text-surface-900">Cita reservada</p>
                    <p className="mt-0.5 text-xs text-surface-600">30 min · Profesional 1</p>
                  </div>
                </div>
                <div className="grid grid-cols-[3.5rem_1fr] items-start gap-3">
                  <span className="pt-3 text-xs font-medium tabular-nums text-surface-500">10:00</span>
                  <div className="rounded-lg border-l-2 border-brand-600 bg-brand-50 px-3 py-2.5">
                    <p className="text-sm font-medium text-surface-900">Cita reservada</p>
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

      <section className="bg-surface-50 border-y border-surface-200" aria-labelledby="clinic-solutions-title">
        <div className="mx-auto max-w-7xl px-6 py-16 lg:py-20">
          <div className="mx-auto mb-10 max-w-3xl text-center">
            <h2 id="clinic-solutions-title" className="text-3xl font-semibold leading-tight text-surface-900">Soluciones por tipo de clínica</h2>
            <p className="mt-3 text-surface-600">Un producto configurable para distintas disciplinas presenciales, con acceso por roles y módulos adaptados a cada actividad.</p>
          </div>
          {profilesLoading ? <p role="status" className="text-center text-sm text-surface-500">Cargando catálogo de clínicas…</p> : profilesError ? <p role="alert" className="text-center text-sm text-danger-700">{profilesError}</p> : (
            <>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
                {profiles.map((profile) => (
                  <button key={profile.code} type="button" aria-pressed={selectedSolution?.code === profile.code} onClick={() => setSelectedClinicType(profile.code)} className={`rounded-xl border p-4 text-left transition-colors ${selectedSolution?.code === profile.code ? 'border-brand-500 bg-white shadow-sm' : 'border-surface-200 bg-surface-50 hover:bg-white'}`}>
                    <span className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-surface-900">{profile.short_label}</span>
                      <span className={`rounded-full px-2 py-0.5 text-[10px] ${profile.availability === 'available' ? 'bg-success-50 text-success-700' : profile.availability === 'pilot' ? 'bg-warning-50 text-warning-700' : 'bg-surface-100 text-surface-600'}`}>{availabilityLabel(profile)}</span>
                    </span>
                    <span className="mt-1 block text-xs text-surface-600">{profile.label}</span>
                  </button>
                ))}
              </div>
              {selectedSolution && (
                <div className="mt-5 grid gap-5 rounded-xl border border-surface-200 bg-white p-6 md:grid-cols-[1fr_auto] md:items-center">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-lg font-semibold text-surface-900">{selectedSolution.label}</h3>
                      <span className="rounded-full bg-surface-100 px-2 py-0.5 text-xs text-surface-600">{availabilityLabel(selectedSolution)}</span>
                    </div>
                    <p className="mt-1 text-sm text-surface-600">{selectedSolution.description}</p>
                    <p className="mt-3 text-xs text-surface-500">Especialidades: {selectedSolution.specialties.join(' · ')}</p>
                    {selectedSolution.availability === 'available' && (
                      <ul className="mt-4 grid gap-2 text-sm text-surface-700 sm:grid-cols-3">
                        {selectedSolution.default_modules.slice(0, 3).map((module) => <li key={module} className="flex items-start gap-2"><IconCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" aria-hidden="true" />{moduleCatalog[module]?.label || module}</li>)}
                      </ul>
                    )}
                  </div>
                  <Link href={signupHref} className="inline-flex items-center justify-center gap-2 rounded-lg bg-brand-600 px-5 py-3 text-sm font-medium text-white hover:bg-brand-700">{selectedSolution.availability === 'available' ? 'Explorar esta solución' : 'Consultar disponibilidad'} <IconArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
                </div>
              )}
            </>
          )}
          <p className="mt-4 text-center text-xs text-surface-500">Los perfiles planificados se muestran como referencia y no habilitan ni prometen flujos clínicos todavía no disponibles.</p>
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
          {APP_BRAND_NAME} reúne agendas, gabinetes, historias clínicas especializadas, consentimientos digitales y facturación para el trabajo diario de tu clínica presencial.
        </p>
      </section>

      {/* Features */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-16 lg:py-20">
          <div className="text-center mb-12">
            <h2 className="text-3xl font-semibold leading-tight text-surface-900">Herramientas para la gestión clínica diaria</h2>
            <p className="mt-3 text-surface-600 max-w-2xl mx-auto">
              Agendas, gabinetes, historias clínicas, consentimientos y facturación para equipos clínicos presenciales.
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

        {plansLoading ? (
          <p role="status" aria-live="polite" className="text-center text-sm text-surface-500">Cargando tarifas vigentes…</p>
        ) : plans.length ? (
          <>
            <div className="grid grid-cols-1 items-stretch gap-5 md:grid-cols-2 lg:grid-cols-3">
              {plans.map((plan) => (
                <div key={plan.name} className="flex h-full flex-col rounded-xl border border-surface-200 bg-white p-6 sm:p-8">
                  <div className="mb-3 min-h-8">
                    <h3 className="text-xl font-semibold text-surface-900">{plan.name}</h3>
                    {plan.description && <p className="mt-1 text-sm text-surface-600">{plan.description}</p>}
                  </div>
                  <div className="mt-4 flex items-baseline gap-1">
                    <span className="text-4xl font-semibold tabular-nums text-surface-900">
                      {plan.is_free ? 'Gratis' : euro(plan.price, plan.currency)}
                    </span>
                    {!plan.is_free && <span className="text-surface-500">/mes</span>}
                  </div>
                  <ul className="mt-6 flex-1 space-y-3 text-[15px] leading-6 text-surface-700">
                    <li><strong>{plan.workstations}</strong> puestos de acceso simultáneo</li>
                    <li><strong>{plan.doctors}</strong> profesionales con cuenta nominativa</li>
                    <li><strong>{plan.admins}</strong> usuarios administrativos + propietario</li>
                    <li>Administrativo extra: <strong>{euro(plan.excess_user_price, plan.currency)}/mes</strong></li>
                    <li>Profesional extra: <strong>{euro(plan.extraDoctor, plan.currency)}/mes</strong></li>
                    <li>Puesto extra: <strong>{euro(plan.extraWorkstation, plan.currency)}/mes</strong></li>
                    <li>Consultas: <strong>{plan.consultations}</strong></li>
                    <li>Almacenamiento: <strong>{plan.storage}</strong></li>
                    <li>Portal paciente: <strong>{plan.portal}</strong></li>
                    <li>Recordatorios: <strong>{plan.reminders}</strong></li>
                    <li>Facturación: <strong>{plan.billing}</strong></li>
                    <li>Soporte: <strong>{plan.support}</strong></li>
                  </ul>
                  <Link
                    href={plan.href}
                    className="mt-8 block rounded-lg bg-surface-100 px-6 py-3 text-center text-base font-medium text-surface-700 transition-colors hover:bg-surface-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none"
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
                <div className="mt-2 text-2xl font-semibold tabular-nums text-surface-900">{plan.is_free ? 'Gratis' : euro(plan.total, plan.currency)}{!plan.is_free && <span className="text-xs font-normal text-surface-500">/mes</span>}</div>
                <p className="mt-1 text-xs text-surface-500">Base + extras de profesionales y puestos</p>
              </div>
            ))}
          </div>
          <p className="mt-4 text-center text-xs text-surface-500">Precios antes de IVA; no incluye add-ons ni usuarios administrativos extra. Puestos contractuales, sin bloqueo técnico de sesiones simultáneas.</p>
            </div>
          </>
        ) : (
          <p role="alert" className="text-center text-sm text-surface-600">No se pudo cargar el catálogo de planes. Solicita el precio vigente antes de contratar.</p>
        )}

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
          <div className="mt-4 rounded-lg border border-surface-200 p-4 text-sm text-surface-700">
            <strong>Puesta en marcha y migración asistida:</strong> podemos revisar un CSV de pacientes y consultas para estimar el trabajo. No es una migración universal de historias clínicas ni de archivos. <Link href="/contact" className="inline-flex items-center gap-1 font-medium text-brand-600 hover:underline">Consultar alcance <IconArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
          </div>
          <p className="mt-3 text-center text-xs text-surface-500">Los complementos publicados se incluyen durante los 14 días de prueba; al terminar, solo continúan si la clínica los contrata.</p>
          <p className="mt-2 text-center text-xs text-surface-500">Las funciones no disponibles en la beta requieren implementación antes de su uso clínico.</p>
        </div>

        <div className="mt-12 text-center">
          <p className="text-sm text-surface-500 mb-4">¿Gestionas varias consultas o un grupo de clínicas? Consulta las condiciones comerciales.</p>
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
            <a href={`mailto:${SUPPORT_EMAIL}`} className="flex flex-col items-center rounded-xl border border-surface-200 bg-white p-6 text-center transition-[border-color,box-shadow] duration-150 hover:border-brand-300 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2 motion-reduce:transition-none">
              <div className="w-12 h-12 rounded-full bg-brand-100 flex items-center justify-center mb-4">
                <svg aria-hidden="true" className="w-6 h-6 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" /></svg>
              </div>
              <h3 className="font-semibold text-surface-900">Email</h3>
              <p className="text-sm text-surface-600 mt-1">{SUPPORT_EMAIL}</p>
              <p className="text-xs text-surface-500 mt-1">Los tiempos de respuesta pueden variar durante la beta</p>
            </a>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="bg-surface-50 border-y border-surface-200">
        <div className="max-w-3xl mx-auto px-6 py-16 lg:py-20 text-center">
          <h2 className="text-3xl font-semibold leading-tight text-surface-900">Prueba {APP_BRAND_NAME} con tu equipo</h2>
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
          <p className="text-sm text-surface-500">© 2026 {APP_BRAND_NAME}. Todos los derechos reservados.</p>
          <p className="text-sm text-surface-500">
            <a href="/privacidad" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Privacidad</a> ·{' '}
            <a href="/terminos" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Términos</a> ·{' '}
            <Link href="/status" className="rounded-sm hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600">Estado del sistema</Link>
          </p>
        </div>
      </footer>

    </div>
    </LocalizedTree>
  )
}
