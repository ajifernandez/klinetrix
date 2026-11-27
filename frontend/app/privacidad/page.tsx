import Link from 'next/link'

export default function PrivacyPage() {
  return (
    <div className="min-h-screen bg-white dark:bg-surface-900">
      {/* Navigation */}
      <nav className="border-b border-surface-200 dark:border-surface-700">
        <div className="max-w-5xl mx-auto px-6 h-16 flex items-center justify-between">
          <Link href="/" className="flex items-center gap-3">
            <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
              <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <path d="M4 4v6a8 8 0 0 0 16 0V4" />
                <circle cx="20" cy="16" r="2" />
                <path d="M20 18v2a4 4 0 0 1-4 4h-2a4 4 0 0 1-4-4v-1" />
              </svg>
            </div>
            <span className="text-lg font-semibold text-surface-900 dark:text-white">Telemed</span>
          </Link>
          <Link href="/" className="text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-white transition-colors">
            Volver al inicio
          </Link>
        </div>
      </nav>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-16">
        <h1 className="text-3xl font-bold text-surface-900 dark:text-white mb-2">Política de Privacidad</h1>
        <p className="text-sm text-surface-500 dark:text-surface-400 mb-12">
          Última actualización: 23 de noviembre de 2026
        </p>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">1. Responsable del tratamiento</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              <strong>Telemed</strong> (en adelante, &quot;Telemed&quot;) actúa como responsable del tratamiento de los datos 
              personales que nos proporcione a través de nuestra plataforma de telemedicina y gestión clínica. 
              Para conocer la identificación legal completa del responsable, escríbenos a privacidad@telemed.es.
            </p>
            <p>
              <strong>Contacto:</strong> privacidad@telemed.es
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">2. Datos que recogemos y finalidad</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-4">
            <p>Recogemos y tratamos las siguientes categorías de datos personales:</p>
            <div className="space-y-3">
              <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-surface-50 dark:bg-surface-800">
                <h3 className="font-medium text-surface-900 dark:text-white mb-2">Datos de identificación</h3>
                <p className="text-sm">Nombre, apellidos, email, teléfono, DNI/NIE, dirección. Finalidad: registro, autenticación y comunicación.</p>
              </div>
              <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-surface-50 dark:bg-surface-800">
                <h3 className="font-medium text-surface-900 dark:text-white mb-2">Datos de salud (categoría especial — Art. 9 RGPD)</h3>
                <p className="text-sm">Historia clínica, diagnósticos, recetas, consentimientos, resultados de consultas. Finalidad: prestación de servicios médicos y gestión clínica.</p>
              </div>
              <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-surface-50 dark:bg-surface-800">
                <h3 className="font-medium text-surface-900 dark:text-white mb-2">Datos de facturación y pago</h3>
                <p className="text-sm">Datos fiscales, NIF/CIF, datos de tarjeta de pago (procesados por Stripe). Finalidad: facturación SaaS y cobro de consultas.</p>
              </div>
              <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-surface-50 dark:bg-surface-800">
                <h3 className="font-medium text-surface-900 dark:text-white mb-2">Datos de navegación y uso</h3>
                <p className="text-sm">Dirección IP, tipo de navegador, páginas visitadas, tiempo de sesión. Finalidad: seguridad, análisis de uso y mejora del servicio.</p>
              </div>
            </div>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">3. Base legal del tratamiento</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>El tratamiento de sus datos se basa en las siguientes bases legales del RGPD:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Ejecución de un contrato</strong> (Art. 6.1.b): prestación del servicio de telemedicina.</li>
              <li><strong>Consentimiento</strong> (Art. 6.1.a): para datos de salud (Art. 9.2.a) y comunicaciones de marketing.</li>
              <li><strong>Obligación legal</strong> (Art. 6.1.c): conservación de historia clínica según legislación sanitaria.</li>
              <li><strong>Interés legítimo</strong> (Art. 6.1.f): seguridad de la plataforma, prevención de fraude y mejora del servicio.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">4. Destinatarios y subresponsables</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Sus datos no se venden ni se ceden a terceros con fines comerciales. Compartimos datos únicamente con los siguientes subresponsables:</p>
            <div className="space-y-2 mt-3">
              <div className="p-3 rounded-lg border border-surface-200 dark:border-surface-700">
                <strong>Stripe</strong> — Procesamiento de pagos.
              </div>
              <div className="p-3 rounded-lg border border-surface-200 dark:border-surface-700">
                <strong>Postmark/SendGrid</strong> — Envío de emails transaccionales. Proveedores con sede en EE.UU.: puede haber transferencia internacional de datos.
              </div>
              <div className="p-3 rounded-lg border border-surface-200 dark:border-surface-700">
                <strong>Jitsi Meet</strong> — Videoconferencias. Software de código abierto alojado por Telemed.
              </div>
              <div className="p-3 rounded-lg border border-surface-200 dark:border-surface-700">
                <strong>Proveedor de infraestructura</strong> — Alojamiento de la base de datos PostgreSQL. Su ubicación y condiciones se comunicarán a cada clínica antes de tratar datos reales.
              </div>
            </div>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">5. Medidas de seguridad</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Aplicamos las siguientes medidas técnicas y organizativas (Art. 32 RGPD):</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Cifrado en reposo:</strong> los datos de identificación del paciente (nombre, email, teléfono) se cifran en la base de datos. El resto de la historia clínica (notas, diagnósticos, medicación) aún no se cifra a nivel de campo.</li>
              <li><strong>Cifrado en tránsito:</strong> el servicio está pensado para funcionar tras HTTPS, y la videoconsulta usa DTLS-SRTP (Jitsi). La configuración de TLS depende del despliegue.</li>
              <li><strong>Control de acceso:</strong> Autenticación JWT con bcrypt. RBAC con roles granulares.</li>
              <li><strong>Registro de auditoría:</strong> se registran acciones implementadas con timestamp, usuario y acción; no se garantiza que todo acceso a datos quede registrado.</li>
              <li><strong>Anonimización:</strong> Los datos se anonimizan al ejercer el derecho al olvido.</li>
            </ul>
            <p className="mt-2">Telemed está en una fase inicial. Iremos ampliando estas medidas y actualizando esta política conforme lo hagamos.</p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">6. Plazo de conservación</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Sus datos se conservarán durante los siguientes plazos:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Historia clínica:</strong> 25 años desde la última consulta (según legislación sanitaria española).</li>
              <li><strong>Datos de facturación:</strong> 4 años (obligación fiscal).</li>
              <li><strong>Datos de navegación:</strong> 12 meses.</li>
              <li><strong>Consentimientos:</strong> Mientras estén vigentes + 5 años.</li>
              <li>Tras el borrado de su cuenta, los datos se anonimizan inmediatamente.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">7. Sus derechos (Arts. 15-22 RGPD)</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Usted tiene derecho a:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Acceso</strong> (Art. 15): solicitar una copia de sus datos personales.</li>
              <li><strong>Rectificación</strong> (Art. 16): corregir datos inexactos.</li>
              <li><strong>Limitación</strong> (Art. 18): solicitar la limitación del tratamiento.</li>
              <li><strong>Portabilidad</strong> (Art. 20): recibir sus datos en formato estructurado (ZIP con JSON y PDFs).</li>
              <li><strong>Supresión / Olvido</strong> (Art. 17): solicitar la eliminación de sus datos (con confirmación en dos pasos).</li>
              <li><strong>Oposición</strong> (Art. 21): oponerse al tratamiento por motivos legítimos.</li>
              <li><strong>Retirar el consentimiento</strong> (Art. 7): en cualquier momento, sin afectar la licitud del tratamiento previo.</li>
            </ul>
            <p className="mt-3">
              Para ejercer estos derechos, escríbanos a <strong>privacidad@telemed.es</strong> o use la plataforma 
              de la plataforma en la sección de configuración de su cuenta.
            </p>
            <p>
              También puede presentar una reclamación ante la <strong>Agencia Española de Protección de Datos (AEPD)</strong>{' '}
              (<a href="https://www.aepd.es" className="text-brand-600 hover:underline" target="_blank" rel="noopener noreferrer">www.aepd.es</a>).
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">8. Cookies</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Telemed utiliza únicamente cookies esenciales para el funcionamiento del servicio:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Cookie de sesión JWT:</strong> necesaria para la autenticación.</li>
              <li><strong>Cookie de preferencia de tema:</strong> guarda la preferencia claro/oscuro.</li>
              <li><strong>Cookie de aceptación de cookies:</strong> recuerda su decisión.</li>
            </ul>
            <p className="mt-2">No utilizamos cookies de seguimiento, analíticas de terceros ni de publicidad.</p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">9. Modificaciones</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300">
            <p>
              Nos reservamos el derecho a modificar esta política de privacidad para adaptarla a novedades legislativas 
              o jurisprudenciales. En caso de cambios significativos, le informaremos con al menos 30 días de antelación 
              a través de email o aviso en la plataforma.
            </p>
          </div>
        </section>

        {/* Footer */}
        <footer className="mt-16 pt-8 border-t border-surface-200 dark:border-surface-700">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
            <p className="text-sm text-surface-500 dark:text-surface-400">
              © 2026 Telemed. Todos los derechos reservados.
            </p>
            <div className="flex gap-4 text-sm text-surface-500 dark:text-surface-400">
              <Link href="/terminos" className="hover:underline hover:text-surface-900 dark:hover:text-white">
                Términos y Condiciones
              </Link>
              <Link href="/status" className="hover:underline hover:text-surface-900 dark:hover:text-white">
                Estado del sistema
              </Link>
              <Link href="/" className="hover:underline hover:text-surface-900 dark:hover:text-white">
                Volver al inicio
              </Link>
            </div>
          </div>
        </footer>
      </main>
    </div>
  )
}
