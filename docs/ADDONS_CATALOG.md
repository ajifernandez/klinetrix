# Catálogo comercial de add-ons

**Actualizado:** 12 de diciembre de 2026. La fuente de precios es `GET /api/v1/addons/catalog`, alimentado por el catálogo de backend; se verificó que la API pública devuelve los cuatro productos indicados abajo. Los precios son mensuales, antes de IVA; una condición acordada por clínica puede sustituir el precio estándar.

## Publicados

| Producto | Precio de catálogo | Alcance que se puede prometer |
|---|---:|---|
| Reserva online (`online_booking`) | 19 €/mes | Página pública para solicitar citas disponibles; la reserva queda pendiente hasta confirmarse desde el enlace enviado por email. |
| Portal del paciente (`patient_portal`) | 39 €/mes | Acceso mediante enlace a citas, documentos y facturas disponibles; permite cancelar citas que cumplan las condiciones. |
| Recordatorios por WhatsApp (`whatsapp_reminders`) | 29 €/mes; 300 mensajes incluidos, 0,06 €/mensaje adicional | Cuenta vinculada mediante QR y cola de envío en el servidor. Usa automatización de WhatsApp Web; no es la API oficial de Meta. |
| Exportación FHIR R4 (`fhir_export`) | 49 €/mes | Exportación unidireccional de un Bundle con recursos `Patient`, `Encounter` y `Consent`; no incluye prescripciones y la compatibilidad con un receptor concreto no está validada. |

El pack **Autoservicio del paciente** combina reserva online y portal por **58 €/mes** (suma de las dos tarifas, sin descuento). WhatsApp no se incluye en ese pack.

## No publicados actualmente

La respuesta del catálogo público consultada el 12 de diciembre de 2026 no incluye estos productos. No deben ofrecerse ni activarse mientras sigan ocultos/desactivados:

- **Sala de espera (`waiting_room`):** no aparece entre los productos contratables.
- **Resultados de laboratorio (`lab_integration`):** no aparece entre los productos contratables.
- **Adjuntos de imagen clínica (`medical_imaging`):** no aparece entre los productos contratables.
- **Calendario iCal privado (`calendar_sync`):** no aparece entre los productos contratables.

## Retirados/no ofrecidos

- **Firma electrónica (`e_signature`):** no se ofrece ni se muestra en el catálogo o suscripción de las clínicas; su registro se conserva desactivado para administración interna. No prometer firma cualificada ni validez legal.
- **Pasarela de aseguradoras (`insurer_gateway`):** no se ofrece ni se planifica hasta que exista una cartera importante de clientes y una decisión de producto explícita. La gestión manual de aseguradoras no es una integración directa.
- **Hardware/tabletas de firma (`signature_pad`):** no vendemos ni ofrecemos tabletas o dispositivos.
- **Facturación al paciente (`patient_invoicing`):** es funcionalidad base incluida, no un add-on facturable.

Los códigos retirados están desactivados y la API rechaza reactivarlos. La facturación manual y registro de cobros de pacientes no significa que la pasarela Stripe para pagos de pacientes esté habilitada; los pagos externos permanecen desactivados en la beta salvo habilitación explícita.

## Cobertura y resultado de pruebas

Las pruebas backend existentes cubren comportamientos clave de los cuatro addons:

| Add-on | Cobertura automatizada existente |
|---|---|
| Reserva online | `backend/tests/test_p19_booking_and_leads.py` (pendiente hasta confirmar email, idempotencia, expiración y liberación de huecos); `backend/tests/test_phase5.py::test_waiting_room_and_online_booking_are_independent_addons` (gating independiente de los dos addons). |
| Portal del paciente | `backend/tests/test_phase6.py` (gating por licencia, acceso solo a datos propios, cancelación, documentos y facturas). |
| Recordatorios por WhatsApp | `backend/tests/test_clinic_ops.py`, `backend/tests/test_phase5.py` y `backend/tests/test_phase12.py` (licencia, cola, aislamiento por clínica, envíos masivos y medición de uso); `backend/tests/test_whatsapp_ops_status.py` (estado operativo sin exponer datos sensibles). |
| Exportación FHIR R4 | `backend/tests/test_phase7.py::test_fhir_bundle_needs_addon` (licencia, Bundle, recursos y aislamiento entre clínicas). |

La prueba de interfaz `frontend/cypress/e2e/13-addon-catalog.cy.ts` comprueba la presentación de los cuatro productos y sus precios. Las pruebas backend usan SQLite y dobles de prueba; no envían email ni mensajes reales.

Resultado de ejecución local (12 de diciembre de 2026; Cypress desde `frontend/` con `CYPRESS_BASE_URL=http://localhost:3100`):

- `npx cypress run --config-file cypress.mock.config.ts --spec cypress/e2e/13-addon-catalog.cy.ts`: **1/1 aprobado**; verifica los cuatro productos, sus precios, el pack y las limitaciones publicadas.
- `npx cypress run --config-file cypress.mock.config.ts --spec cypress/e2e/09-booking-verify-and-demo.cy.ts`: las **3 pruebas de confirmación de reserva aprobaron**. El spec completo quedó en 3/5 porque sus otras dos pruebas del formulario de demo no observaron la petición ni el mensaje de error; son casos ajenos a los addons.
- Desde `backend/` se intentó ejecutar `python -m pytest tests/test_p19_booking_and_leads.py tests/test_phase5.py tests/test_phase6.py tests/test_phase7.py tests/test_phase12.py tests/test_clinic_ops.py tests/test_whatsapp_ops_status.py -q`. **No llegó a iniciarse**: devolvió el código 9009 porque `python` apunta al alias de Microsoft Store y no hay intérprete instalado. Docker tampoco está disponible en este equipo. Por tanto, la cobertura backend enumerada arriba no se considera aprobada en esta ejecución.

## Trial y contratación

- Durante el trial de 14 días se habilitan sin coste solo los add-ons activos y publicados. Los productos de desarrollo y retirados siguen bloqueados.
- El exceso de consumo medido no se cobra durante el trial. Al finalizarlo, un add-on solo continúa si se contrata.
- El superadmin puede conceder un trial individual de hasta 14 días a un add-on publicado; no puede usarlo para activar productos retirados o no publicados.
- La pantalla `/admin/subscription` muestra los estados y permite pedir activación o prórroga mediante un ticket.
- La landing obtiene la lista y los precios públicos de la API. Si no puede cargar el catálogo, no sustituye los importes por valores hardcodeados.

## Servicios de puesta en marcha

Puede cotizarse una puesta en marcha asistida tras revisar el CSV de pacientes/consultas. El importador no es una migración universal: no se promete convertir cualquier historia clínica, documentos adjuntos o integraciones de terceros. La tarifa y el alcance se acuerdan tras revisar una muestra.

## Despliegue

Antes de desplegar en una base existente, revisar y aplicar las migraciones pendientes del commit (`alembic upgrade head`). Las migraciones actualizan el catálogo y pueden desactivar productos ocultos; comprobar su impacto y respaldar la base de datos conforme a [`DEPLOY.md`](../DEPLOY.md).