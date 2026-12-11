# Estado del rollout de la beta pública

**Última actualización registrada:** 2 de diciembre de 2026  
**Dominio:** <https://telemed.familia-jimenez.es/>  
**Alcance:** beta de evaluación y feedback con datos exclusivamente sintéticos.

Este documento resume el estado operativo conocido del rollout. No sustituye una comprobación en vivo del servidor ni una revisión legal. La configuración privada de Dockge y el estado real de los servicios pueden cambiar después de esta fecha.

## Estado actual

| Área | Estado | Detalle |
|---|---|---|
| Acceso web | Configurado | Cloudflare → Nginx Proxy Manager → Nginx del stack Dockge. HTTPS termina en NPM; Cloudflare usa `Full (strict)` y HTTP redirige a HTTPS. |
| Registro | Abierto y protegido | Turnstile está configurado. El seed global está desactivado; los datos sintéticos, si se generan, corresponden a clínicas nuevas de prueba. |
| Datos de prueba | Obligatorio: sintéticos | No introducir información personal ni clínica real. |
| Correo | Postmark probado | Invitación, recuperación y factura SaaS se probaron con los remitentes generales y de facturación; los mensajes de prueba enviados a `info@telemed.familia-jimenez.es` llegaron al buzón reenviado a Gmail. Esto no demuestra que el plan autorice destinatarios arbitrarios. |
| Remitentes y facturación | Separados | Comunicaciones generales e invitaciones usan `info@telemed.familia-jimenez.es`; facturas y avisos SaaS usan `facturacion@telemed.familia-jimenez.es`. La clínica recibe facturación en su email corporativo configurado o, si falta, en el del owner activo. |
| Redis | Operativo según la última verificación | `/status` debe mostrar el servicio como operativo. |
| Pagos | Desactivados intencionadamente | Stripe no procesa pagos reales durante esta beta. No probar cobros. |
| Videoconsulta | Solo pruebas internas | No está disponible para clínicas ni pacientes, ni como add-on, beta o trial. El equipo de soporte puede probarla desde el backoffice con cuentas y datos sintéticos; una futura oferta requeriría una decisión de producto separada. |

## Pendiente antes de anunciar el registro

- Confirmar los datos legales y de contacto reales en `frontend/app/privacidad/page.tsx`, `frontend/app/contact/page.tsx` y `frontend/app/terminos/page.tsx`.
- Revisar placeholders y promesas públicas de disponibilidad, SLA y soporte. No publicar compromisos que no estén respaldados por la operación; la revisión jurídica corresponde a un profesional.
- Confirmar con Postmark las restricciones de envío a destinatarios externos no autorizados previamente. Hasta entonces, limitar las pruebas a direcciones permitidas y no prometer entrega general.
- Completar y registrar el recorrido del piloto como propietario, médico y recepción, usando solo datos sintéticos; recoger feedback y limpiar únicamente los datos E2E aislados.

## Guía para el piloto

- Presentar Telemed como una beta de feedback, no como un servicio clínico listo para producción.
- Usar pacientes y episodios ficticios; no copiar datos de pacientes reales a la demo.
- Probar agenda, alta de paciente ficticio, consulta, navegación móvil y soporte. No probar pagos mientras Stripe esté desactivado.
- No incluir videoconsultas en demostraciones para clínicas o pacientes; las pruebas internas están reservadas al equipo de soporte y usan datos sintéticos.
- Consultar `/status` y `/api/v1/version/` para revisar el estado y el build que atiende la aplicación; el estado del servicio no habilita videoconsultas para clínicas.

## Límites conocidos

Este despliegue corre sobre infraestructura doméstica y depende de la conectividad, energía, router, ISP y host. No representa una oferta de disponibilidad garantizada o SLA y no debe utilizarse para almacenar historias clínicas reales. La beta y sus controles técnicos no sustituyen una evaluación de seguridad, privacidad, cumplimiento sanitario ni asesoramiento jurídico.