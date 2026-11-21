import Link from 'next/link'

export const metadata = { title: 'Términos de uso — Telemed' }

export default function Page() {
  return (
    <div className="min-h-screen bg-surface-50">
      <div className="max-w-3xl mx-auto px-6 py-10">
        <Link href="/" className="text-sm text-brand-600 hover:underline">← Inicio</Link>
        <h1 className="mt-4 text-2xl font-bold text-surface-900">Términos de uso</h1>
        <div className="mt-6 space-y-4 text-sm leading-relaxed text-surface-700 [&_h2]:text-base [&_h2]:font-semibold [&_h2]:text-surface-900 [&_h2]:mt-6">
          <h2>Objeto</h2>
          <p>Telemed es una plataforma de gestión clínica en la nube (agenda, historia clínica, recetas, documentos, facturación y servicios opcionales). El acceso está reservado a clínicas contratantes, a su personal y a sus pacientes.</p>
          <h2>Responsabilidades</h2>
          <p>Cada clínica es responsable del contenido clínico y de los datos que introduce, de mantener la confidencialidad de las credenciales de su personal y de cumplir la normativa sanitaria y de protección de datos que le aplica. La plataforma no sustituye el criterio profesional del facultativo.</p>
          <h2>Suscripción y pagos</h2>
          <p>El servicio se factura mensualmente según el plan, las licencias de facultativo y los servicios adicionales contratados. El pago se realiza únicamente con tarjeta. El impago reiterado puede suponer la suspensión del acceso hasta regularizar la deuda; los datos se conservan.</p>
          <h2>Disponibilidad</h2>
          <p>Se realizan copias de seguridad diarias. No se garantiza disponibilidad ininterrumpida; las ventanas de mantenimiento se anunciarán con antelación siempre que sea posible.</p>
          <h2>Datos al finalizar</h2>
          <p>Al terminar el contrato, la clínica puede exportar sus datos. Transcurrido un plazo razonable, se eliminarán de los sistemas de Telemed salvo obligación legal de conservación.</p>
        </div>
        <p className="mt-10 text-xs text-surface-400">Última actualización: noviembre de 2026. Texto base orientativo: debe revisarlo el responsable legal de cada clínica.</p>
      </div>
    </div>
  )
}
