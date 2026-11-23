'use client'

import Link from 'next/link'
import { useState } from 'react'
import { Button, Card, Alert, Spinner } from '@/components/ui/components'

export default function ContactPage() {
  const [form, setForm] = useState({
    name: '',
    email: '',
    phone: '',
    clinic: '',
    message: '',
    subject: 'demo',
  })
  const [submitted, setSubmitted] = useState(false)
  const [sending, setSending] = useState(false)
  const [error, setError] = useState('')

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setSending(true)

    // Simulate sending — in production, this would call an API endpoint
    // that triggers an email via SendGrid/Postmark or creates a support ticket
    try {
      await new Promise((resolve) => setTimeout(resolve, 800))
      setSubmitted(true)
    } catch {
      setError('No se pudo enviar el mensaje. Inténtalo de nuevo o escríbenos directamente a soporte@telemed.es')
    } finally {
      setSending(false)
    }
  }

  const update = (field: string, value: string) => {
    setForm((prev) => ({ ...prev, [field]: value }))
  }

  return (
    <div className="min-h-screen bg-white">
      {/* Navigation */}
      <nav className="border-b border-surface-200">
        <div className="max-w-7xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-lg font-semibold text-surface-900">Telemed</span>
          </Link>
          <div className="flex items-center gap-4">
            <Link href="/" className="text-sm text-surface-600 hover:text-surface-900 transition-colors">
              Volver al inicio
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
      <section className="bg-gradient-to-br from-brand-50 via-white to-surface-50">
        <div className="max-w-7xl mx-auto px-6 py-16">
          <div className="max-w-2xl">
            <h1 className="text-3xl lg:text-4xl font-bold text-surface-900">
              Hablemos sobre tu clínica
            </h1>
            <p className="mt-4 text-lg text-surface-600 leading-relaxed">
              Cuéntanos qué necesitas y te responderemos en menos de 4 horas.
              Si prefieres, llámanos directamente o escríbenos por email.
            </p>
          </div>
        </div>
      </section>

      {/* Content */}
      <section className="max-w-7xl mx-auto px-6 py-16">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-12">
          {/* Contact Form */}
          <div className="lg:col-span-2">
            <Card>
              <h2 className="text-xl font-semibold text-surface-900 mb-6">
                Solicita una demo o contacta con ventas
              </h2>

              {submitted ? (
                <Alert variant="success" className="mb-6">
                  <strong>¡Mensaje enviado!</strong> Te responderemos en menos de 4 horas.
                  Si es urgente, llámanos al <strong>900 000 000</strong>.
                </Alert>
              ) : null}

              {error && (
                <Alert variant="error" className="mb-6">
                  {error}
                </Alert>
              )}

              <form onSubmit={handleSubmit} className="space-y-5">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Nombre completo <span className="text-danger-500">*</span>
                    </label>
                    <input
                      type="text"
                      required
                      className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                      placeholder="Ej: Dr. Juan Pérez"
                      value={form.name}
                      onChange={(e) => update('name', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Email <span className="text-danger-500">*</span>
                    </label>
                    <input
                      type="email"
                      required
                      className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                      placeholder="Ej: juan@clinica.com"
                      value={form.email}
                      onChange={(e) => update('email', e.target.value)}
                    />
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-5">
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Teléfono
                    </label>
                    <input
                      type="tel"
                      className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                      placeholder="Ej: +34 612 345 678"
                      value={form.phone}
                      onChange={(e) => update('phone', e.target.value)}
                    />
                  </div>
                  <div>
                    <label className="block text-sm font-medium text-surface-700 mb-1">
                      Nombre de la clínica
                    </label>
                    <input
                      type="text"
                      className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                      placeholder="Ej: Clínica San Juan"
                      value={form.clinic}
                      onChange={(e) => update('clinic', e.target.value)}
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    ¿Qué necesitas? <span className="text-danger-500">*</span>
                  </label>
                  <select
                    className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                    value={form.subject}
                    onChange={(e) => update('subject', e.target.value)}
                  >
                    <option value="demo">Quiero una demo personalizada</option>
                    <option value="pricing">Tengo dudas sobre precios</option>
                    <option value="migration">Quiero migrar desde otro software</option>
                    <option value="enterprise">Necesito un plan Enterprise</option>
                    <option value="support">Soporte técnico</option>
                    <option value="other">Otro</option>
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-surface-700 mb-1">
                    Mensaje <span className="text-danger-500">*</span>
                  </label>
                  <textarea
                    required
                    rows={5}
                    className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 resize-none"
                    placeholder="Cuéntanos sobre tu clínica: número de doctores, qué software usas ahora, qué te gustaría mejorar..."
                    value={form.message}
                    onChange={(e) => update('message', e.target.value)}
                  />
                </div>

                <Button type="submit" disabled={sending}>
                  {sending && <Spinner />}
                  {sending ? 'Enviando...' : 'Enviar mensaje'}
                </Button>
              </form>
            </Card>
          </div>

          {/* Contact Info Sidebar */}
          <div className="space-y-6">
            <Card>
              <h3 className="text-base font-semibold text-surface-900 mb-4">
                Datos de contacto
              </h3>
              <div className="space-y-4">
                <a href="mailto:soporte@telemed.es" className="flex items-start gap-3 group">
                  <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0">
                    <svg className="w-5 h-5 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 8l7.89 5.26a2 2 0 002.22 0L21 8M5 19h14a2 2 0 002-2V7a2 2 0 00-2-2H5a2 2 0 00-2 2v10a2 2 0 002 2z" />
                    </svg>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-surface-900 group-hover:text-brand-600 transition-colors">
                      soporte@telemed.es
                    </p>
                    <p className="text-xs text-surface-500">Respondemos en menos de 4 horas</p>
                  </div>
                </a>

                <a href="tel:+34900000000" className="flex items-start gap-3 group">
                  <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0">
                    <svg className="w-5 h-5 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M3 5a2 2 0 012-2h3.28a1 1 0 01.948.684l1.498 4.493a1 1 0 01-.502 1.21l-2.257 1.13a11.042 11.042 0 005.516 5.516l1.13-2.257a1 1 0 011.21-.502l4.493 1.498a1 1 0 01.684.949V19a2 2 0 01-2 2h-1C9.716 21 3 14.284 3 6V5z" />
                    </svg>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-surface-900 group-hover:text-brand-600 transition-colors">
                      900 000 000
                    </p>
                    <p className="text-xs text-surface-500">Lunes a viernes, 9:00–18:00</p>
                  </div>
                </a>

                <div className="flex items-start gap-3">
                  <div className="w-10 h-10 rounded-lg bg-brand-50 flex items-center justify-center flex-shrink-0">
                    <svg className="w-5 h-5 text-brand-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z" />
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 11a3 3 0 11-6 0 3 3 0 016 0z" />
                    </svg>
                  </div>
                  <div>
                    <p className="text-sm font-medium text-surface-900">Madrid, España</p>
                    <p className="text-xs text-surface-500">Servicio 100% online</p>
                  </div>
                </div>
              </div>
            </Card>

            <Card>
              <h3 className="text-base font-semibold text-surface-900 mb-3">
                ¿Prefieres empezar ya?
              </h3>
              <p className="text-sm text-surface-600 mb-4">
                Regístrate y prueba Telemed 14 días gratis, sin tarjeta de crédito.
              </p>
              <Link
                href="/signup"
                className="block w-full text-center px-4 py-2.5 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
              >
                Probar gratis
              </Link>
            </Card>

            <Card>
              <h3 className="text-base font-semibold text-surface-900 mb-3">
                Horario de atención
              </h3>
              <div className="space-y-2 text-sm">
                <div className="flex justify-between">
                  <span className="text-surface-600">Lunes – Viernes</span>
                  <span className="font-medium text-surface-900">9:00 – 18:00</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-surface-600">Sábados</span>
                  <span className="font-medium text-surface-900">Cerrado</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-surface-600">Domingos</span>
                  <span className="font-medium text-surface-900">Cerrado</span>
                </div>
              </div>
              <p className="mt-3 text-xs text-surface-500">
                Las demos se agendan por email o teléfono.
              </p>
            </Card>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="border-t border-surface-200">
        <div className="max-w-7xl mx-auto px-6 py-8 flex flex-col sm:flex-row items-center justify-between gap-4">
          <p className="text-sm text-surface-500">© 2026 Telemed. Todos los derechos reservados.</p>
          <p className="text-sm text-surface-400">
            <a href="/privacidad" className="hover:underline">Privacidad</a> ·{' '}
            <a href="/terminos" className="hover:underline">Términos</a> ·{' '}
            Datos cifrados · RGPD
          </p>
        </div>
      </footer>
    </div>
  )
}
