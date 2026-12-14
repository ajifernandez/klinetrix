# FACTURACIÓN Y SISTEMA DE ADD-ONS

**Revisión documental:** 13 de diciembre de 2026

> La disponibilidad comercial de este informe se corrigió contra [`docs/ADDONS_CATALOG.md`](../docs/ADDONS_CATALOG.md), verificado el 12 de diciembre. Los add-ons que siguen en el código no necesariamente están publicados ni se pueden contratar.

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
4. **Retry:** Hasta 4 intentos automáticos con 1 día entre intentos
5. **Dunning:** Email de recordatorio en cada retry y al bloquear
6. **Suspensión:** Tras 4 fallos, la clínica se suspende (`status="suspended"`)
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

Pacientes y consultas son ilimitados. Los precios son mensuales antes de IVA. Cada profesional usa una cuenta nominativa; el número de puestos se configura por clínica y el backend aplica ese límite a sesiones de navegador mediante leases renovables de cinco minutos. No se cuenta el número de ordenadores físicos. Los administrativos extra cuestan 5€/mes.

Al actualizar el catálogo, las clínicas que ya tenían un plan conservan el precio/límites anteriores mediante condiciones heredadas. Para ellas el precio de puestos queda en 0€ hasta el máximo configurable de 500; no se les añade un cargo inesperado. Cambiar su plan requiere contacto con soporte.

### Hallazgos

#### ✅ RESUELTO: Webhook de Stripe — P1-2

**Estado anterior (Crítico):** Solo existía webhook de Postmark. No había webhook de Stripe para detectar fallos en tiempo real.

**Solución implementada:** Endpoint `POST /webhooks/stripe-saas` en `webhooks.py` con:
- Verificación de signature con `stripe.Webhook.construct_event()`.
- 5 handlers: `invoice.payment_failed` (suspende clínica), `invoice.payment_succeeded` (reactiva), `checkout.session.completed` (guarda tarjeta), `payment_intent.payment_failed` (registra fallo), `payment_intent.succeeded` (marca pagada).
- Idempotencia en RedisStore (P2-9) — compartido entre réplicas con fallback a memoria.
- Separación clara con `payments.py` (que maneja pagos paciente→clínica).

**Estado:** La auditoría anterior anotó `STRIPE_WEBHOOK_SECRET` en `.env`; esta revisión no inspeccionó la configuración efectiva. Confirmar el secreto en cada entorno y probar la firma con Stripe Dashboard antes de producción.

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

#### ✅ Actualizado: acceso a add-ons durante el trial (1 de diciembre de 2026)

El comportamiento anterior habilitaba todos los add-ons activos en trial, incluidos productos no publicados. Eso podía hacer parecer disponible una función que no se ofrecía.

**Comportamiento actual:** `clinic_has_addon()` permite durante el trial solo add-ons activos y publicados. Los complementos de desarrollo o retirados siguen bloqueados; el trial no genera cargos por consumo adicional, y después solo continúa el acceso que se haya contratado.

La respuesta de suscripción y la UI identifican `trial_included`; la landing consulta los precios publicados al endpoint de catálogo.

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
| Pasarela de pago paciente | Configurable | Existe Stripe Payment Links; `PAYMENTS_ENABLED` controla el cobro. El código usa `1` por defecto, así que verificar que el entorno beta lo establece a `0` antes de ofrecer pagos externos. |
| VeriFactu / cadena hash | No acreditado | No usar como claim de conformidad ni certificación |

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
- Este soporte técnico no significa que los pagos de pacientes estén habilitados en producción; `PAYMENTS_ENABLED` debe verificarse en el entorno de despliegue antes de ofrecer cobros online (el valor por defecto del código es `1`).

#### ✅ Resuelto: facturación al paciente como funcionalidad base

La facturación a pacientes permanece en el producto base, pero ya no se registra ni se cobra como add-on. No se debe presentar la cadena hash como certificación o conformidad VeriFactu.

---

## 3. SISTEMA DE ADD-ONS

### Catálogo comercial (estado verificado el 12 de diciembre de 2026)

La respuesta vigente de `GET /api/v1/addons/catalog` contiene cuatro productos. Los precios son mensuales antes de IVA y una condición comercial acordada por clínica puede sustituir el precio estándar.

| Código | Nombre comercial | Precio de catálogo | Estado / alcance |
|--------|------------------|-------------------:|------------------|
| `online_booking` | Reserva online | 19€/mes | Publicado; solicitud de cita pendiente de confirmación por email |
| `patient_portal` | Portal del paciente | 39€/mes | Publicado; citas, documentos y facturas disponibles mediante enlace |
| `whatsapp_reminders` | Recordatorios por WhatsApp | 29€/mes; 300 mensajes incluidos, 0,06€/extra | Publicado; automatización WhatsApp Web, no API oficial de Meta |
| `fhir_export` | Exportación FHIR R4 | 49€/mes | Publicado; Bundle unidireccional `Patient`, `Encounter` y `Consent`; sin prescripciones ni receptor validado |

No publicados actualmente: `waiting_room`, `lab_integration`, `medical_imaging` y `calendar_sync`. No ofrecerlos ni activarlos como productos contratables mientras sigan fuera del catálogo público.

No ofrecidos/retirados: `e_signature` (no prometer firma cualificada ni validez legal), `insurer_gateway` (no existe integración directa con aseguradoras), `signature_pad` (no se vende hardware) y `patient_invoicing` (la facturación al paciente es funcionalidad base, no add-on). La videoconsulta tampoco se ofrece como producto comercial; su integración técnica es para uso interno/soporte.

### Gating técnico y disponibilidad comercial

Que un endpoint tenga `require_addon()` no significa que el add-on esté publicado o a la venta. La oferta vigente es la tabla anterior; los productos no publicados se mantienen bloqueados para contratación.

La tabla registra la configuración descrita en la revisión anterior; no se volvió a probar cada router en esta actualización. “Gated” no equivale a una auditoría completa de autorización.

| Add-on | Gating a nivel de router | Gating a nivel de endpoint | Estado |
|--------|-------------------------|---------------------------|--------|
| `waiting_room` | ✓ `require_addon()` en include_router | — | Gated; no publicado |
| `video_consultation` | ✓ `require_addon()` en include_router | — | Gated; no publicado ni disponible en trial |
| `patient_portal` | ✓ `require_addon()` en include_router (P1-1) | ✓ `clinic_has_addon()` en endpoints | Gating documentado; no revalidado |
| `lab_integration` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | Gating documentado; no revalidado |
| `medical_imaging` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | Gating documentado; no revalidado |
| `whatsapp_reminders` | ✓ `require_addon()` en include_router (P1-1) | ✓ `require_addon()` en endpoints | Gating documentado; no revalidado |
| `online_booking` | ⚠️ Gating parcial en `consultations.py` | ✓ Dentro de endpoints | Parcial |
| `calendar_sync` | ✓ `require_addon()` en include_router (P2-10) | ✓ Dentro de endpoints | Gating documentado; no revalidado |
| `fhir_export` | ✓ `require_addon()` en include_router (P2-10) | ✓ Dentro de endpoints | Gating documentado; no revalidado |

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

#### ✅ Actualización: trial, productos retirados y catálogo público

- El trial habilita únicamente add-ons activos y publicados; el resto permanece gated, no se factura y se informa como no disponible.
- Los códigos `insurer_gateway`, `signature_pad` y `patient_invoicing` quedan inactivos y no pueden reactivarse desde la API comercial.
- iCal se cobra por clínica, no por usuario administrativo; sus metadatos de catálogo y condiciones semilla se alinearon.
- La landing obtiene precios del endpoint de catálogo para evitar mantener importes duplicados en el frontend.

#### 🟡 Medio: `online_booking` con gating parcial

**Problema:** `online_booking` tiene gating dentro de `consultations.py` pero no a nivel de router (no tiene router dedicado).

**Impacto:** Bajo — el gating en endpoints funciona, pero no hay defensa en profundidad a nivel de router.

#### ✅ Resuelto: retirada de `RELEASED_NOW`

Ya no se fuerza la publicación de add-ons al arrancar. La bandera `released` controla oferta y acceso; durante trial se aplica solo a productos publicados y al terminar se requiere contratación explícita.

#### ✅ Resuelto (P2-5): Pricing models implementados

**Estado previo:** Los modelos `metered` y `per_unit` estaban definidos en el catálogo pero sin tracking ni overage.

**Resuelto con P2-5:**
- Tracking de uso por add-on: `AddonUsage` tabla + `record_addon_usage()` en cada envío WhatsApp y al terminar videoconsultas.
- Cálculo de overage charges: `addon_charges()` en `billing.py` cobra `(used - included) * unit_price` para add-ons medidos.
- Visibilidad: `GET /billing/my-plan` devuelve `addon_usage[]` con uso actual, bundle incluido y overage por add-on.

El tracking y cálculo de overage ya existen. Durante el trial se muestran consumos, pero no se cobran; la clínica solo conserva el add-on si lo contrata después.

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
La documentación anterior indicaba que `STRIPE_WEBHOOK_SECRET` estaba en `.env`; no se verificó aquí el valor efectivo. Confirmar su inyección segura por entorno y validar la firma antes de producción.

#### 🟢 Medio: `idempotency_key` basado en attempt number

**Archivo:** `services/saas_billing.py:175`
**Problema:** `idempotency_key=f"inv{inv.id}-att{(inv.payment_attempts or 0) + 1}"` — si `payment_attempts` se incrementa antes del charge y el charge falla, la key puede no ser única en retries.

**Recomendación:** Usar UUID para cada attempt como idempotency key.

---

## 5. RESUMEN DE HALLAZGOS TÉCNICOS (add-ons y facturación)

| Estado | Cantidad | Items |
|--------|----------|-------|
| Resuelto en catálogo | 4 | Trial limitado a publicados; `RELEASED_NOW` retirado; iCal tarifa plana; tres códigos comerciales retirados |
| Pendiente técnico | 3 | IVA por jurisdicción, idempotency key de cobro, defensa de router para `online_booking` |
| Pendiente operativo | 1 | Habilitar pago de pacientes solo tras completar configuración y pruebas de beta |

**Nota:** El catálogo comercial vigente y las restricciones por trial están documentados en `docs/ADDONS_CATALOG.md`. Los códigos de aseguradoras, hardware de firma y facturación al paciente no se venden como add-ons; vídeo y firma electrónica no están disponibles para contratación/prueba.
