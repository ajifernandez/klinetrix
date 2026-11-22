import Link from 'next/link'

export default function Home() {
  return (
    <div className="min-h-screen bg-white">
      {/* Navigation */}
      <nav className="border-b border-surface-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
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
          <div className="flex items-center gap-4">
            <Link href="/portal" className="text-sm text-surface-600 hover:text-surface-900 transition-colors">
              Soy paciente
            </Link>
            <Link href="/login" className="text-sm text-surface-600 hover:text-surface-900 transition-colors">
              Iniciar sesión
            </Link>
            <Link
              href="/signup"
              className="inline-flex items-center px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
            >
              Probar gratis
            </Link>
          </div>
        </div>
      </nav>

      {/* Hero */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 bg-gradient-to-br from-brand-50 via-white to-surface-50" />
        <div className="relative max-w-7xl mx-auto px-6 py-24 lg:py-32">
          <div className="max-w-3xl">
            <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-brand-50 text-brand-700 text-sm font-medium mb-6">
              <span className="w-2 h-2 rounded-full bg-success-500" />
              Plataforma activa 24/7
            </div>
            <h1 className="text-4xl lg:text-5xl font-bold text-surface-900 leading-tight tracking-tight">
              Telemedicina profesional
              <br />
              <span className="text-brand-600">segura y eficiente</span>
            </h1>
            <p className="mt-6 text-lg text-surface-600 leading-relaxed max-w-2xl">
              Plataforma integral para clínicas y profesionales de la salud.
              Historial clínico electrónico, gestión de citas y facturación — todo en un solo lugar
              cumpliendo con RGPD.
            </p>
            <div className="mt-10 flex flex-col sm:flex-row gap-4">
              <Link
                href="/signup"
                className="inline-flex items-center justify-center px-8 py-3.5 bg-brand-600 text-white font-medium rounded-lg hover:bg-brand-700 transition-colors text-base"
              >
                Probar gratis
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center justify-center px-8 py-3.5 bg-white text-surface-700 font-medium rounded-lg border border-surface-300 hover:bg-surface-50 transition-colors text-base"
              >
                Acceder como profesional
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* Features */}
      <section className="max-w-7xl mx-auto px-6 py-20">
        <div className="text-center mb-16">
          <h2 className="text-2xl font-semibold text-surface-900">Todo lo que necesitas</h2>
          <p className="mt-3 text-surface-600 max-w-2xl mx-auto">
            Herramientas diseñadas para simplificar la gestión clínica y mejorar la experiencia del paciente.
          </p>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-brand-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14,2 14,8 20,8" />
                <line x1="16" y1="13" x2="8" y2="13" />
                <line x1="16" y1="17" x2="8" y2="17" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Consultas presenciales</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Gestión completa de consultas presenciales con notas clínicas, diagnósticos ICD-9 y seguimiento.
            </p>
          </div>
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-success-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-success-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <polyline points="14,2 14,8 20,8" />
                <line x1="16" y1="13" x2="8" y2="13" />
                <line x1="16" y1="17" x2="8" y2="17" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Historial clínico</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Notas clínicas encriptadas, recetas electrónicas y plantillas reutilizables para cada consulta.
            </p>
          </div>
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-warning-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-warning-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="3" y="4" width="18" height="18" rx="2" />
                <line x1="16" y1="2" x2="16" y2="6" />
                <line x1="8" y1="2" x2="8" y2="6" />
                <line x1="3" y1="10" x2="21" y2="10" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Gestión de citas</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Reserva online, sala de espera virtual y recordatorios automáticos por email.
            </p>
          </div>
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-brand-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Cumplimiento RGPD</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Datos encriptados AES-256, registro de auditoría, consentimiento explícito y derecho al olvido.
            </p>
          </div>
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-brand-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="12" y1="1" x2="12" y2="23" />
                <path d="M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Pagos y facturación</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Integración con Stripe, facturación automática y gestión de seguros y copagos.
            </p>
          </div>
          <div className="p-6 rounded-xl border border-surface-200 bg-white hover:shadow-md transition-shadow">
            <div className="w-10 h-10 rounded-lg bg-danger-50 flex items-center justify-center mb-4">
              <svg className="w-5 h-5 text-danger-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <rect x="4" y="2" width="16" height="20" rx="2" />
                <path d="M9 22v-4h6v4" />
              </svg>
            </div>
            <h3 className="text-base font-semibold text-surface-900 mb-2">Multi-clínica</h3>
            <p className="text-sm text-surface-600 leading-relaxed">
              Arquitectura SaaS con planes flexibles, uso ilimitado y panel de administración centralizado.
            </p>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-8 flex items-center justify-between">
          <p className="text-sm text-surface-500">© 2026 Telemed. Todos los derechos reservados.</p>
          <p className="text-sm text-surface-400"><a href="/privacidad" className="hover:underline">Privacidad</a> · <a href="/terminos" className="hover:underline">Términos</a> · Datos cifrados · RGPD</p>
        </div>
      </footer>
    </div>
  )
}
