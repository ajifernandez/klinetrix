# FACTURACIÓN Y SISTEMA DE ADD-ONS

**Fecha:** 23 de noviembre de 2026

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
| `Plan` | Planes SaaS (Free, Starter, Professional, Enterprise) |
| `Invoice` | Facturas mensuales con numeración correlativa |
| `ClinicBilling` | Datos fiscales y tarjeta de cada clínica |
| `InvoiceIssuer` | Datos del emisor (nuestra empresa) |
| `InvoicePaymentAttempt` | Historial de intentos de cobro |
| `ClinicUsage` | Uso mensual (consultas, doctores, storage) |
| `ClinicLimitOverride` | Overrides temporales de límites |

### Planes actuales

| Plan | Precio/mes | Doctores incluidos | Usuarios admin | Storage | Exceso doctor |
|------|-----------|-------------------|----------------|---------|---------------|
| Free | 0€ | 2 | 2 | 1 GB | 0€ |
| Starter | 49€ | 1 | 2 | 10 GB | 29€ |
| Professional | 99€ | 3 | 2 | 50 GB | 25€ |
| Enterprise | 249€ | 10 | 2 | 200 GB | 19€ |

### Hallazgos

#### 🔴 Crítico: Sin webhook de Stripe

**Archivo:** `api/webhooks.py`
**Problema:** Solo existe webhook de Postmark. No hay webhook de Stripe para:
- `invoice.payment_failed` — detectar fallos en tiempo real
- `payment_intent.payment_failed` — mismo
- `customer.subscription.updated` — cambios en suscripción
- `checkout.session.completed` — confirmar tarjeta guardada

**Impacto:** El sistema solo detecta fallos cuando `run_billing()` se ejecuta (diario). Si una tarjeta expira, la clínica puede seguir operando hasta el próximo ciclo de facturación.

**Recomendación:** Implementar webhook de Stripe en `/api/v1/webhooks/stripe` con verificación de signature.

#### 🟡 Alto: `run_billing()` sin scheduler automático

**Archivo:** `services/saas_billing.py:232`
**Problema:** `run_billing()` existe pero no hay evidencia de un cron job o scheduler que lo ejecute automáticamente. El endpoint `/billing/invoices/generate/{month}` requiere superadmin manual.

**Impacto:** Si nadie ejecuta `run_billing()`, las facturas no se generan ni se cobran.

**Recomendación:** Añadir un scheduler (APScheduler, Celery Beat, o cron en docker-compose) que ejecute `run_billing()` diariamente.

#### 🟡 Alto: Sin upgrade/downgrade de plan visible

**Problema:** No hay endpoint ni UI para que una clínica cambie de plan por sí misma. Solo el superadmin puede asignar planes (`/billing/clinics/{id}/assign-plan`).

**Impacto:** Una clínica que quiere pasar de Free a Starter no puede hacerlo sin contactar soporte.

**Recomendación:** Implementar self-service plan change en `/admin/subscription` con prorate automático.

#### 🟢 Medio: Trial sin expiry automático ✅ RESUELTO (P1-5)

**Estado anterior:** El plan Free era permanente. No había trial period con expiry. `run_billing()` manejaba `status="trial"` con `trial_ends_at`, pero no había forma de poner una clínica en trial desde el signup.

**Solución implementada:** El signup ahora crea clínicas en `status="trial"` con 14 días de duración y plan Professional. Al expirar, `run_billing()` activa la clínica si tiene tarjeta o la suspende tras 7 días de gracia.

**Archivos modificados:** `backend/app/api/signup.py` (signup con trial), `backend/app/services/saas_billing.py` (expiración, ya existía).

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

### Gating implementado (actualizado 23/11/2026)

| Add-on | Gating a nivel de router | Gating a nivel de endpoint | Gating en UI | Estado |
|--------|-------------------------|---------------------------|--------------|--------|
| `waiting_room` | ✓ `require_addon()` en include_router | — | Verificar | ✓ Blindado |
| `video_consultation` | ✓ `require_addon()` en include_router | — | Verificar | ✓ Blindado |
| `online_booking` | ⚠️ "gated inside consultations.py" | Verificar | Verificar | Parcial |
| `patient_portal` | ❌ Sin gating en include_router | ✓ `clinic_has_addon()` en `current_patient()` | Verificar | Parcial (endpoint OK, router expuesto) |
| `lab_integration` | ❌ Sin gating en include_router | ✓ `_read = Depends(require_addon(ADDON))` en cada endpoint | Verificar | Parcial (endpoint OK, router expuesto) |
| `medical_imaging` | ❌ Sin gating en include_router | ✓ `_addon = Depends(require_addon("medical_imaging"))` en cada endpoint | Verificar | Parcial (endpoint OK, router expuesto) |
| `calendar_sync` | ❌ Sin gating en include_router | ❌ Sin gating | Verificar | **BRECHA** |
| `fhir_export` | ❌ Sin gating en include_router | ❌ Sin gating | Verificar | **BRECHA** |
| `whatsapp_reminders` | ❌ Sin gating en include_router | ✓ `_addon = Depends(require_addon(WHATSAPP_ADDON))` en cada endpoint | Verificar | Parcial (endpoint OK, router expuesto) |
| `whatsapp_reminders` (addons.py) | — | ✓ `require_addon(WHATSAPP_ADDON)` en cada endpoint | Verificar | ✓ Endpoints OK |
| `patient_invoicing` | ❌ Sin gating en include_router | ❌ Sin gating | Verificar | **BRECHA** (aunque es gratis) |

### Hallazgos actualizados

#### 🟡 Alto: 4 add-ons sin gating real — `calendar_sync`, `fhir_export`, `online_booking`, `patient_invoicing`

**Archivo:** `api/api_v1.py:58-62`
**Problema:** `calendar_sync` y `fhir_export` no tienen ningún gating ni a nivel de router ni a nivel de endpoint. `online_booking` tiene gating parcial dentro de `consultations.py`. `patient_invoicing` es gratuito pero sin gating.

**Impacto:** Una clínica en plan Free puede usar `calendar_sync` y `fhir_export` sin haberlos contratado.

**Recomendación:** Añadir gating a estos add-ons cuando se implementen los routers correspondientes.

#### 🟢 Medio: Gating a nivel de endpoint vs router

**Archivo:** `api/api_v1.py`
**Problema:** `patient_portal`, `lab_integration`, `medical_imaging`, y `whatsapp_reminders` tienen gating a nivel de endpoint individual, pero no a nivel de `include_router()`. Esto significa que un atacante puede listar los endpoints OpenAPI sin autenticación y probar cada uno hasta encontrar uno sin gating.

**Impacto:** Bajo en la práctica (los endpoints requieren JWT + permisos), pero no sigue el principio de defensa en profundidad.

**Recomendación:** Añadir `require_addon()` a nivel de `include_router()` para `portal`, `labs`, `imaging`, y `whatsapp_bulk` como capa adicional de seguridad.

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

Idempotencia en memoria, verificación de signature con `STRIPE_WEBHOOK_SECRET`.
Se requiere configurar `STRIPE_WEBHOOK_SECRET` en `.env`.

#### 🟢 Medio: `idempotency_key` basado en attempt number

**Archivo:** `services/saas_billing.py:175`
**Problema:** `idempotency_key=f"inv{inv.id}-att{(inv.payment_attempts or 0) + 1}"` — si `payment_attempts` se incrementa antes del charge y el charge falla, la key puede no ser única en retries.

**Recomendación:** Usar UUID para cada attempt como idempotency key.

---

## 5. RESUMEN POR SEVERIDAD (actualizado 23/11/2026)

| Severidad | Cantidad | Items |
|-----------|----------|-------|
| Crítico | 0 | — |
| Alto | 2 | sin pasarela paciente, RELEASED_NOW bypass, 4 add-ons sin gating (calendar_sync, fhir_export, online_booking, patient_invoicing) |
| Medio | 3 | IVA fijo, idempotency key, gating endpoint vs router (defensa en profundidad) |
| Bajo | 0 | — |

**Nota:** El hallazgo "9 add-ons sin gating" se ha reevaluado. De los 9, 4 ya tienen gating a nivel de endpoint (`patient_portal`, `lab_integration`, `medical_imaging`, `whatsapp_reminders`). Se ha añadido gating a nivel de `include_router()` para estos 4 como capa de defensa en profundidad (P1-1 implementado).
