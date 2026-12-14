# Estado del rollout de la beta pública

**Última actualización registrada:** 2 de diciembre de 2026  
**Dominio:** <https://klinetrix.es/>

**Alcance:** beta de evaluación y feedback con datos exclusivamente sintéticos.

Este documento resume el estado operativo conocido del rollout. No sustituye una comprobación en vivo del servidor ni una revisión legal. La configuración privada de Dockge y el estado real de los servicios pueden cambiar después de esta fecha.
La identidad comercial se actualizó el 13 de diciembre de 2026; el estado operativo no se ha revalidado con este cambio.

## Estado actual

| Área | Estado | Detalle |
|---|---|---|
| Acceso web | Configurado | Cloudflare → Nginx Proxy Manager → Nginx del stack Dockge. HTTPS termina en NPM; Cloudflare usa `Full (strict)` y HTTP redirige a HTTPS. |
| Registro | Abierto y protegido | Turnstile está configurado. El seed global está desactivado; los datos sintéticos, si se generan, corresponden a clínicas nuevas de prueba. |
| Datos de prueba | Obligatorio: sintéticos | No introducir información personal ni clínica real. |
| Correo | Configuración pendiente de revalidación | Los remitentes configurados son `noreply@klinetrix.es` y `facturacion@klinetrix.es`; verifica el dominio y ambos remitentes en Postmark antes de enviar a destinatarios reales. |
| Remitentes y facturación | Separados | Comunicaciones generales e invitaciones usan `noreply@klinetrix.es`; facturas y avisos SaaS usan `facturacion@klinetrix.es`. La clínica recibe facturación en su email corporativo configurado o, si falta, en el del owner activo. |
| Redis | Operativo según la última verificación | `/status` debe mostrar el servicio como operativo. |
| Pagos | Desactivados intencionadamente | Stripe no procesa pagos reales durante esta beta. No probar cobros. |
| Funcionalidades internas | No comerciales | Las funciones que no aparecen en el catálogo público no forman parte de la oferta para clínicas. |

## Pendiente antes de anunciar el registro

- Revisar legalmente la política y los términos antes de producción. No existen todavía una página de Aviso Legal ni un contrato DPA final en el repositorio.
- Revisar placeholders y promesas públicas de disponibilidad, SLA y soporte. No publicar compromisos que no estén respaldados por la operación; la revisión jurídica corresponde a un profesional.
- Confirmar con Postmark las restricciones de envío a destinatarios externos no autorizados previamente. Hasta entonces, limitar las pruebas a direcciones permitidas y no prometer entrega general.
- Completar y registrar el recorrido del piloto como propietario, médico y recepción, usando solo datos sintéticos; recoger feedback y limpiar únicamente los datos E2E aislados.

## Guía para el piloto

- Presentar Klinetrix como una beta de feedback, no como un servicio clínico listo para producción.
- Usar pacientes y episodios ficticios; no copiar datos de pacientes reales a la demo.
- Probar agenda, alta de paciente ficticio, consulta, navegación móvil y soporte. No probar pagos mientras Stripe esté desactivado.
- No presentar funciones internas o no publicadas en demostraciones para clínicas o pacientes.
- Consultar `/status` y `/api/v1/version/` para revisar el estado y el build que atiende la aplicación; el estado del servicio no habilita funciones fuera del catálogo comercial.

## Límites conocidos

Este despliegue corre sobre infraestructura doméstica y depende de la conectividad, energía, router, ISP y host. No representa una oferta de disponibilidad garantizada o SLA y no debe utilizarse para almacenar historias clínicas reales. La beta y sus controles técnicos no sustituyen una evaluación de seguridad, privacidad, cumplimiento sanitario ni asesoramiento jurídico.