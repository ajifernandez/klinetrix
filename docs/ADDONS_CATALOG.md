# Catálogo comercial de add-ons

**Actualizado:** 1 de diciembre de 2026. Fuente de precios públicos: `GET /api/v1/addons/catalog`, alimentado por el catálogo de backend. Los precios son mensuales, antes de IVA; una condición acordada por clínica puede sustituir el precio estándar.

## Publicados

| Producto | Precio de catálogo | Alcance que se puede prometer |
|---|---:|---|
| Reserva online | 19 €/mes | Página pública para solicitar citas disponibles. |
| Sala de espera virtual | 19 €/mes | Check-in y posición en la cola; la estimación de espera es orientativa. |
| Portal del paciente | 39 €/mes | Acceso por enlace a citas, recetas, documentos y facturas disponibles. |
| Recordatorios WhatsApp | 29 €/mes; 300 mensajes incluidos, 0,06 €/mensaje adicional | Cuenta vinculada mediante QR y cola de envío en el servidor. Usa automatización de WhatsApp Web; no es la API oficial de Meta. |
| Resultados de laboratorio | 49 €/mes | Carga manual y recepción por API con clave de clínica; no hay conectores preconfigurados con laboratorios. |
| Adjuntos de imagen clínica | 59 €/mes | Subida y vista básica de PNG/JPG/WebP de hasta 4 MB; no es PACS ni visor DICOM. |
| Calendario iCal privado | 9 €/mes por clínica | Feed privado, revocable y unidireccional de la agenda del profesional; no sincroniza cambios desde Google Calendar. |
| Exportación FHIR R4 | 49 €/mes | Exportación unidireccional de un Bundle; la compatibilidad con un receptor concreto no está validada. |

El pack **Autoservicio del paciente** combina reserva online y portal por **58 €/mes** (suma de las dos tarifas, sin descuento). WhatsApp no se incluye en ese pack. No se ofrece un pack de videoconsulta.

## No disponibles para venta o prueba

- **Videoconsulta (`video_consultation`):** el código Jitsi existe, pero no se ofrece ni se incluye en trials hasta completar pruebas externas de audio, vídeo, acceso y reconexión. Sus importes de catálogo no son una oferta activa.
- **Firma electrónica (`e_signature`):** en desarrollo; no prometer firma cualificada ni validez legal.

## Retirados/no ofrecidos

- **Pasarela de aseguradoras (`insurer_gateway`):** no se ofrece ni se planifica hasta que exista una cartera importante de clientes y una decisión de producto explícita. La gestión manual de aseguradoras no es una integración directa.
- **Hardware/tabletas de firma (`signature_pad`):** no vendemos ni ofrecemos tabletas o dispositivos.
- **Facturación al paciente (`patient_invoicing`):** es funcionalidad base incluida, no un add-on facturable.

Los códigos retirados están desactivados y la API rechaza reactivarlos. La facturación manual y registro de cobros de pacientes no significa que la pasarela Stripe para pagos de pacientes esté habilitada; los pagos externos permanecen desactivados en la beta salvo habilitación explícita.

## Trial y contratación

- Durante el trial de 14 días se habilitan sin coste solo los add-ons activos y publicados. Los productos de desarrollo y retirados siguen bloqueados.
- El exceso de consumo medido no se cobra durante el trial. Al finalizarlo, un add-on solo continúa si se contrata.
- El superadmin puede conceder un trial individual de hasta 14 días a un add-on publicado; no puede usarlo para activar productos retirados o no publicados.
- La pantalla `/admin/subscription` muestra los estados y permite pedir activación o prórroga mediante un ticket.
- La landing obtiene la lista y los precios públicos de la API. Si no puede cargar el catálogo, no sustituye los importes por valores hardcodeados.

## Servicios de puesta en marcha

Puede cotizarse una puesta en marcha asistida tras revisar el CSV de pacientes/consultas. El importador no es una migración universal: no se promete convertir cualquier historia clínica, documentos adjuntos o integraciones de terceros. La tarifa y el alcance se acuerdan tras revisar una muestra.

## Despliegue

Antes de desplegar esta versión en una base existente, aplicar la migración `sellable_addon_catalog` (`alembic upgrade head`). La migración actualiza descripciones/modelos de precio, desactiva códigos retirados y deshabilita filas históricas de add-ons no publicados sin borrar sus registros ni precios pactados.