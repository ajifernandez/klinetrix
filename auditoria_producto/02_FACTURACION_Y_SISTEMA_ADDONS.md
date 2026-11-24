# FACTURACIÓN Y SISTEMA DE ADD-ONS

**Fecha:** 24 de noviembre de 2026 (actualizado con tarifa híbrida v2, 41 tareas completadas)

---

## 1. FACTURACIÓN SaaS (Plataforma → Clínica)

### Arquitectura actual

**Archivos clave:**
- `backend/app/services/saas_billing.py` — Lógica principal de facturación
- `backend/app/services/gateway.py` — Integración Stripe (o FakeGateway)
- `backend/app/services/billing.py` — Cálculo de facturas mensuales
- `backend/app/api/billing.py` — Endpoints de gestión (superadmin)
- `backend/app/models/plan.py` — Plan, Invoice, ClinicUsage, ClinicLimitOverride
- `backend/app/models/saas.py` — ClinicBilling, InvoiceIssuer, InvoicePaymentAttempt

### Flujo de facturación

1. **Generación:** `run_billing(db, month)` itera clínicas activas y genera invoice si no existe
2. **Registro:** `register_invoice()` asigna número correlativo, calcula IVA, fija parties
3. **Cobro:** `charge_invoice()` cobra off-session contra la tarjeta guardada en Stripe
4. **Retry:** Hasta 3 intentos automáticos con 1 día entre intentos
5. **Dunning:** Email de recordatorio en cada retry y al bloquear
6. **Suspensión:** Tras 3 fallos, la clínica se suspende (`status="suspended"`)
7. **Reactivación:** `reactivate_if_clear()` al pagar o al aplicar credit note completa

### Modelos de datos

| Modelo | Propósito |
|--------|-----------|
| `Plan` | Planes SaaS disponibles (Starter, Professional, Business) |
| `Invoice` | Facturas mensuales con numeración correlativa |
| `ClinicBilling` | Datos fiscales y tarjeta de cada clínica |
| `InvoiceIssuer` | Datos del emisor (nuestra empresa) |
| `InvoicePaymentAttempt` | Historial de intentos de cobro |
| `ClinicUsage` | Uso mensual (consultas, doctores, storage) |
| `ClinicLimitOverride` | Overrides temporales de límites |
| `ClinicPlanOverride` | Condiciones comerciales individuales, incluidos términos heredados |

### Planes actuales — tarifa híbrida v2 (P2-29)

| Plan | Base/mes | Puestos incluidos | Profesionales nominativos incluidos | Puesto extra/mes | Profesional extra/mes | Admins incluidos | Storage |
|------|---------:|------------------:|------------------------------------:|-----------------:|----------------------:|-----------------:|--------:|
| Starter | 29€ | 1 | 2 | 15€ | 8€ | 2 + owner | 10 GB |
| Professional | 59€ | 3 | 6 | 14€ | 6€ | 2 + owner | 50 GB |
| Business | 119€ | 6 | 12 | 13€ | 5€ | 2 + owner | 200 GB |

Pacientes y consultas son ilimitados. Los precios son mensuales antes de IVA. Cada profesional usa una cuenta nominativa; el puesto es una cantidad contractual configurada por superadmin, no un dispositivo detectado ni una sesión bloqueada automáticamente. Los administrativos extra cuestan 5€/mes.

Al actualizar el catálogo, las clínicas que ya tenían un plan conservan el precio/límites anteriores mediante condiciones heredadas. Para ellas el precio de puestos queda en 0€ hasta el máximo configurable de 500; no se les añade un cargo inesperado. Cambiar su plan requiere contacto con soporte.

### Hallazgos

#### ✅ RESUELTO: Webhook de Stripe — P1-2

**Estado anterior (Crítico):** Solo existía webhook de Postmark. No había webhook de Stripe para detectar fallos en tiempo real.

**Solución implementada:** Endpoint `POST /webhooks/stripe-saas` en `webhooks.py` con:
- Verificación de signature con `stripe.Webhook.construct_event()`.
- 5 handlers: `invoice.payment_failed` (suspende clínica), `invoice.payment_succeeded` (reactiva), `checkout.session.completed` (guarda tarjeta), `payment_intent.payment_failed` (registra fallo), `payment_intent.succeeded` (marca pagada).
- Idempotencia en RedisStore (P2-9) — compartido entre réplicas con fallback a memoria.
- Separación clara con `payments.py` (que maneja pagos paciente→clínica).

**Estado:** ✅ `STRIPE_WEBHOOK_SECRET` configurado en `.env` (P2-17). Pendiente verificar con el test helper de Stripe Dashboard.

#### ✅ RESUELTO: Scheduler automático — P1-3

**Estado anterior (Alto):** `run_billing()` existía pero no se ejecutaba automáticamente.

**Solución implementada:**
- `SAAS_BILLING_AUTO=1` por defecto en `reminder_scheduler.py`.
- Procesa mes actual Y anterior cada 10 minutos.
- Endpoint manual `POST /admin/billing/run` para triggers on-demand (solo it_admin/owner/superuser).
- Error handling por mes: si un mes falla, el otro sigue procesándose.

**Limitación:** En producción con >1 réplica, cada réplica ejecuta `run_billing()` independientemente (es idempotente, pero carga innecesaria).

#### ✅ RESUELTO: Self-service plan upgrade — P1-4

**Estado anterior (Alto):** No había forma de cambiar de plan sin contactar soporte.

**Solución implementada:**
- `prorate_amount()` en `billing.py` calcula la diferencia proporcional.
- `GET /clinic/billing/prorate` para previsualizar el prorrateo.
- `POST /clinic/billing/plan` mejorado con prorate automático (upgrade → invoice cobrada; downgrade → credit note).
- UI en `/admin/subscription` muestra el prorrateo antes de confirmar.

**Estado actualizado (P2-29):** El prorrateo contempla cuota base y extras por profesional, puesto y administrativo. Los add-ons no cambian al cambiar de plan y quedan fuera de la diferencia. Las clínicas con precio personalizado o descuentos activos deben contactar soporte.

#### 🟢 Medio: Trial sin expiry automático ✅ RESUELTO (P1-5)

**Estado anterior:** El plan Free era permanente. No había trial period con expiry. `run_billing()` manejaba `status="trial"` con `trial_ends_at`, pero no había forma de poner una clínica en trial desde el signup.

**Solución implementada:** El signup ahora crea clínicas en `status="trial"` con 14 días de duración y plan Professional. Al expirar, `run_billing()` activa la clínica si tiene tarjeta o la suspende tras 7 días de gracia.

**Archivos modificados:** `backend/app/api/signup.py` (signup con trial), `backend/app/services/saas_billing.py` (expiración, ya existía).

#### 🟢 Medio: Add-ons no disponibles durante trial ✅ RESUELTO (P2-20)

**Estado anterior:** Durante los 14 días de trial, las clínicas no podían probar los add-ons (videoconsulta, WhatsApp, portal del paciente, etc.) porque `require_addon()` devolvía 402. El cliente no veía el valor completo del producto, lo que reducía la conversión a pago.

**Solución implementada:** `permissions.py` ahora detecta `clinic.status == "trial"` y bypass del gating de add-ons. Las clínicas en trial tienen acceso a TODOS los add-ons activos del catálogo. Al expirar el trial, el gating funciona normalmente según los add-ons contratados.

**Archivos modificados:** `backend/app/core/permissions.py` (`_clinic_is_in_trial()`, `clinic_has_addon()`, `enabled_addons()`, `require_addon()`).

#### 🟢 Medio: IVA fijo en issuer

**Archivo:** `services/saas_billing.py:75-77`
**Problema:** El IVA se calcula desde `issuer.vat_rate` (fijo). No hay soporte para diferentes tasas por país o exenciones.

**Impacto:** Si facturas a clínicas en Latam, el IVA español (21%) no aplica.

**Recomendación:** Añadir `vat_rate` por factura basado en el país del buyer.

---

## 2. FACTURACIÓN Clínica → Paciente

### Arquitectura actual

**Archivos clave:**
- `backend/app/models/clinic_ops.py` — PatientInvoice, PatientInvoiceLine, PatientPackage
- `backend/app/api/payments.py` — Pagos de consultas
- `backend/app/api/financial.py` — Dashboard financiero
- `backend/app/models/consultation.py` — Payment vinculado a Consultation

### Estado actual

| Componente | Estado | Notas |
|------------|--------|-------|
| `Payment` model | ✓ | Vinculado a `Consultation`, con `PaymentStatus` enum |
| `PatientInvoice` model | ✓ | Facturas con numeración, líneas, estado de email |
| Generación de PDF | ⚠️ | `services/pdfs.py` existe pero verificar contenido |
| Envío por email | ✓ | `send_patient_invoice()` con PDF adjunto |
| Webhook Postmark | ✓ | Tracking de delivery/bounce |
| Pasarela de pago paciente | ✓ | Stripe Payment Links vía `POST /payments/patient/{id}/create-link` (P2-6) |
| VeriFactu / cadena hash | ⚠️ | Mencionado en add-on `patient_invoicing` pero verificar implementación |

### Hallazgos

#### ✅ Resuelto (P2-6): Pasarela de pago para pacientes implementada

**Estado previo:** Los pacientes no podían pagar online. Los payments se marcaban manualmente como `COMPLETED`/`PENDING`.

**Resuelto con P2-6:**
- Endpoint `POST /payments/patient/{consultation_id}/create-link` genera un Stripe Payment Link.
- El paciente paga en la página segura de Stripe sin crear cuenta en la plataforma.
- Email automático con el enlace de pago y botón estilizado "Pagar consulta".
- `create_payment_link()` añadido a `StripeGateway` y `FakeGateway`.
- El webhook existente (`handle_checkout_session_completed`) marca `Payment.COMPLETED` y `Consultation.CONFIRMED` al pagar.
- En FakeGateway, el link es un URL fake — para demos usar `register-payment` manualmente.

#### 🟢 Medio: `patient_invoicing` add-on con precio 0€

**Archivo:** `main.py:58`
**Problema:** El add-on `patient_invoicing` tiene precio 0€ y está marcado como `released=True`. Es un add-on gratuito que todos tienen.

**Impacto:** No genera revenue pero sí complejidad de mantenimiento.

**Recomendación:** Considerar integrarlo como feature del plan base en lugar de add-on, o cobrar por él si añade valor (VeriFactu, envío automático).

---

## 3. SISTEMA DE ADD-ONS

### Catálogo actual (13 add-ons)

| Code | Nombre | Precio | Modelo | Released | Unidades incluidas |
|------|--------|--------|--------|----------|-------------------|
| `whatsapp_reminders` | Recordatorios WhatsApp | 29€ | metered | ✓ | 300 mensajes (0.06€/extra) |
| `online_booking` | Reserva online | 19€ | flat | ✓ | — |
| `waiting_room` | Sala de espera virtual | 19€ | flat | ✓ | — |
| `video_consultation` | Videoconsulta | 35€ | metered | ✓ | 600 min (0.03€/min extra) |
| `patient_portal` | Portal del paciente | 39€ | flat | ✓ | — |
| `insurer_gateway` | Pasarela aseguradoras | 59€ | flat | ✗ | — |
| `signature_pad` | Firma biométrica | 9€ | per_unit | ✗ | — |
| `lab_integration` | Integración laboratorios | 49€ | flat | ✓ | — |
| `medical_imaging` | Imagen médica | 59€ | flat | ✓ | — |
| `calendar_sync` | Sync calendarios | 9€ | per_user | ✓ | — |
| `e_signature` | Firma electrónica | 19€ | flat | ✗ | — |
| `fhir_export` | Interoperabilidad FHIR | 49€ | flat | ✓ | — |
| `patient_invoicing` | Facturación paciente | 0€ | flat | ✓ | — |

### Gating implementado (actualizado post-P1-1)

| Add-on | Gating a nivel de router | Gating a nivel de endpoint | Estado |
|--------|-------------------------|---------------------------|--------|
| `waiting_room` | ✓ `require_addon()` en include_router | — | ✓ Blindado |
| `video_consultation` | ✓ `require_addon()` en include_router | — | ✓ Blindado |
| `patient_portal` | ✓ `require_addon()` en include_router (P1-1) | ✓ `clinic_has_addon()` en endpoints | ✓ Blindado (defensa en profundidad) |
| `lab_integration` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | ✓ Blindado (defensa en profundidad) |
| `medical_imaging` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | ✓ Blindado (defensa en profundidad) |
| `whatsapp_reminders` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | ✓ Blindado (defensa en profundidad) |
| `online_booking` | ⚠️ Gating parcial en `consultations.py` | ✓ Dentro de endpoints | Parcial |
| `calendar_sync` | ✓ `require_addon()` en include_router (P2-10) | ✓ Dentro de endpoints | ✓ Blindado (defensa en profundidad) |
| `fhir_export` | ✓ `require_addon()` en include_router (P2-10) | ✓ Dentro de endpoints | ✓ Blindado (defensa en profundidad) |
| `patient_invoicing` | ❌ Sin gating | ❌ Sin gating | Bajo riesgo (0€) |

### Hallazgos actualizados

#### ✅ RESUELTO (P1-1): Gating a nivel de router para 4 add-ons

**Estado anterior (Medio):** `patient_portal`, `lab_integration`, `medical_imaging`, y `whatsapp_reminders` tenían gating solo a nivel de endpoint individual. Los routers estaban expuestos.

**Solución implementada:** Se añadió `require_addon()` a nivel de `include_router()` para:
- `portal_router` → `require_addon("patient_portal")`
- `labs_router` → `require_addon("lab_integration")`
- `imaging_router` → `require_addon("medical_imaging")`
- `whatsapp_bulk_router` → `require_addon("whatsapp_reminders")`

El gating a nivel de router devuelve 402 inmediatamente sin ejecutar lógica de endpoint. Los endpoints individuales mantienen su gating como capa secundaria (defensa en profundidad).

#### ✅ RESUELTO (P2-10): Routers dedicados para `calendar_sync` y `fhir_export`

**Estado anterior (Medio):** `calendar_sync` y `fhir_export` no tenían routers dedicados. Sus endpoints vivían en `agenda.py` y `rgpd.py` respectivamente, con gating solo a nivel de endpoint.

**Solución implementada:**
- `calendar_sync.py` (90 líneas): Router dedicado con 3 endpoints — `GET /ical-link`, `POST /ical-link/reset`, `GET /ical/{token}.ics`. Gating a nivel de router con `require_addon("calendar_sync")`.
- `fhir_export.py` (171 líneas): Router dedicado con 1 endpoint — `GET /export/{patient_id}/fhir`. Gating a nivel de router con `require_addon("fhir_export")`.
- Ambos registrados en `api_v1.py` con `include_router(..., dependencies=[Depends(require_addon(...))])`.
- Endpoints originales en `agenda.py` y `rgpd.py` reemplazados por comentarios apuntando a los nuevos routers.

El gating a nivel de router devuelve 402 inmediatamente sin ejecutar lógica de endpoint, completando la defensa en profundidad para todos los add-ons con router.

#### 🟢 Bajo: `patient_invoicing` sin gating (add-on gratuito)

**Problema:** `patient_invoicing` tiene precio € y está marcado como `released=True`. Es un add-on gratuito que todos tienen.

**Impacto:** Ninguno — es intencionalmente gratuito.

#### 🟡 Medio: `online_booking` con gating parcial

**Problema:** `online_booking` tiene gating dentro de `consultations.py` pero no a nivel de router (no tiene router dedicado).

**Impacto:** Bajo — el gating en endpoints funciona, pero no hay defensa en profundidad a nivel de router.

#### 🟡 Alto: `RELEASED_NOW` como bypass implícito

**Archivo:** `main.py:62`
**Problema:** `RELEASED_NOW` contiene add-ons que se marcan como `released=True` incluso si estaban `False`. Esto es un mecanismo de deploy, pero no hay gating de uso.

**Impacto:** Un add-on marcado como `released` es funcional para todas las clínicas sin que hayan pagado.

**Recomendación:** Separar `released` (el código existe) de `enabled` (la clínica lo ha contratado).

#### ✅ Resuelto (P2-5): Pricing models implementados

**Estado previo:** Los modelos `metered` y `per_unit` estaban definidos en el catálogo pero sin tracking ni overage.

**Resuelto con P2-5:**
- Tracking de uso por add-on: `AddonUsage` tabla + `record_addon_usage()` en cada envío WhatsApp y al terminar videoconsultas.
- Cálculo de overage charges: `addon_charges()` en `billing.py` cobra `(used - included) * unit_price` para add-ons medidos.
- Visibilidad: `GET /billing/my-plan` devuelve `addon_usage[]` con uso actual, bundle incluido y overage por add-on.

**Recomendación:** Implementar tracking de uso por add-on y cálculo de overage en la factura mensual.

---

## 4. INTEGRACIÓN STRIPE

### Estado actual

| Componente | Estado | Notas |
|------------|--------|-------|
| `StripeGateway` class | ✓ | Checkout setup, charge, refund |
| `FakeGateway` class | ✓ | Para dev/testing |
| `is_live()` detection | ✓ | Detecta keys reales vs placeholder |
| Checkout session (setup mode) | ✓ | Tarjeta se guarda sin tocar datos sensibles |
| Off-session charge | ✓ | Cobra contra tarjeta guardada |
| Webhook de Stripe SaaS | ✓ | `POST /webhooks/stripe-saas` en `webhooks.py` (P1-2) |
| Webhook de Stripe (pagos paciente) | ✓ | `POST /payments/webhook` en `payments.py` (existente) |
| Scheduler automático `run_billing()` | ✓ | `reminder_scheduler.py` con `SAAS_BILLING_AUTO=1` (P1-3) |
| Trigger manual de billing | ✓ | `POST /admin/billing/run` en `admin.py` (P1-3) |
| Self-service plan change | ✓ | `POST /clinic/billing/plan` con prorate en `clinic.py` (P1-4) |
| Prorate preview | ✓ | `GET /clinic/billing/prorate` en `clinic.py` (P1-4) |
| PaymentIntent tracking | ✓ | `gateway_id` en Invoice |
| Refund | ✓ | `refund()` en gateway |

### Hallazgos

#### ✅ Resuelto: Webhook de Stripe SaaS implementado

**Archivo:** `api/webhooks.py` (líneas 148-398)

El webhook `POST /webhooks/stripe-saas` maneja 5 eventos de facturación SaaS:
- `invoice.payment_failed` → suspende clínica
- `invoice.payment_succeeded` → reactiva clínica
- `checkout.session.completed` (setup) → guarda tarjeta
- `payment_intent.payment_failed` → registra fallo
- `payment_intent.succeeded` → marca invoice pagada

Idempotencia en RedisStore (P2-9), verificación de signature con `STRIPE_WEBHOOK_SECRET`.
✅ `STRIPE_WEBHOOK_SECRET` configurado en `.env` (P2-17). Verificar con el test helper de Stripe Dashboard.

#### 🟢 Medio: `idempotency_key` basado en attempt number

**Archivo:** `services/saas_billing.py:175`
**Problema:** `idempotency_key=f"inv{inv.id}-att{(inv.payment_attempts or 0) + 1}"` — si `payment_attempts` se incrementa antes del charge y el charge falla, la key puede no ser única en retries.

**Recomendación:** Usar UUID para cada attempt como idempotency key.

---

## 5. RESUMEN POR SEVERIDAD (actualizado 23/11/2026)

| Severidad | Cantidad | Items |
|-----------|----------|-------|
| Crítico | 0 | — |
| Alto | 1 | RELEASED_NOW como bypass implícito |
| Medio | 2 | IVA fijo, idempotency key, gating parcial (online_booking) |
| Bajo | 1 | `patient_invoicing` sin gating (0€, intencional) |

**Nota:** El hallazgo "9 add-ons sin gating" se ha reevaluado. De los 9, 6 tienen gating a nivel de router con defensa en profundidad: `patient_portal`, `lab_integration`, `medical_imaging`, `whatsapp_reminders` (P1-1) y `calendar_sync`, `fhir_export` (P2-10). La pasarela de pago para pacientes se ha implementado con P2-6 (Stripe Payment Links). La idempotencia del webhook Stripe ahora usa RedisStore (P2-9). P2-20 permite que las clínicas en trial accedan a TODOS los add-ons sin gating. P2-21 reemplaza los emails inline por 10 templates profesionales. P2-25 permite trial individual de add-ons durante 14 días. P2-26 valida datos fiscales antes de upgrade a plan de pago. P2-27 añade status page pública con transparencia operativa. P2-28 añade páginas legales públicas y registro DPO (Art. 30 RGPD).
