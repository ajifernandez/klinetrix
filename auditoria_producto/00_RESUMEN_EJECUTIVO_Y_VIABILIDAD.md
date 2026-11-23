# RESUMEN EJECUTIVO Y VIABILIDAD COMERCIAL

**Fecha:** 23 de noviembre de 2026
**Producto:** Telemed — Plataforma SaaS de gestión clínica y telemedicina
**Auditor:** IA (Senior PM + Auditor QA + Director Ventas B2B)

---

## VEREDICTO: CONDICIONAL — NO listo para demos comerciales mañana

El producto tiene un **núcleo técnico sólido** (backend bien estructurado, RBAC completo, facturación SaaS con Stripe, multi-tenant, encriptación AES-256, video Jitsi, portal paciente, add-ons con gating). Sin embargo, existen **bloqueos críticos de presentación y flujo comercial** que harían que una demo en vivo frente a un cliente potencial resulte poco profesional o se interrumpa.

**Puntuación global: 6.5/10** — Viable técnicamente, inmaduro comercialmente.

---

## TOP 5 BLOQUEOS CRÍTICOS (arreglar antes de cualquier demo)

### 🔴 P0-1: Landing page sin poder de conversión
- **Archivo:** `frontend/app/page.tsx`
- **Problema:** La landing es un esqueleto: hero genérico, 6 features sin diferenciación, sin tabla de precios, sin testimonios, sin social proof, sin sección de dolor/solución, sin CTA de demo personalizada. Un prospecto no entiende por qué elegir Telemed frente a competitors.
- **Impacto:** Si envías un link o muestras la web primero, el prospecto no percibe valor.
- **Solución:** Rediseñar completamente con copywriting orientado a dolor, tabla de precios, testimonios placeholder, sección FAQ, CTA dual (probar gratis + solicitar demo).

### 🔴 P0-2: No hay flujo de pago SaaS visible para el cliente
- **Archivos:** `backend/app/services/gateway.py`, `backend/app/services/saas_billing.py`
- **Problema:** Stripe está integrado con `FakeGateway` en dev. No hay webhook de Stripe configurado para eventos como `invoice.payment_failed`, `customer.subscription.updated`, etc. El cobro es puramente off-session (push) sin confirmación pull. Si la tarjeta falla, el sistema lo detecta solo cuando `run_billing()` se ejecuta.
- **Impacto:** En una demo, no se puede mostrar el flujo "añadir tarjeta → pagar factura" de forma realista sin Stripe test keys configuradas.
- **Solución:** Configurar Stripe test mode para demos. Asegurar que `/api/v1/clinic/billing/` permita añadir tarjeta en modo test.

### 🔴 P0-3: Datos demo insuficientes para flujo end-to-end convincente
- **Archivos:** `backend/app/main.py` (`_seed_demo_data`, `seed_demo`), `backend/app/services/demo_seed.py`
- **Problema:** El seed crea 100 pacientes con nombres aleatorios y 1-3 historias clínicas genéricas. Las consultas demo son aleatorias sin coherencia temporal. No hay un "paciente estrella" con historia completa (múltiples visitas, recetas, facturas, consentimientos) que se pueda mostrar en una demo.
- **Impacto:** Una demo con datos genéricos no convence. El prospecto ve pantallas vacías o datos sin sentido.
- **Solución:** Crear un script de seed comercial con 5-10 pacientes con historias completas y coherentes, incluyendo recetas, facturas pagadas, consentimientos firmados, y consultas con diferentes estados.

### 🔴 P0-4: Email en modo dev — flujos críticos no completan en demo
- **Archivo:** `backend/app/services/email.py`
- **Problema:** En dev mode, los emails se imprimen en consola. En una demo en vivo, el flujo de "invitar médico → recibir contraseña temporal → registrarse" no se puede completar visualmente. Lo mismo aplica a recordatorios de cita, envío de facturas al paciente, y portal del paciente.
- **Impacto:** No se puede demostrar el flujo completo de onboarding de un nuevo médico o el envío de factura a un paciente.
- **Solución:** Configurar Postmark o SMTP real para demos. Alternativamente, añadir un panel de "emails pendientes" en el admin que muestre los emails que se habrían enviado con sus enlaces clicables.

### 🔴 P0-5: Videoconsulta (Jitsi) — integración funcional pero sin demo data visible
- **Archivos:** `backend/app/api/video.py`, `frontend/app/video-room/page.tsx`
- **Problema:** Jitsi está integrado pero no hay una consulta en estado `IN_PROGRESS` pre-creada para demostrar la videoconsulta en vivo. El prospecto no puede ver la sala de video funcionando sin crear una consulta desde cero.
- **Impacto:** La videoconsulta es un diferenciador clave. No poder mostrarla en vivo es perder una venta.
- **Solución:** Crear al menos una consulta en estado `IN_PROGRESS` con room Jitsi activa en el seed demo.

---

## CHECKLIST: De Docker Personal + Postmark Free a Producción Real

### Infraestructura
- [ ] Migrar de Docker personal a VPS gestionado (Hetzner, DigitalOcean) o Kubernetes
- [ ] Configurar dominio propio con SSL (Let's Encrypt ya está en nginx)
- [ ] Configurar backups automáticos de PostgreSQL (pg_dump diario + punto en tiempo)
- [ ] Configurar monitoring (Prometheus/Grafana o similar) para alertas de uptime
- [ ] Configurar rate limiting real (actualmente solo in-memory por proceso)
- [ ] Configurar Redis para rate limiting multi-replica y caching

### Email
- [ ] Migrar de Postmark free a plan pago (o SMTP dedicado) para envío a cualquier dominio
- [ ] Configurar SPF, DKIM, DMARC para el dominio de envío
- [ ] Configurar bounce handling real (el webhook de Postmark existe pero necesita Postmark activo)
- [ ] Template de emails profesional (actualmente son HTML inline muy básico)

### Pagos
- [ ] Configurar Stripe en modo test para demos y live para producción
- [x] Webhook de Stripe SaaS implementado (`POST /webhooks/stripe-saas`) — P1-2 ✓
- [x] Scheduler automático para `run_billing()` — P1-3 ✓ (billing cada 10 min, meses actual y anterior)
- [x] Endpoint manual `POST /admin/billing/run` para demos — P1-3 ✓
- [x] Self-service plan change con prorate implementado — P1-4 ✓ (upgrade/downgrade con invoice/credit note automática)
- [x] Trial de 14 días con plan Professional en signup — P1-5 ✓ (expiración automática vía run_billing)
- [ ] Configurar `STRIPE_WEBHOOK_SECRET` en `.env` y registrar el URL en el dashboard de Stripe
- [ ] Implementar retry con backoff exponencial (actualmente `RETRY_EVERY = 1 día`)
- [ ] Configurar Stripe Tax para cálculo automático de IVA por país

### Seguridad
- [ ] Auditoría de seguridad externa (pentest) antes de lanzar
- [ ] Configurar CORS con orígenes específicos (actualmente `settings.CORS_ORIGINS`)
- [ ] Implementar CSRF protection para formularios
- [ ] Configurar HSTS y security headers en nginx
- [x] Deshabilitar OpenAPI docs en producción — P2-2 ✓ (condicionado a `ENV=production`)
- [x] Implementar login rate limiting — P2-1 ✓ (10 intentos fallidos/hora por IP, ambos endpoints de login)
- [x] Implementar export de datos del paciente (RGPD Art. 20) — P2-3 ✓ (ZIP con JSON + PDFs)
- [ ] Configurar audit log de accesos a datos sensibles (parcialmente implementado)

### RGPD / Legal
- [x] Implementar export de datos del paciente (derecho de portabilidad) — P2-3 ✓ (ZIP con JSON + PDFs)
- [x] Implementar borrado de paciente con confirmación en dos pasos (derecho al olvido) — P2-4 ✓ (token de 15 min, anonimización completa)
- [x] Implementar borrado real de paciente (derecho al olvido) — P2-4 ✓ (flujo de dos pasos con token)
- [x] Tracking de uso por add-on con overage charges — P2-5 ✓ (AddonUsage, record_addon_usage, /my-plan con addon_usage[])
- [x] Pasarela de pago para pacientes con Stripe Payment Links — P2-6 ✓ (enlace directo sin cuenta, email automático, webhook existente)
- [ ] Configurar registro de procesamiento de datos (DPO)
- [ ] Añadir banner de cookies en la landing
- [ ] Revisar política de privacidad y términos (existen pero verificar contenido)
- [ ] Implementar consentimiento explícito antes de tratamiento (parcial — `PatientConsent` existe)

### Operaciones
- [ ] Documentación de onboarding para clientes (guía de primer uso)
- [ ] Script de migración de datos desde otros sistemas (Excel, CSV)
- [ ] Panel de soporte/tickets integrado
- [ ] SLA y política de uptime documentada
- [ ] Proceso de escalado de incidencias

---

## PUNTOS FUERTES DEL PRODUCTO

1. **Arquitectura multi-tenant sólida:** Aislamiento por `clinic_id` en todos los modelos, middleware de tenant, y RBAC bien definido.
2. **Sistema de facturación SaaS completo:** Invoices, credit notes, dunning, retry, suspensión por impago, trials con grace period.
3. **Catálogo de add-ons con gating real:** 13 add-ons definidos con `require_addon()` que devuelve 402 si no está contratado.
4. **Encriptación de datos sensibles:** AES-256 (Fernet) en nombres, emails y teléfonos de pacientes.
5. **Integración Stripe profesional:** Checkout sessions para guardar tarjeta, cobros off-session, refunds, FakeGateway para dev.
6. **Email multi-provider:** Postmark, SMTP, SendGrid con fallback a dev mode.
7. **Portal del paciente:** Acceso por enlace temporal con verificación.
8. **Impersonation:** Superadmin puede impersonar usuarios para soporte.
9. **Seed de datos demo:** 100 pacientes, consultas, templates clínicos, servicios, aseguradoras.
10. **Video Jitsi self-hosted:** Integración completa con salas seguras.

---

## RIESGOS COMERCIALES

1. **Sin diferenciación clara:** La landing no comunica por qué Telemed es mejor que alternatives (Clinicly, Medesky, etc.). → ✅ RESUELTO (P0-1, landing rediseñada)
2. **Plan Free muy generoso:** 2 facultativos + 2 admins gratis sin límite de consultas puede atraer free-riders sin intención de pagar. → ✅ RESUELTO (P1-5, trial de 14 días con Professional)
3. **Sin trial period definido:** El plan Free es permanente, no un trial de 14/30 días con expiry. → ✅ RESUELTO (P1-5)
4. **Precios no visibles:** No hay tabla de precios en la landing. El prospecto no sabe cuánto cuesta. → ✅ RESUELTO (P0-1)
5. **Sin soporte visible:** No hay chat, teléfono, ni email de soporte en la landing.
