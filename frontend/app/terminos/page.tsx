import Link from 'next/link'
import { APP_BRAND_NAME, APP_LEGAL_ADDRESS, APP_LEGAL_CITY, APP_LEGAL_EMAIL, APP_LEGAL_NAME, APP_LEGAL_POSTAL_CODE, APP_LEGAL_TAX_ID, PRIVACY_EMAIL, SUPPORT_EMAIL } from '@/lib/brand'

export default function TermsPage() {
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
            <span className="text-lg font-semibold tracking-tight text-surface-900 dark:text-white">{APP_BRAND_NAME}</span>
          </Link>
          <Link href="/" className="text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-white transition-colors">
            Volver al inicio
          </Link>
        </div>
      </nav>

      {/* Content */}
      <main className="max-w-4xl mx-auto px-6 py-16">
        <h1 className="text-3xl font-bold text-surface-900 dark:text-white mb-2">Términos y Condiciones</h1>
        <p className="text-sm text-surface-500 dark:text-surface-400 mb-12">
          Última actualización: 13 de diciembre de 2026
        </p>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">1. Partes y objeto</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              Estos Términos y Condiciones regulan el uso de la plataforma de gestión clínica presencial
              &quot;{APP_BRAND_NAME}&quot; (&quot;la Plataforma&quot;), prestada por <strong>{APP_LEGAL_NAME}</strong>, con NIF {APP_LEGAL_TAX_ID} y domicilio en {APP_LEGAL_ADDRESS}, {APP_LEGAL_POSTAL_CODE} {APP_LEGAL_CITY}, que opera bajo la marca comercial {APP_BRAND_NAME}.
            </p>
            <p>
              Al registrarse y utilizar la Plataforma, usted (&quot;el Cliente&quot; o &quot;la Clínica&quot;) acepta 
              estos términos en su totalidad. Si no está de acuerdo, no debe utilizar el servicio.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">2. Descripción del servicio</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>{APP_BRAND_NAME} es una plataforma SaaS de gestión integral para clínicas presenciales que proporciona:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li>Gestión de pacientes y historia clínica electrónica.</li>
              <li>Agenda de citas y recordatorios automáticos.</li>
              <li>Gestión de facturas y registro de cobros; los pagos online dependen de la configuración y no están habilitados en esta beta.</li>
              <li>Gestión de consentimientos RGPD.</li>
              <li>Add-ons publicados como reserva online, portal del paciente, recordatorios por WhatsApp y exportación FHIR R4, sujetos a disponibilidad y contratación.</li>
              <li>No se ofrece pasarela directa con aseguradoras ni hardware de firma.</li>
            </ul>
            <p className="mt-2">
              El servicio está dirigido a clínicas y profesionales sanitarios registrados. No está destinado al uso 
              por pacientes individuales directamente (los pacientes acceden mediante invitación de su clínica).
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">3. Registro y cuenta</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Para acceder al servicio:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li>Debe proporcionar datos veraces y completos de su clínica.</li>
              <li>Debe ser un profesional sanitario o representante legal de una clínica.</li>
              <li>Debe mantener la confidencialidad de sus credenciales de acceso.</li>
              <li>Es responsable de todas las actividades realizadas bajo su cuenta.</li>
            </ul>
            <p className="mt-2">
              {APP_BRAND_NAME} se reserva el derecho a denegar o suspender el acceso si detecta uso fraudulento,
              actividades ilegales o incumplimiento de estos términos.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">4. Período de prueba (Trial)</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              Al registrarse, su clínica accede a un período de prueba de <strong>14 días</strong> con el plan 
              Professional y los add-ons activos y publicados. Los complementos de desarrollo o retirados no están incluidos. Durante el trial:
            </p>
            <ul className="list-disc pl-6 space-y-1">
              <li>No se requiere tarjeta de pago.</li>
              <li>Los add-ons publicados se incluyen sin coste; no se cobran excesos de consumo medido durante la prueba.</li>
              <li>Al terminar el trial, un add-on solo continúa activo si la clínica lo contrata.</li>
              <li>Al expirar el trial, si no ha añadido una tarjeta de pago, la clínica será suspendida tras 7 días de gracia.</li>
              <li>Si ha añadido una tarjeta, se activará automáticamente el plan contratado.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">5. Suscripción y pagos</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              El servicio se presta bajo modelo de suscripción mensual. Los planes disponibles y sus precios 
              se muestran en la landing page y pueden modificarse con previo aviso.
            </p>
            <ul className="list-disc pl-6 space-y-1">
              <li>El cobro se realiza de forma automática mediante Stripe.</li>
              <li>Los add-ons se facturan según su modelo de pricing (fijo o por uso).</li>
              <li>Si falla el cobro, {APP_BRAND_NAME} realizará hasta tres intentos automáticos mediante Stripe, separados por un día.</li>
              <li>Tras el tercer fallo se habilitarán 48 horas de acceso de solo lectura para consultar los datos y regularizar la deuda; después la clínica se suspenderá hasta saldar las facturas pendientes.</li>
              <li>Los cambios de plan se prorratean automáticamente para los días restantes del mes.</li>
              <li>No se realizan reembolsos por los días ya consumidos del período de facturación.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">6. Obligaciones del cliente</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>El Cliente se compromete a:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li>Utilizar la Plataforma exclusivamente para fines legítimos de gestión clínica.</li>
              <li>Cumplir la legislación sanitaria aplicable (Ley 41/2002, Ley 14/1986, etc.).</li>
              <li>Obtener los consentimientos necesarios de los pacientes antes de tratar sus datos.</li>
              <li>No utilizar la Plataforma para actividades que violen derechos de terceros.</li>
              <li>Mantener actualizados los datos fiscales para la facturación legal.</li>
              <li>No intentar reverse-engineer, copiar o redistribuir la Plataforma.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">7. Propiedad intelectual</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              La Plataforma, incluyendo su código fuente, diseño, marca y contenido, es propiedad exclusiva de {APP_BRAND_NAME}.
              El Cliente obtiene una licencia no exclusiva, no transferible y revocable para usar el servicio según estos términos.
            </p>
            <p>
              Los datos clínicos, pacientes y contenido generado por el Cliente pertenecen al Cliente. {APP_BRAND_NAME} no
              reclama propiedad sobre los datos del Cliente.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">8. Protección de datos</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              {APP_BRAND_NAME} actúa como <strong>responsable del tratamiento</strong> de los datos de los usuarios de la plataforma
              (doctores, administrativos) y como <strong>subresponsable</strong> de los datos de los pacientes gestionados 
              por las clínicas.
            </p>
            <p>
              Para más detalles sobre cómo tratamos sus datos, consulte nuestra{' '}
              <Link href="/privacidad" className="text-brand-600 hover:underline">Política de Privacidad</Link>.
            </p>
            <p>
              El Cliente, como responsable de la clínica, es el responsable principal del tratamiento de los datos 
              de sus pacientes y debe cumplir con sus obligaciones bajo el RGPD y la LOPDGDD.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">9. Disponibilidad</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              {APP_BRAND_NAME} se ofrece <strong>sin acuerdo de nivel de servicio (SLA)</strong> por el momento. Hacemos todo lo posible
              por mantener el servicio disponible, pero no garantizamos un porcentaje de disponibilidad ni compensaciones por
              interrupciones. Si en el futuro ofrecemos un SLA, se acordará por escrito con cada cliente.
            </p>
            <ul className="list-disc pl-6 space-y-1">
              <li>Avisaremos de los mantenimientos programados cuando sea posible.</li>
              <li>El estado actual del servicio se puede consultar en{' '}
                <Link href="/status" className="text-brand-600 hover:underline">nuestra página de estado</Link>.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">10. Limitación de responsabilidad</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              {APP_BRAND_NAME} no será responsable de:
            </p>
            <ul className="list-disc pl-6 space-y-1">
              <li>Decisiones médicas tomadas por los profesionales sanitarios usando la Plataforma.</li>
              <li>Daños indirectos, lucro cesante o pérdida de oportunidades.</li>
              <li>Interrupciones del servicio causadas por fuerza mayor o fallos de terceros (proveedores de infraestructura, Stripe, etc.).</li>
            </ul>
            <p className="mt-2">
              La responsabilidad máxima de {APP_BRAND_NAME} se limitará al importe pagado por el Cliente en los últimos 3 meses.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">11. Modificaciones del servicio</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              {APP_BRAND_NAME} puede modificar, suspender o descontinuar total o parcialmente el servicio con un aviso previo
              de al menos 30 días. Si las modificaciones afectan sustancialmente al servicio, se ofrecerá la opción 
              de cancelar la suscripción sin penalización.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">12. Resolución del contrato</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              El Cliente puede cancelar su suscripción en cualquier momento desde el panel de administración. 
              La cancelación surtirá efecto al final del período de facturación actual.
            </p>
            <p>
              Tras la cancelación:
            </p>
            <ul className="list-disc pl-6 space-y-1">
              <li>El acceso al servicio se mantendrá hasta el final del período pagado.</li>
              <li>El Cliente podrá exportar sus datos durante 30 días tras la cancelación.</li>
              <li>Tras 30 días, los datos se anonimizan conforme al RGPD.</li>
            </ul>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">13. Legislación aplicable y jurisdicción</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>
              Estos términos se rigen por la legislación española. Cualquier disputa se someterá a los juzgados y 
              tribunales del domicilio del Proveedor, salvo que la legislación aplicable establezca otra cosa.
            </p>
            <p>
              Para consumidores, el Cliente puede también acudir al sistema de consumo de su comunidad autónoma 
              o a la plataforma de resolución en línea de consumo de la UE.
            </p>
          </div>
        </section>

        <section className="mb-10">
          <h2 className="text-xl font-semibold text-surface-900 dark:text-white mb-4">14. Contacto</h2>
          <div className="prose prose-sm dark:prose-invert text-surface-700 dark:text-surface-300 space-y-2">
            <p>Para cualquier consulta sobre estos términos:</p>
            <ul className="list-disc pl-6 space-y-1">
              <li><strong>Titular:</strong> {APP_LEGAL_NAME}, NIF {APP_LEGAL_TAX_ID}, {APP_LEGAL_ADDRESS}, {APP_LEGAL_POSTAL_CODE} {APP_LEGAL_CITY}.</li>
              <li><strong>Contacto:</strong> <a href={`mailto:${SUPPORT_EMAIL}`} className="text-brand-600 hover:underline">{SUPPORT_EMAIL}</a></li>
              <li><strong>Facturación:</strong> <a href={`mailto:${APP_LEGAL_EMAIL}`} className="text-brand-600 hover:underline">{APP_LEGAL_EMAIL}</a></li>
              <li><strong>Privacidad:</strong> <a href={`mailto:${PRIVACY_EMAIL}`} className="text-brand-600 hover:underline">{PRIVACY_EMAIL}</a></li>
            </ul>
          </div>
        </section>

        {/* Footer */}
        <footer className="mt-16 pt-8 border-t border-surface-200 dark:border-surface-700">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
            <p className="text-sm text-surface-500 dark:text-surface-400">
              © 2026 {APP_BRAND_NAME}. Todos los derechos reservados.
            </p>
            <div className="flex gap-4 text-sm text-surface-500 dark:text-surface-400">
              <Link href="/privacidad" className="hover:underline hover:text-surface-900 dark:hover:text-white">
                Política de Privacidad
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
