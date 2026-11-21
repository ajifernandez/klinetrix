import Link from 'next/link'

export const metadata = { title: 'Política de privacidad — Telemed' }

export default function Page() {
  return (
    <div className="min-h-screen bg-surface-50">
      <div className="max-w-3xl mx-auto px-6 py-10">
        <Link href="/" className="text-sm text-brand-600 hover:underline">← Inicio</Link>
        <h1 className="mt-4 text-2xl font-bold text-surface-900">Política de privacidad</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-surface-700 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:text-surface-900 [&_h2]:mt-6">
          <h2>Responsable y encargado</h2>
          <p>La clínica con la que reservas o a la que acudes es la <strong>responsable del tratamiento</strong> de tus datos de salud. Telemed actúa como <strong>encargado del tratamiento</strong> y solo trata los datos siguiendo sus instrucciones.</p>
          <h2>Qué datos se tratan y para qué</h2>
          <p>Datos de identificación y contacto, historia clínica, recetas, documentos y datos de facturación, con la finalidad de prestar la asistencia sanitaria, gestionar tu cita y cumplir las obligaciones legales y fiscales. La base jurídica es la prestación de asistencia sanitaria (art. 9.2.h RGPD) y, cuando se solicita, tu consentimiento expreso.</p>
          <h2>Seguridad</h2>
          <p>Nombre, email, teléfono, NIF y dirección se almacenan <strong>cifrados</strong> (AES-256). Todos los accesos a datos clínicos quedan registrados en un registro de auditoría. Los datos de cada clínica están aislados de los de las demás.</p>
          <h2>Conservación</h2>
          <p>La documentación clínica se conserva durante los plazos que fija la normativa sanitaria (mínimo 5 años desde el alta; 15 años según la normativa autonómica aplicable). Las facturas, durante el plazo fiscal.</p>
          <h2>Tus derechos</h2>
          <p>Puedes ejercer los derechos de acceso, rectificación, supresión, limitación, portabilidad y oposición dirigiéndote a tu clínica. Si la clínica lo permite, puedes descargar tus datos desde tu portal de paciente. Puedes reclamar ante la Agencia Española de Protección de Datos (aepd.es).</p>
          <h2>Cookies y almacenamiento</h2>
          <p>Solo usamos almacenamiento técnico imprescindible (mantener la sesión iniciada y recordar que has leído este aviso). No empleamos cookies de publicidad, analítica ni seguimiento de terceros.</p>
        </div>
        <p className="mt-10 text-xs text-surface-400">Última actualización: noviembre de 2026. Texto base orientativo: debe revisarlo el responsable legal de cada clínica.</p>
      </div>
    </div>
  )
}
