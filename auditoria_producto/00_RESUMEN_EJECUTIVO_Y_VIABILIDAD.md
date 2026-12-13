# RESUMEN EJECUTIVO Y VIABILIDAD COMERCIAL

**Fecha de revisión:** 13 de diciembre de 2026
**Producto:** Telemed — Plataforma SaaS de gestión clínica y telemedicina
**Autoría:** revisión documental interna basada en el repositorio

> Alcance: revisión documental del código y de los documentos del repositorio; no es una auditoría externa de seguridad, una revisión jurídica ni una validación de producción. Las cifras de conversión y las puntuaciones de versiones anteriores no se han vuelto a medir.

---

## Estado verificado a 13 de diciembre de 2026

- **Catálogo comercial:** cuatro add-ons publicados — reserva online, portal del paciente, recordatorios por WhatsApp y exportación FHIR R4. Para disponibilidad y alcance, prevalece [`docs/ADDONS_CATALOG.md`](../docs/ADDONS_CATALOG.md).
- **Arquitectura:** sigue siendo un monolito modular con una API FastAPI y datos compartidos; las etiquetas de servicio futuro no significan que haya microservicios desplegados. Ver [`docs/FEATURE_BOUNDARIES.md`](../docs/FEATURE_BOUNDARIES.md).
- **Puestos simultáneos:** el backend limita las sesiones de puesto contratadas usando una lease de navegador que se renueva; la lease caduca tras cinco minutos sin renovación. No identifica ni cuenta ordenadores físicos.
- **Videoconsulta:** no disponible para contratación ni promoción comercial; la integración existente es de uso interno/soporte.
- **Recetas:** se retiró la emisión y gestión de nuevas recetas. La exportación RGPD todavía contempla registros históricos.
- **Pagos de pacientes:** el backend controla el procesamiento externo con `PAYMENTS_ENABLED`; el valor predeterminado del código es `1`. Confirmar que el entorno beta lo establece a `0` antes de ofrecer cobros.

## Preparación para demos y producción: no revalidada

El material anterior calificaba el producto con 9/10 para demos; esa puntuación es histórica y no se ha revalidado. Esta revisión documental no ejecutó la aplicación ni probó integraciones, así que no confirma preparación para demos ni para producción. Una demo tampoco demuestra por sí sola cumplimiento legal o preparación operativa.

### Funcionalidades documentadas (la lista resume el desarrollo anterior; no reemplaza la comprobación del estado actual)
- **Landing page:** Incluye precios, FAQ, CTA, banner de cookies y enlaces legales; confirmar los datos de contacto y cualquier claim antes de una campaña.
- **Stripe test mode:** Tarjeta 4242 guardable sin redirigir a Stripe. Webhook SaaS con 5 handlers. Scheduler automático. Self-service plan change con prorate.
- **Seed comercial:** 5 pacientes estrella con historias clínicas completas, facturas, consentimientos y seguros.
- **Email demo:** Panel de emails pendientes en el admin con auto-refresh y botones de copiar.
- **Videoconsulta:** No se ofrece comercialmente ni se incluye en el trial; la integración queda para uso interno/soporte.
- **Trial de 14 días:** Signup crea clínicas en trial con plan Professional.
- **Seguridad:** Login rate limiting, OpenAPI docs deshabilitado en producción.
- **RGPD:** Export ZIP con datos del paciente, borrado con confirmación en dos pasos.
- **Analytics:** Dashboard con 5 métricas clave y gráfico de tendencia.
- **Pagos de pacientes:** existe soporte técnico para Payment Links, pero el procesamiento externo está desactivado en la beta pública salvo habilitación explícita.
- **Add-ons:** cuatro publicados, cuatro no publicados y cuatro no ofrecidos/retirados, según el catálogo consultado el 12 de diciembre de 2026.
- **Redis:** RedisStore centralizado para rate limiting, tokens RGPD, idempotencia de webhooks y log de emails — compartido entre réplicas con fallback a memoria.
- **Recordatorios de trial:** hay emails programados para los hitos de los días 10, 12 y 14; no se ha medido su efecto en conversión.
- **Add-ons en trial:** Se incluyen sin coste solo los complementos activos y publicados. Los de roadmap y retirados siguen bloqueados; al finalizar el trial, el acceso continúa únicamente con los que se contraten.
- **Trial individual por add-on:** El superadmin puede conceder 14 días para un complemento publicado desde `/superadmin/clinics/{id}`; no se pueden probar productos retirados ni los que siguen en validación.
- **Transparencia de consumo:** Barras de progreso y resumen de overage en la UI de add-ons del admin.
- **Soporte visible:** Sección de contacto en la landing con email, teléfono y chat en vivo.
- **Migración de datos:** Importación CSV de pacientes y consultas con plantillas descargables.
- **Onboarding:** Hay una guía de 10 pasos; no implica que todos los clientes puedan completar la configuración sin soporte.
- **Modo oscuro:** Toggle en el header con persistencia en localStorage y detección de preferencia del sistema. Todos los componentes UI con variantes oscuras.
- **Emails profesionales:** 10 templates con branding, tablas HTML compatibles con Gmail/Outlook, botones CTA, alertas de color y footer RGPD.
- **Panel de soporte:** Sistema de tickets integrado — las clínicas crean tickets, el superadmin gestiona todos con filtros, stats y cambio de estado.
- **Audit log mejorado:** Filtros por acción, tipo de recurso y fecha en la API. UI modernizada con stats, filtros dinámicos y búsqueda.
- **Consentimiento explícito:** Validación obligatoria de consentimiento antes de crear registros clínicos. Endpoint de verificación del estado.
- **Status page pública:** Página `/status` con estado en tiempo real de 6 servicios, historial de incidencias, uptime 30 días y panel de gestión en `/superadmin/status`.
- **Páginas legales públicas:** Política de Privacidad (`/privacidad`, 9 secciones RGPD) y Términos y Condiciones (`/terminos`, 14 secciones) — accesibles desde el footer de la landing.
- **Registro de actividades:** Panel `/superadmin/dpo-register` con CRUD; disponer de la herramienta no acredita por sí solo el cumplimiento del Art. 30 RGPD.
- **Tarifa híbrida (P2-29):** Starter 29€, Professional 59€ y Business 119€/mes; incluyen 1/3/6 puestos y 2/6/12 cuentas profesionales. Puestos y profesionales adicionales se cobran por separado; las clínicas existentes conservan sus condiciones anteriores.

---

## Bloqueos P0 del plan original (estado histórico)

### ✅ P0-1: Landing page — RESUELTO
- **Estado:** Rediseñada completamente (543 líneas en `page.tsx`).
- **Secciones:** Hero con CTA dual, 5 pain points, 6 feature cards, tabla mensual híbrida (3 planes, puestos y profesionales), testimonios de ejemplo claramente identificados, FAQ, CTA final, footer, banner cookies RGPD, Schema.org JSON-LD.

### ✅ P0-2: Stripe test mode — RESUELTO
- **Estado:** Endpoint `POST /clinic/billing/card/demo-setup` guarda Visa 4242 sin redirigir. Funciona con FakeGateway y Stripe test mode. Webhook SaaS con 5 handlers. Scheduler automático cada 10 min. Self-service plan change con prorate.

### ✅ P0-3: Seed comercial — RESUELTO
- **Estado histórico:** `commercial_seed.py` generaba 5 pacientes estrella y 18 consultas. El seed actual ya no crea registros de recetas.

### ✅ P0-4: Email demo — RESUELTO
- **Estado:** Panel `/admin/pending-emails` con auto-refresh 5s, badges por tipo, contenido expandible, botones de copiar. Emails almacenados en RedisStore (P2-9).

### P0-5: Videoconsulta demo — implementación histórica, no oferta comercial
- **Estado:** El plan registró una consulta de demostración con sala Jitsi. El acceso a vídeo está limitado a uso interno/soporte; no anunciarlo como una función disponible para clínicas.

---

## CHECKLIST: De Docker Personal + Postmark Free a Producción Real

### Infraestructura
- [ ] Migrar de Docker personal a VPS gestionado (Hetzner, DigitalOcean) o Kubernetes
- [ ] Configurar dominio propio con SSL (Let's Encrypt ya está en nginx)
- [ ] Configurar backups automáticos de PostgreSQL (pg_dump diario + punto en tiempo)
- [ ] Configurar monitoring (Prometheus/Grafana o similar) para alertas de uptime
- [x] Configurar rate limiting real — ✅ RESUELTO (P2-9, RedisStore con fallback a memoria)
- [x] Configurar Redis para rate limiting multi-replica y caching — ✅ RESUELTO (P2-9, `REDIS_URL` opcional)

### Email
- [ ] Migrar de Postmark free a plan pago (o SMTP dedicado) para envío a cualquier dominio
- [ ] Configurar SPF, DKIM, DMARC para el dominio de envío
- [ ] Configurar bounce handling real (el webhook de Postmark existe pero necesita Postmark activo)
- [x] Template de emails profesional — ✅ RESUELTO (P2-21, 10 templates con branding y compatibilidad Gmail/Outlook)

### Pagos
- [x] Stripe test mode configurado — P0-2 ✓ (tarjeta 4242 sin redirigir, FakeGateway fallback)
- [x] Webhook de Stripe SaaS implementado (`POST /webhooks/stripe-saas`) — P1-2 ✓ (5 handlers: payment_failed, payment_succeeded, checkout.session.completed, payment_intent.failed/succeeded)
- [x] Scheduler automático para `run_billing()` — P1-3 ✓ (billing cada 10 min, meses actual y anterior)
- [x] Endpoint manual `POST /admin/billing/run` para demos — P1-3 ✓
- [x] Self-service plan change con prorate — P1-4 ✓ (upgrade/downgrade con invoice/credit note automática)
- [x] Trial de 14 días con plan Professional en signup — P1-5 ✓ (expiración automática vía run_billing)
- [x] Soporte técnico de Payment Links — P2-6 ✓; verificar `PAYMENTS_ENABLED=0` en el entorno beta antes de afirmar que los cobros externos están desactivados.
- [ ] Confirmar que `STRIPE_WEBHOOK_SECRET` está configurado correctamente en cada entorno de despliegue; no guardar ni publicar el valor en esta auditoría.
- [x] Dashboard de Analytics SaaS — P2-18 ✓ (MRR trend, churn, trial conversion, plan distribution, top clinics/addons)
- [ ] Implementar retry con backoff exponencial (actualmente `RETRY_EVERY = 1 día`)
- [ ] Configurar Stripe Tax para cálculo automático de IVA por país

### Seguridad
- [ ] Auditoría de seguridad externa (pentest) antes de lanzar
- [ ] Configurar CORS con orígenes específicos (actualmente `settings.CORS_ORIGINS`)
- [ ] Implementar CSRF protection para formularios
- [ ] Configurar HSTS y security headers en nginx
- [x] Deshabilitar OpenAPI docs en producción — P2-2 ✓ (condicionado a `ENV=production`)
- [x] Login rate limiting — P2-1 ✓ (10 intentos fallidos/hora por IP, ambos endpoints de login)
- [x] Gating de add-ons a nivel de router — P1-1 ✓ (4 routers: portal, labs, imaging, whatsapp) + P2-10 ✓ (2 routers: calendar_sync, fhir_export)
- [x] Configurar audit log de accesos a datos sensibles — ✅ RESUELTO (P2-23, filtros avanzados + UI modernizada)

### RGPD / Legal
- [x] Export de datos del paciente (derecho de portabilidad) — P2-3 ✓ (ZIP con JSON + PDFs, 8 secciones)
- [x] Borrado de paciente con confirmación en dos pasos — P2-4 ✓ (token de 15 min, anonimización completa)
- [x] Tracking de uso por add-on con overage charges — P2-5 ✓ (AddonUsage, /my-plan con addon_usage[])
- [x] Banner de cookies RGPD en la landing — P0-1 ✓ (localStorage persistence)
- [x] Configurar registro de procesamiento de datos (DPO) — ✅ RESUELTO (P2-28, modelo + API + panel superadmin)
- [x] Política de privacidad y términos públicos — ✅ RESUELTO (P2-28, /privacidad y /terminos)
- [x] Implementar consentimiento explícito antes de tratamiento — ✅ RESUELTO (P2-24, validación en API + endpoint de check)

### Operaciones
- [x] Documentación de onboarding para clientes — ✅ RESUELTO (P2-16, guía de 10 pasos en `docs/ONBOARDING.md`)
- [x] Script de migración de datos desde otros sistemas — ✅ RESUELTO (P2-15, importación CSV con plantillas descargables)
- [x] Panel de soporte/tickets integrado — ✅ RESUELTO (P2-22, sistema completo con modelo, API y UI)
- [x] Status page pública — ✅ RESUELTO (P2-27, estado en tiempo real de 6 servicios, historial de incidencias, uptime 30 días)
- [ ] SLA y política de uptime documentada
- [ ] Proceso de escalado de incidencias

---

## PUNTOS FUERTES DEL PRODUCTO

1. **Multi-tenant y RBAC:** el acceso se resuelve por membresía y clínica; la matriz define 18 permisos. La cobertura de aislamiento debe probarse por endpoint y no debe darse por exhaustiva.
2. **Sistema de facturación SaaS completo:** Invoices, credit notes, dunning, retry, suspensión por impago, trials con grace period, webhook Stripe SaaS, scheduler automático.
3. **Catálogo de add-ons controlado:** cuatro productos publicados, cuatro no publicados y cuatro no ofrecidos/retirados según [`docs/ADDONS_CATALOG.md`](../docs/ADDONS_CATALOG.md); los cambios del catálogo pueden modificar estas cantidades.
4. **Cifrado de datos sensibles:** campos protegidos mediante Fernet; no anunciar AES-256 específico sin validar implementación/configuración.
5. **Integración Stripe profesional:** Checkout sessions, cobros off-session, refunds, Payment Links para pacientes, FakeGateway para dev, webhook SaaS con 5 handlers.
6. **Email multi-provider:** Postmark, SMTP, SendGrid con fallback a dev mode + panel de emails pendientes para demos.
7. **Portal del paciente:** Acceso por enlace temporal con verificación.
8. **Impersonation:** Superadmin puede impersonar usuarios para soporte.
9. **Seed comercial:** 5 pacientes estrella con historias clínicas coherentes, facturas, consentimientos y seguros.
10. **Video:** integración técnica no equivale a producto comercial; no se ofrece a clínicas y su acceso es interno/de soporte.
11. **Herramientas de privacidad:** Export ZIP, flujo de anonimización, gestión de consentimiento y banner de cookies; su existencia no garantiza cumplimiento legal.
12. **Analytics dashboard:** 5 métricas clave con gráfico de tendencia para el cliente.
13. **Landing page profesional:** Copywriting orientado a dolor, tabla de precios, testimonios, FAQ, Schema.org.
14. **Infraestructura multi-replica:** RedisStore centralizado con fallback automático a memoria — rate limiting, tokens RGPD, idempotencia de webhooks y log de emails compartidos entre réplicas.
15. **Recordatorios de trial:** Emails programados para los días 10, 12 y 14; el impacto sobre conversión está pendiente de medición.
16. **Transparencia de consumo:** Barras de progreso y resumen de overage en `/admin/subscription` — el cliente ve exactamente cuánto usa y cuánto le cuesta.
17. **Soporte visible:** La landing presenta canales de contacto; verificar que email, teléfono, horario y disponibilidad sean reales antes de publicar.
18. **Importación de datos:** Importación CSV acotada a pacientes y consultas; no es una migración universal ni cubre toda la historia clínica.
19. **Onboarding autónomo:** Guía de 10 pasos accesible desde el admin — reduce las llamadas de soporte.
20. **Modo oscuro:** Toggle en el header con persistencia — mejora la experiencia en guardias nocturnas y la percepción de calidad del producto.
21. **Emails profesionales:** 10 templates con branding consistente, tablas HTML para compatibilidad con clientes de email, botones CTA y footer RGPD — mejora la confianza y las tasas de apertura.
22. **Panel de soporte integrado:** Sistema de tickets con categorías, prioridades, estados y mensajes — las clínicas reportan incidencias sin email y el superadmin gestiona todo desde un panel centralizado.
23. **Trazabilidad de acciones clínicas:** Registro de acciones concretas con filtros por acción, recurso y fecha; cobertura parcial a validar antes de prometer registro exhaustivo.
24. **Consentimiento explícito:** La API valida consentimiento activo en la creación de registros clínicos; esto no acredita por sí solo cumplimiento legal completo.
25. **Status page pública:** expone el estado de servicios e incidencias registrados; no equivale a una garantía de disponibilidad ni a un SLA.
26. **Páginas legales públicas:** Política de Privacidad (9 secciones) y Términos y Condiciones (14 secciones) — accesibles desde el footer; revisar el contenido con asesoría jurídica antes de usarlas como garantía de cumplimiento.
27. **Registro de actividades:** Panel de superadmin con CRUD y fechas de revisión; el registro debe completarse y validarse por la organización y no constituye una certificación ni garantía de cumplimiento.
28. **Pricing híbrido:** Cuota y extras desglosados por puesto simultáneo y profesional nominativo; el backend aplica el límite de sesiones de puesto mediante leases renovables de navegador.

---

## RIESGOS COMERCIALES

1. **Sin diferenciación clara** → ✅ RESUELTO (P0-1, landing rediseñada con propuesta de valor clara)
2. **Plan Free muy generoso** → ✅ RESUELTO (P1-5, trial de 14 días con Professional)
3. **Sin trial period definido** → ✅ RESUELTO (P1-5, expiración automática vía run_billing)
4. **Precios no visibles** → ✅ RESUELTO (P0-1/P2-29, tabla mensual híbrida; sin descuento anual no implementado)
5. **Sin soporte visible:** → ✅ RESUELTO (P2-14, sección de contacto con email, teléfono y chat en la landing)
6. **Sin CAPTCHA real en signup:** → ✅ RESUELTO (P2-11, Cloudflare Turnstile invisible con fallback a honeypot + rate limiting)
7. **Datos en memoria para rate limiting y tokens:** → ✅ RESUELTO (P2-9, RedisStore comparte estado entre réplicas con fallback a memoria).
8. **Sin conversión de trial:** Los trials expiraban sin recordatorio al cliente. → ✅ RESUELTO (P2-12, emails automáticos a los días 10, 12 y 14).
9. **Sin visibilidad de consumo de add-ons:** El cliente no sabía cuánto usaba ni cuánto le costaba el overage. → ✅ RESUELTO (P2-13, barras de progreso y resumen en UI).
10. **Sin soporte visible en la landing:** El prospecto no sabía a quién contactar. → ✅ RESUELTO (P2-14, sección de contacto con email, teléfono y chat).
11. **Sin migración de datos:** La clínica tenía que re-introducir manualmente todos sus pacientes. → ✅ RESUELTO (P2-15, importación CSV con plantillas).
12. **Sin documentación de onboarding:** Cada cliente nuevo requería intervención directa del equipo. → ✅ RESUELTO (P2-16, guía de 10 pasos).
