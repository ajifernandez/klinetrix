import Link from 'next/link'

export default function ContactPage() {
  return (
    <main className="min-h-screen bg-surface-50 dark:bg-surface-900">
      <header className="border-b border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
        <div className="max-w-5xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link href="/" className="text-xl font-semibold text-surface-900 dark:text-white">Telemed</Link>
          <Link href="/" className="text-sm text-brand-600 hover:underline">Volver al inicio</Link>
        </div>
      </header>

      <section className="max-w-3xl mx-auto px-6 py-16 sm:py-24">
        <p className="text-sm font-semibold text-brand-600">Contacto y demos</p>
        <h1 className="mt-3 text-3xl sm:text-4xl font-bold text-surface-900 dark:text-white">
          Hablemos de tu clínica
        </h1>
        <p className="mt-4 text-lg text-surface-600 dark:text-surface-300">
          Cuéntanos qué necesitas y te ayudaremos a valorar si Telemed encaja con tu forma de trabajar.
        </p>

        <div className="mt-10 grid gap-5 sm:grid-cols-2">
          <a
            href="mailto:soporte@telemed.es?subject=Consulta%20sobre%20Telemed"
            className="rounded-xl border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800 p-6 hover:border-brand-300 transition-colors"
          >
            <h2 className="font-semibold text-surface-900 dark:text-white">Escríbenos</h2>
            <p className="mt-2 text-sm text-surface-600 dark:text-surface-300">soporte@telemed.es</p>
            <p className="mt-4 text-sm text-brand-600">Enviar un email →</p>
          </a>
          <a
            href="tel:+34900000000"
            className="rounded-xl border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800 p-6 hover:border-brand-300 transition-colors"
          >
            <h2 className="font-semibold text-surface-900 dark:text-white">Llámanos</h2>
            <p className="mt-2 text-sm text-surface-600 dark:text-surface-300">900 000 000</p>
            <p className="mt-4 text-sm text-brand-600">Lunes a viernes, 9:00–18:00</p>
          </a>
        </div>

        <div className="mt-10 rounded-xl bg-brand-50 dark:bg-brand-900/20 p-6 text-center">
          <h2 className="font-semibold text-surface-900 dark:text-white">¿Prefieres probarlo directamente?</h2>
          <p className="mt-2 text-sm text-surface-600 dark:text-surface-300">Crea una clínica de prueba sin tarjeta y explora el producto durante 14 días.</p>
          <Link
            href="/signup"
            className="inline-flex mt-5 items-center justify-center rounded-lg bg-brand-600 px-5 py-2.5 text-sm font-medium text-white hover:bg-brand-700"
          >
            Probar Telemed gratis
          </Link>
        </div>
      </section>
    </main>
  )
}