# Catálogo comercial de add-ons

**Actualizado:** 15 de diciembre de 2026. La fuente de precios es `GET /api/v1/addons/catalog`, alimentado por el catálogo de backend; se verificó que la API pública devuelve los cuatro productos indicados abajo. Los precios son mensuales, antes de IVA; una condición acordada por clínica puede sustituir el precio estándar.

## Publicados

| Producto | Precio de catálogo | Alcance que se puede prometer |
|---|---:|---|
| Reserva online (`online_booking`) | 19 €/mes | Página pública para solicitar citas disponibles; la reserva queda pendiente hasta confirmarse desde el enlace enviado por email. |
| Portal del paciente (`patient_portal`) | 39 €/mes | Acceso mediante enlace a citas, documentos y facturas disponibles; permite cancelar citas que cumplan las condiciones. |
| Recordatorios por WhatsApp (`whatsapp_reminders`) | 29 €/mes; 300 mensajes incluidos, 0,06 €/mensaje adicional | Cuenta vinculada mediante QR y cola de envío en el servidor. Usa automatización de WhatsApp Web; no es la API oficial de Meta. |
| Exportación FHIR R4 (`fhir_export`) | 49 €/mes | Exportación unidireccional de un Bundle con recursos `Patient`, `Encounter` y `Consent`; no incluye prescripciones y la compatibilidad con un receptor concreto no está validada. |

El pack **Autoservicio del paciente** combina reserva online y portal por **58 €/mes** (suma de las dos tarifas, sin descuento). WhatsApp no se incluye en ese pack.

## Retirados y eliminados del catálogo

La migración `remove_retired_addons` elimina del catálogo y de `clinic_addons` las filas de: `insurer_gateway`, `signature_pad`, `patient_invoicing`, `video_consultation`, `e_signature`, `medical_imaging`, `calendar_sync`, `lab_integration` y `waiting_room`. El backoffice y los endpoints comerciales bloquean su recreación o activación.

- **Pasarela de aseguradoras (`insurer_gateway`):** retirada; la gestión manual de aseguradoras no es una integración directa.
- **Hardware/tabletas de firma (`signature_pad`) y firma electrónica (`e_signature`):** no se ofrecen; no prometer firma cualificada ni validez legal.
- **Facturación al paciente (`patient_invoicing`):** el código comercial queda retirado; la facturación clínica básica sigue siendo funcionalidad de plataforma, no un add-on.
- **Vídeo (`video_consultation`):** retirado como add-on comercial. El vídeo interno ya usado por las citas autorizadas y soporte no se retira.
- **Sala de espera (`waiting_room`)**, **laboratorio (`lab_integration`)**, **imágenes (`medical_imaging`)** y **calendario iCal (`calendar_sync`):** sus opciones comerciales y rutas específicas se retiran.

La migración conserva facturas emitidas, `AddonUsage` histórico y `PlanChangeLog` como evidencia contable/auditora. También conserva los resultados clínicos de laboratorio e imágenes ya asociados a pacientes; no se borran datos de historia clínica junto con la oferta comercial. La migración de eliminación es irreversible: para restaurar esas filas se necesita una copia de seguridad previa.

## Cobertura y resultado de pruebas

Las pruebas backend existentes cubren comportamientos clave de los cuatro addons:

| Add-on | Cobertura automatizada existente |
|---|---|
| Reserva online | `backend/tests/test_p19_booking_and_leads.py` (confirmación de email, idempotencia, expiración y liberación de huecos). |
| Portal del paciente | `backend/tests/test_phase6.py` (gating por licencia, acceso solo a datos propios, cancelación, documentos y facturas). |
| Recordatorios por WhatsApp | `backend/tests/test_clinic_ops.py`, `backend/tests/test_phase5.py` y `backend/tests/test_phase12.py` (licencia, cola, aislamiento por clínica, envíos masivos y medición de uso); `backend/tests/test_whatsapp_ops_status.py` (estado operativo sin exponer datos sensibles). |
| Exportación FHIR R4 | `backend/tests/test_phase7.py::test_fhir_bundle_needs_addon` (licencia, Bundle, recursos y aislamiento entre clínicas). |

La prueba de interfaz `frontend/cypress/e2e/13-addon-catalog.cy.ts` comprueba la presentación de los cuatro productos y sus precios. Las pruebas backend usan SQLite y dobles de prueba; no envían email ni mensajes reales.

Resultado de ejecución local (15 de diciembre de 2026):

- Desde `backend/`, `.venv/Scripts/python -m pytest tests/test_retired_addons.py tests/test_clinic_ops.py tests/test_phase5.py tests/test_phase7.py tests/test_phase3.py tests/test_p19_booking_and_leads.py tests/test_feature_api_registry.py -q`: **112/112 aprobados**.
- `alembic heads` devuelve una sola cabeza, `remove_retired_addons`; se añadió una prueba SQLite para la limpieza de catálogo/activaciones, preservación de `AddonUsage` histórico y eliminación de tokens iCal.
- No se ejecutó Next.js ni Cypress localmente: faltan `frontend/node_modules/.bin/next` y `cypress`. Los checks remotos de CI deben validar esas suites antes del merge.

## Trial y contratación

- Durante el trial de 14 días se habilitan sin coste solo los add-ons activos y publicados. Los productos de desarrollo y retirados siguen bloqueados.
- El exceso de consumo medido no se cobra durante el trial. Al finalizarlo, un add-on solo continúa si se contrata.
- El superadmin puede conceder un trial individual de hasta 14 días a un add-on publicado; los códigos retirados ya no existen en el catálogo ni pueden reactivarse.
- La pantalla `/admin/subscription` muestra los estados y permite pedir activación o prórroga mediante un ticket.
- La landing obtiene la lista y los precios públicos de la API. Si no puede cargar el catálogo, no sustituye los importes por valores hardcodeados.

## Servicios de puesta en marcha

Puede cotizarse una puesta en marcha asistida tras revisar el CSV de pacientes/consultas. El importador no es una migración universal: no se promete convertir cualquier historia clínica, documentos adjuntos o integraciones de terceros. La tarifa y el alcance se acuerdan tras revisar una muestra.

## Despliegue

Antes de desplegar en una base existente, revisar y aplicar las migraciones pendientes del commit (`alembic upgrade head`). `remove_retired_addons` elimina filas de catálogo y activaciones por clínica de los códigos retirados y elimina tokens iCal legacy; preserva facturas, uso histórico y resultados clínicos. Es irreversible sin restaurar una copia de seguridad; comprueba el backup y el impacto conforme a [`DEPLOY.md`](../DEPLOY.md).