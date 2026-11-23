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

#### 🟢 Medio: Trial sin expiry automático

**Problema:** El plan Free es permanente. No hay trial period con expiry. `run_billing()` maneja `status="trial"` con `trial_ends_at`, pero no hay forma de poner una clínica en trial desde el signup.

**Impacto:** Las clínicas se quedan en Free indefinidamente sin incentivo a pagar.

**Recomendación:** Considerar cambiar el signup para crear clínicas en `status="trial"` con 14-30 días de grace period.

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
| Pasarela de pago paciente | ❌ | No hay Stripe para pagos de pacientes |
| VeriFactu / cadena hash | ⚠️ | Mencionado en add-on `patient_invoicing` pero verificar implementación |

### Hallazgos

#### 🟡 Alto: Sin pasarela de pago para pacientes

**Problema:** Los pacientes no pueden pagar online. Los payments se marcan manualmente como `COMPLETED`/`PENDING`.

**Impacto:** En una demo, no se puede mostrar un flujo de pago real del paciente. La clínica tiene que cobrar en efectivo/tarjeta en persona.

**Recomendación:** Implementar Stripe Payment Links o Checkout para que los pacientes reciban un enlace de pago.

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

### Gating implementado

| Add-on | Gating en API | Gating en UI | Estado |
|--------|--------------|--------------|--------|
| `waiting_room` | ✓ `require_addon()` en router | Verificar | Backend OK |
| `video_consultation` | ✓ `require_addon()` en router | Verificar | Backend OK |
| `online_booking` | ⚠️ "gated inside consultations.py" | Verificar | Parcial |
| `patient_portal` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `lab_integration` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `medical_imaging` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `calendar_sync` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `fhir_export` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `whatsapp_reminders` | ❌ Sin gating en router | Verificar | **BRECHA** |
| `patient_invoicing` | ❌ Sin gating en router | Verificar | **BRECHA** (aunque es gratis) |

### Hallazgos críticos

#### 🔴 Crítico: 9 de 13 add-ons sin gating real en API

**Archivo:** `api/api_v1.py:46-49`
**Problema:** Solo `waiting_room` y `video_consultation` tienen `require_addon()` a nivel de router. Los demás add-ons (`patient_portal`, `lab_integration`, `medical_imaging`, `calendar_sync`, `fhir_export`, `whatsapp_reminders`) están expuestos sin verificar si la clínica los ha contratado.

**Impacto:** Una clínica en plan Free puede usar funcionalidades de pago simplemente llamando a la API. El gating es solo visual en el frontend.

**Recomendación:** Añadir `require_addon()` a todos los routers que corresponden a add-ons de pago.

#### 🟡 Alto: `RELEASED_NOW` como bypass implícito

**Archivo:** `main.py:62`
**Problema:** `RELEASED_NOW` contiene add-ons que se marcan como `released=True` incluso si estaban `False`. Esto es un mecanismo de deploy, pero no hay gating de uso.

**Impacto:** Un add-on marcado como `released` es funcional para todas las clínicas sin que hayan pagado.

**Recomendación:** Separar `released` (el código existe) de `enabled` (la clínica lo ha contratado).

#### 🟢 Medio: Pricing models no implementados completamente

**Problema:** Los modelos `metered` y `per_unit` están definidos en el catálogo pero no hay evidencia de:
- Tracking de uso por add-on (solo `ClinicUsage` general)
- Cálculo de overage charges en `calculate_monthly_bill()`
- Límites por add-on en `clinic_has_addon()`

**Impacto:** WhatsApp reminders y video consultation tienen pricing metered pero no se cobra el overage.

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
| Webhook de Stripe | ❌ | No implementado |
| PaymentIntent tracking | ✓ | `gateway_id` en Invoice |
| Refund | ✓ | `refund()` en gateway |

### Hallazgos

#### 🟡 Alto: Sin webhook de Stripe

Ver sección 1. Sin webhook, el sistema no reacciona a eventos de Stripe en tiempo real.

#### 🟢 Medio: `idempotency_key` basado en attempt number

**Archivo:** `services/saas_billing.py:175`
**Problema:** `idempotency_key=f"inv{inv.id}-att{(inv.payment_attempts or 0) + 1}"` — si `payment_attempts` se incrementa antes del charge y el charge falla, la key puede no ser única en retries.

**Recomendación:** Usar UUID para cada attempt como idempotency key.

---

## 5. RESUMEN POR SEVERIDAD

| Severidad | Cantidad | Items |
|-----------|----------|-------|
| Crítico | 2 | Sin webhook Stripe, 9 add-ons sin gating |
| Alto | 4 | run_billing sin scheduler, sin self-service plan change, sin pasarela paciente, RELEASED_NOW bypass |
| Medio | 3 | Trial sin expiry, IVA fijo, idempotency key |
| Bajo | 0 | — |
