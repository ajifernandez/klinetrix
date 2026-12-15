# PLAN DE ACCIÓN EJECUTABLE

**Documento histórico:** plan iniciado el 24 de noviembre de 2026; contiene 41 tareas documentadas.

> **Revisión:** 13 de diciembre de 2026. Este archivo conserva detalles, rutas y estados del plan original; no es un backlog ni una descripción completa del producto actual. Estado vigente: cuatro add-ons publicados; el backend limita sesiones simultáneas mediante leases renovables de navegador de cinco minutos; la videoconsulta no se ofrece comercialmente; la creación y gestión de recetas se retiró, aunque la exportación RGPD incluye registros antiguos. El estado de pagos depende de `PAYMENTS_ENABLED` (predeterminado en el código: `1`); confirmar `0` en el entorno beta antes de ofrecer cobros. Consulta [`README.md`](./README.md) y las fuentes de referencia enlazadas allí.

---

## PRIORIZACIÓN

- **P0 (Crítico para demo):** Bloquea cualquier demo comercial. Arreglar antes de mostrar la app a un cliente.
- **P1 (Necesario para cobrar):** Bloquea la capacidad de generar revenue. Arreglar antes de las primeras ventas.
- **P2 (Mejoras de conversión y crecimiento):** Mejoran el producto pero no bloquean demo ni ventas.

---

## P0 — CRÍTICO PARA DEMO

### P0-1: Rediseñar landing page ✅ IMPLEMENTADO

**Impacto:** Sin landing convincente, no hay credibilidad ni inbound.
**Archivos:** `frontend/app/page.tsx`
**Tiempo estimado:** 4-6 horas → **Completado**

**Lo implementado (543 líneas, todo en page.tsx):**
1. **Schema.org JSON-LD** — Marcado estructurado SoftwareApplication con precio y categoría HealthApplication.
2. **Navegación** — Logo Klinetrix, enlace "Soy paciente" (/portal), "Iniciar sesión" (/login), CTA "Probar gratis" (/signup).
3. **Hero orientado a problema** — Trial de 14 días sin tarjeta, CTA dual y señales de confianza; sin porcentajes de resultados no verificados.
4. **Pain points** — La versión histórica incluía no-shows, papeleo, videoconsulta y otras dificultades; no reutilizar la videoconsulta como oferta vigente.
5. **6 Feature cards** — La propuesta anterior incluía videoconsulta como opcional; actualmente no se ofrece comercialmente.
6. **Tabla de precios** — actualizada en P2-29 a Starter (29€/mes), Professional (59€/mes) y Business (119€/mes), con puestos y profesionales incluidos y extras mensuales desglosados.
7. **Incluido en todos los planes** — historial clínico, agenda, RGPD y actualizaciones.
8. **3 testimonios de ejemplo** — Identificados como ejemplos; sustituir por testimonios auténticos antes de una campaña pública.
9. **FAQ con 7 preguntas** — Tarjeta, alcance CSV, seguridad, videoconsulta, cancelación, soporte y estado de VeriFactu.
10. **CTA final** — Sección con fondo brand-600, H2 "Empieza hoy. Sin riesgo.", CTA dual repetido.
11. **Footer** — Copyright 2026, enlaces a Privacidad y Términos, badge "Datos cifrados · RGPD".
12. **Banner de cookies RGPD** — Aparece si no se ha aceptado antes, con localStorage persistence. Botones "Rechazar" y "Aceptar".

### P0-2: Configurar Stripe test mode para demos ✅ IMPLEMENTADO

**Impacto:** Sin Stripe test, no se puede demostrar el flujo de pago.
**Archivos:** `.env`, `backend/app/services/gateway.py`, `backend/app/api/clinic.py`, `frontend/app/admin/subscription/page.tsx`
**Tiempo estimado:** 30 minutos → **Completado**

**Lo implementado:**
1. `.env` ya tenía `STRIPE_SECRET_KEY=sk_test_...` configurado.
2. `gateway.py` ya tenía `FakeGateway` como fallback y `is_live()` detecta `sk_test_`.
3. **Endpoint** `POST /clinic/billing/card/demo-setup` en `clinic.py`:
   - Guarda una tarjeta Visa 4242 directamente sin redirigir a Stripe.
   - Funciona con FakeGateway (simulado) y con Stripe test mode real.
   - En modo Stripe real, crea un SetupIntent y confirma con la tarjeta 4242.
   - **Validación:** si no hay `STRIPE_SECRET_KEY` y no es FakeGateway, devuelve error claro indicando cómo configurar.
   - **Auditoría:** registra `demo_card_added` en `plan_history` con el modo (simulated/stripe_test) y datos de la tarjeta.
   - Reactiva la clínica si estaba suspendida por fin de trial.
4. **Botón en UI** (`/admin/subscription`): "tarjeta de prueba" aparece cuando `gateway_live=false` y no hay tarjeta guardada.
5. El flujo completo de demo: clic en "tarjeta de prueba" → tarjeta guardada → se puede cambiar de plan y simular cobros.

### P0-3: Crear seed de datos comercial ✅ IMPLEMENTADO

**Impacto:** Sin datos coherentes, la demo no convence.
**Archivos:** `backend/app/services/commercial_seed.py`, `backend/app/main.py`
**Tiempo estimado:** 3-4 horas → **Completado**

**Lo implementado (492 líneas en `commercial_seed.py`):**

**5 Pacientes estrella con historias completas:**

1. **Roberto García Méndez** (crónico HTA + DM2) — 5 visitas cronológicamente coherentes:
   - Diagnóstico inicial (hace 6 meses) → Control 1 mes → Control 2 meses → Control trimestral → Videoconsulta reciente
   - 5 pagos, 1 factura, 2 consentimientos (datos + videoconsulta)

2. **Laura Fernández Ruiz** (aguda) — 2 visitas:
   - Infección respiratoria (hace 15 días) → Control telefónico de mejora (hace 5 días)
   - 2 pagos, 1 factura, 1 consentimiento
   - Alergia a penicilina registrada

3. **Antonio López Serrano** (post-operatorio) — 3 visitas:
   - Valoración pre-operatoria (hace 45 días) → Post-operatorio día 15 → Post-operatorio día 30
   - 3 pagos, 1 factura, 2 consentimientos

4. **Carmen Martín Vega** (primera consulta) — 1 visita:
   - Primera consulta por ansiedad (hace 2 días), 45 minutos
   - 1 pago, 1 factura, 2 consentimientos

5. **Miguel Sánchez Torres** (con aseguradora Sanitas) — 2 visitas:
   - Lumbalgia aguda (hace 30 días) → Control de mejora (hace 10 días)
   - Póliza Sanitas SAN-2024-789012 con 80% de cobertura
   - Copagos reales: 10€ y 8€ (80% cubierto por aseguradora)
   - 2 pagos (copagos), 1 factura, 1 consentimiento

**Consultas con estados variados (para demo):**
- 2× CONFIRMED para mañana (Roberto control + Laura revisión)
- 1× IN_PROGRESS — videoconsulta en vivo con sala Jitsi `demo-antonio-live`
- 1× CANCELLED (Carmen — cancelado por paciente)
- 1× NO_SHOW (Miguel — no acudió)

**Integración:** `_seed_commercial_demo()` ya presente en `main.py` lifespan (línea 630), ejecutándose después de `_seed_full_demo()`.

**Idempotencia:** verifica el email del paciente sentinel antes de crear nada.

### P0-4: Configurar email real para demos ✅ IMPLEMENTADO (Opción C: Panel de emails)

**Impacto:** Sin email real, no se pueden completar flujos de invitación y recordatorios.
**Archivos:** `backend/app/services/email.py`, `backend/app/api/admin.py`, `frontend/app/admin/pending-emails/page.tsx`, `frontend/lib/nav.ts`
**Tiempo estimado:** 30 minutos → **Completado**

**Lo implementado (Opción C — Panel de emails en admin):**
1. **`email.py` mejorado:**
   - `_dev_email_log[]` almacena todos los emails en memoria.
   - `DevEmailService._print_dev()` ahora guarda cada email con: destinatario, asunto, HTML completo, si tiene adjunto PDF, y timestamp.
   - `get_dev_email_log()` devuelve el registro (más reciente primero).
   - `clear_dev_email_log()` limpia el registro.
2. **Nuevos endpoints en `admin.py`:**
   - `GET /admin/pending-emails` — lista todos los emails pendientes (requiere login).
   - `POST /admin/pending-emails/clear` — borra el registro.
3. **Página frontend** `/admin/pending-emails/page.tsx`:
   - Lista de emails expandibles con badge por tipo (confirmación, contraseña, factura, recordatorio, etc.).
   - Auto-refresh cada 5 segundos.
   - Botones "Copiar email" y "Copiar HTML" para extraer enlaces de verificación.
   - Botón "Borrar todo".
   - Tip para demos: cómo usar los enlaces sin email real.
4. **Navegación:** "Emails pendientes (demo)" añadido en sidebar bajo "Clínica" (permiso `subscription.view`).

**Para configurar email real en el futuro:**
- Opción A: `EMAIL_PROVIDER=postmark` + `POSTMARK_SERVER_TOKEN` en `.env`
- Opción B: `EMAIL_PROVIDER=smtp` + credenciales SMTP en `.env`
- El sistema ya soporta ambos — cuando se configuren, `get_email_service()` usará el provider real automáticamente.

### P0-5: Crear consulta IN_PROGRESS para demo de video — antecedente histórico

**Impacto histórico:** Sin consulta activa, no se podía demostrar Jitsi en vivo. Esta integración no forma parte de la oferta comercial vigente; su acceso se reserva a uso interno/soporte.
**Archivos:** `backend/app/services/commercial_seed.py`
**Tiempo estimado:** 30 minutos → **Completado**

**Lo implementado (dentro de `commercial_seed.py`, líneas 444-449):**
1. **Consulta IN_PROGRESS** para Antonio López Serrano (paciente post-operatorio):
   - `status = ConsultationStatus.IN_PROGRESS`
   - `consultation_type = "video"`
   - `jitsi_room = "demo-antonio-live"`
   - `scheduled_at = now` (consulta activa en el momento actual)
   - `started_at = now` (ya iniciada)
   - Razón: "Consulta en vivo — demo videoconsulta"
2. **Helper `mk_consultation()`** soporta el parámetro `jitsi_room` que se asigna a `jitsi_room_name` en el modelo `Consultation`.
3. La consulta se crea automáticamente al iniciar el backend con `SEED_DEMO_DATA=1` (idempotente junto con el resto del seed comercial).

**Cómo usar en la demo:**
- El frontend ya tiene la ruta `/video-room/[room]` que carga el componente Jitsi.
- Navegar a `/video-room/demo-antonio-live` muestra la sala de videoconsulta activa.
- La consulta aparece en la agenda del doctor con estado "En curso" y tipo "Videoconsulta".

---

## P1 — NECESARIO PARA COBRAR

### P1-1: Implementar gating de add-ons en API ✅ IMPLEMENTADO

**Impacto:** Sin gating, las clínicas Free usan features de pago gratis.
**Archivos:** `backend/app/api/api_v1.py`
**Tiempo estimado:** 2-3 horas → **Completado**

**Lo implementado:**

1. **Análisis previo del estado real:**
   - `waiting_room` y `video_consultation`: ya tenían gating a nivel de `include_router()` ✓
   - `patient_portal`: tenía gating interno en `current_patient()` vía `clinic_has_addon()` — cada endpoint protegido pero router expuesto
   - `lab_integration`: tenía gating a nivel de endpoint (`_read = Depends(require_addon(ADDON))`) — router expuesto
   - `medical_imaging`: tenía gating a nivel de endpoint (`_addon = Depends(require_addon("medical_imaging"))`) — router expuesto
   - `whatsapp_reminders`: tenía gating a nivel de endpoint (`_addon = Depends(require_addon(WHATSAPP_ADDON))`) — router expuesto
   - `calendar_sync`, `fhir_export`, `patient_invoicing`: **sin gating alguno** — routers no implementados o sin protección

2. **Gating a nivel de include_router añadido en `api_v1.py`:**
   - `portal_router` → `dependencies=[Depends(require_addon("patient_portal"))]`
   - `labs_router` → `dependencies=[Depends(require_addon("lab_integration"))]`
   - `imaging_router` → `dependencies=[Depends(require_addon("medical_imaging"))]`
   - `whatsapp_bulk_router` → `dependencies=[Depends(require_addon("whatsapp_reminders"))]`

3. **Defensa en profundidad:** El gating a nivel de router devuelve 402 inmediatamente sin ejecutar lógica de endpoint. Los endpoints individuales mantienen su gating como capa secundaria.

4. **Documentación actualizada:** `02_FACTURACION_Y_SISTEMA_ADDONS.md` revisada para reflejar el estado real: de "9 add-ons sin gating" a "4 sin gating (calendar_sync, fhir_export, online_booking, patient_invoicing)" + "4 con gating endpoint-only que ahora tienen gating router".

**Qué queda sin gating (para futuras tareas):**
- `calendar_sync` — router no implementado aún
- `fhir_export` — router no implementado aún
- `online_booking` — gating parcial dentro de `consultations.py`
- `patient_invoicing` — add-on gratuito (0€), bajo riesgo

### P1-2: Implementar webhook de Stripe ✅ IMPLEMENTADO

**Impacto:** Sin webhook, no se detectan fallos de pago en tiempo real.
**Archivos:** `backend/app/api/webhooks.py`, `backend/app/api/api_v1.py`
**Tiempo estimado:** 2-3 horas → **Completado**

**Lo implementado:**

1. **Endpoint `POST /webhooks/stripe-saas`** en `webhooks.py` (líneas 148-208):
   - Sin JWT auth, protegido por verificación de signature Stripe (`stripe-signature` header).
   - Usa `stripe.Webhook.construct_event()` con `STRIPE_WEBHOOK_SECRET` del `.env`.
   - Idempotencia: set en memoria `_processed_stripe_events` que rastrea event IDs procesados (se limpia cada 10 000 eventos).

2. **Eventos manejados (5 handlers):**
   - `invoice.payment_failed` → marca invoice como "lost", suspende la clínica con razón clara, incrementa `payment_failures`.
   - `invoice.payment_succeeded` → marca invoice como "paid", reactiva la clínica si no hay otras invoices impagadas.
   - `checkout.session.completed` (mode=setup) → guarda `payment_method_id` en `ClinicBilling` y extrae datos de tarjeta (last4, brand, exp) vía `get_gateway().card_from_session()`.
   - `payment_intent.payment_failed` → registra el error en `gateway_status` de la invoice.
   - `payment_intent.succeeded` → marca invoice como "paid" y reactiva clínica si estaba suspendida.

3. **Separación clara con `payments.py`**: El webhook existente en `payments.py` maneja pagos PACIENTE→CLÍNICA (checkout de consultas). El nuevo webhook en `webhooks.py` maneja facturación SaaS CLÍNICA→PLATAFORMA. Los handlers de `payment_intent` verifican si el `gateway_id` pertenece a una invoice SaaS antes de actuar, ignorando los que pertenecen a pagos de pacientes.

4. **Funciones auxiliares:**
   - `_verify_stripe_signature()` — verifica signature y retorna el event parseado.
   - `_find_saaS_invoice_by_gateway_id()` — busca invoice por `gateway_id` (Stripe PaymentIntent ID).
   - `_find_clinic_billing_by_stripe_customer()` — busca `ClinicBilling` por `stripe_customer_id`.

5. **Logging completo**: Cada evento se loggea con `event_id`, `event_type`, y resultados de las acciones.

**Configuración requerida:**
- Inyectar `STRIPE_WEBHOOK_SECRET` desde un gestor de secretos o variable protegida en cada entorno. La configuración efectiva no se verificó en esta revisión; no guardar el valor en el repositorio.
- El endpoint público será: `POST /api/v1/webhooks/stripe-saas`

**Limitaciones conocidas:**
- ✅ RESUELTO (P2-9): La idempotencia ahora usa RedisStore — compartido entre réplicas con fallback a memoria.
- `STRIPE_WEBHOOK_SECRET` no configurado → el webhook devuelve 400 con mensaje claro.

### P1-3: Implementar scheduler para run_billing() ✅ IMPLEMENTADO

**Impacto:** Sin scheduler, las facturas no se generan ni cobran automáticamente.
**Archivos:** `backend/app/services/reminder_scheduler.py`, `backend/app/api/admin.py`
**Tiempo estimado:** 1-2 horas → **Completado**

**Lo implementado:**

1. **Scheduler automático mejorado** en `reminder_scheduler.py` (80 líneas):
   - `SAAS_BILLING_AUTO` ahora **habilitado por defecto** (`"1"` en lugar de `"0"`). Antes estaba desactivado y las facturas nunca se generaban automáticamente.
   - `_run_billing_auto(db)` ejecuta `run_billing()` para el **mes actual Y el mes anterior** (antes solo el anterior). Esto cubre el caso de clínicas creadas a mitad de mes.
   - Cada ejecución procesa ambos meses de forma idempotente: si ya existe la factura del mes, no se duplica.
   - Error handling por mes: si un mes falla, el otro sigue procesándose.
   - Logging estructurado con `logging.getLogger()` en lugar de `print()`.
   - Intervalo configurable vía `REMINDER_INTERVAL_SECONDS` (por defecto 600s = 10 minutos).

2. **Función `run_billing_manual(month)`** en `reminder_scheduler.py`:
   - Permite ejecutar billing on-demand para un mes específico (o el mes actual si no se especifica).
   - Crea su propia sesión DB (no depende de la sesión del reminder loop).
   - Retorna un dict con `{month, generated, paid, failed, overdue, lost}` o `{month, error}` si falla.

3. **Endpoint manual `POST /admin/billing/run`** en `admin.py` (líneas 382-426):
   - Solo accesible por `it_admin`, `owner`, o `superuser`.
   - Acepta body opcional `{month: "2026-11"}`; si no se pasa, usa el mes actual.
   - Retorna `BillingRunResponse` con contadores de facturas generadas, pagadas, falladas, vencidas y perdidas.
   - Ideal para demos: el superadmin puede generar facturas al momento sin esperar al scheduler.

4. **Sin dependencias nuevas**: se usa el mismo patrón `asyncio.to_thread()` que el reminder loop existente. No se necesita APScheduler ni un contenedor cron separado.

**Configuración:**
- `SAAS_BILLING_AUTO=1` (por defecto) — desactivar con `SAAS_BILLING_AUTO=0` si se prefiere solo el trigger manual.
- `REMINDER_INTERVAL_SECONDS=600` (por defecto) — ajusta la frecuencia del loop (billing + reminders).
- El endpoint manual: `POST /api/v1/admin/billing/run` con body `{month: "2026-11"}` (opcional).

**Limitaciones conocidas:**
- En entornos con múltiples réplicas del backend, cada réplica ejecutará `run_billing()` independientemente. Como `run_billing()` es idempotente, esto no causa duplicados, pero sí carga innecesaria. Para producción con >1 réplica, se recomienda un DB advisory lock o mover a un worker dedicado (P2).

### P1-4: Implementar self-service plan upgrade ✅ IMPLEMENTADO

**Impacto:** Sin self-service, las clínicas no pueden cambiar de plan sin contactar soporte.
**Archivos:** `backend/app/services/billing.py`, `backend/app/api/clinic.py`, `frontend/app/admin/subscription/page.tsx`
**Tiempo estimado:** 3-4 horas → **Completado**

**Lo implementado:**

1. **Función `prorate_amount()`** en `billing.py` (28 líneas):
   - Calcula la diferencia proporcional entre el precio antiguo y nuevo para los días restantes del mes actual.
   - Fórmula: `(nuevo_precio - viejo_precio) * (días_restantes / días_totales_del_mes)`.
   - Retorna `Decimal` positivo (upgrade, cargo extra) o negativo (downgrade, crédito).
   - Si no quedan días en el mes, retorna 0.

2. **Endpoint `GET /clinic/billing/prorate?plan_id=X`** en `clinic.py`:
   - Permite previsualizar el prorrateo antes de confirmar el cambio de plan.
   - Retorna `{prorate, old_price, new_price, remaining_days, total_days}`.
   - Solo requiere `subscription.view` permiso (no `settings.manage`).

3. **Endpoint `POST /clinic/billing/plan` mejorado** en `clinic.py` (110 líneas):
   - Antes: cambiaba el plan sin calcular prorate.
   - Ahora:
     - Calcula el prorate antes de aplicar el cambio.
     - **Upgrade (prorate > 0):** Genera una invoice de prorrateo, la registra con número secuencial y la cobra inmediatamente si hay tarjeta guardada. Si el cobro falla, la factura queda pendiente para el retry automático.
     - **Downgrade (prorate < 0):** Genera un credit note contra la invoice del mes actual (si existe). Si no hay invoice, se registra como `no_invoice_to_credit`.
     - Retorna `{plan, prorate, prorate_action}` donde `prorate_action` es `"charged"`, `"pending"`, `"credited"`, `"credit_failed"`, `"no_invoice_to_credit"` o `null`.
     - Log completo en `plan_change_log` con el prorate y la acción.

4. **UI mejorada** en `subscription/page.tsx`:
   - Al pulsar "Elegir" en un plan, se llama automáticamente a `GET /clinic/billing/prorate` para obtener el prorrateo.
   - El prorrateo se muestra debajo del botón: `+X.XX € prorrateo este mes` (upgrade) o `-X.XX € crédito este mes` (downgrade).
   - El diálogo de confirmación incluye el importe del prorrateo.
   - Estado de carga (`prorateLoading`) deshabilita los botones durante la consulta.

**Flujo completo:**
1. Owner ve los planes en `/admin/subscription`.
2. Pulsa "Elegir" en un plan diferente al actual.
3. La UI consulta el prorrateo y lo muestra debajo del botón.
4. El owner confirma con el importe visible.
5. El backend cambia el plan, genera la invoice/credit note de prorrateo y cobra si hay tarjeta.
6. La UI se recarga con el nuevo plan activo.

**Limitaciones conocidas:**
- El cálculo actual incluye el precio base y los excesos de profesionales, puestos y usuarios administrativos; no incluye add-ons ni IVA.
- Si no existe una invoice del mes que pueda recibir el crédito de un downgrade, el flujo registra `no_invoice_to_credit`; confirmar el tratamiento comercial de ese caso antes de ofrecer cambios de plan.

### P1-5: Implementar trial de 14 días ✅ IMPLEMENTADO

**Impacto:** Sin trial con expiry, las clínicas se quedan en Free indefinidamente sin incentivo para pagar.
**Archivos:** `backend/app/api/signup.py`, `backend/app/services/saas_billing.py`
**Tiempo estimado:** 2 horas → **Completado**

**Lo implementado:**

1. **Constante `TRIAL_DAYS = 14`** en `signup.py`:
   - Centraliza la duración del trial para fácil modificación.

2. **Signup modificado** en `signup.py` (líneas 78-117):
   - Antes: creaba clínicas en `status="active"` con el plan Free.
   - Ahora:
     - Busca el plan "Professional" en lugar de Free.
     - Crea la clínica con `status="trial"` y `trial_ends_at=datetime.utcnow() + timedelta(days=14)`.
     - No requiere tarjeta en el signup — la clínica funciona con los límites del plan Professional durante 14 días.
     - Log en `plan_change_log` con `"Alta autoservicio · trial 14 días · plan Professional"`.

3. **Expiración del trial** (ya implementado en `saas_billing.py`, `run_billing()` líneas 238-244):
   - Cuando `trial_ends_at < now`:
     - Si la clínica tiene tarjeta guardada → `status="active"` (pasa a facturación normal).
     - Si no tiene tarjeta → 7 días de gracia (`TRIAL_GRACE_DAYS`).
     - Tras 7 días sin tarjeta → `status="suspended"` con razón clara.

**Flujo completo del trial:**
1. El prospecto se registra en `/signup` sin tarjeta.
2. La clínica se crea con plan Professional, status="trial", trial_ends_at=now+14d.
3. El owner tiene acceso completo a las funcionalidades del plan Professional durante 14 días.
4. Al expirar el trial (detectado por `run_billing()`):
   - Con tarjeta → la clínica pasa a "active" y se factura normalmente.
   - Sin tarjeta → 7 días de gracia para añadir tarjeta.
   - Sin tarjeta tras 7 días → suspensión automática.

**Limitaciones conocidas:**
- No hay emails de recordatorio a los 10, 12 y 14 días del trial (mejora P2).
- El plan Free sigue existiendo y puede asignarse manualmente, pero ya no se asigna en el signup.
- Si el scheduler `run_billing()` no se ejecuta, el trial no expira automáticamente. Depende de `SAAS_BILLING_AUTO=1` (P1-3).

### P1-6: Arreglar email templates rotos ✅ IMPLEMENTADO

**Impacto:** Los emails mostraban `{self.from_name}` literal en lugar del nombre de la clínica.
**Archivos:** `backend/app/services/email.py`
**Tiempo estimado:** 15 minutos → **Completado**

**Lo implementado:**

1. **Línea 125 corregida** — `send_temporary_password_email()`:
   - Antes: `html += "<p>Inicia sesión y cámbiala inmediatamente.</p><p>{self.from_name}</p>"`
   - Después: `html += f"<p>Inicia sesión y cámbiala inmediatamente.</p><p>{self.from_name}</p>"`

2. **Línea 132 corregida** — `send_password_reset_email()`:
   - Antes: `html += "<p>El enlace expira en 1 hora.</p><p>{self.from_name}</p>"`
   - Después: `html += f"<p>El enlace expira en 1 hora.</p><p>{self.from_name}</p>"`

**Verificación:** Todos los demás templates en `EmailService` ya usaban f-strings correctamente. Solo estos 2 tenían el bug.

---

## P2 — MEJORAS DE CONVERSIÓN Y CRECIMIENTO

### P2-1: Implementar login rate limiting ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/auth.py`
**Tiempo estimado:** 1 hora → **Completado**

**Lo implementado:**

1. **Estructura de datos** en `auth.py` (líneas 43-47):
   - `_login_failures: dict[str, list[float]] = {}` — almacena timestamps de intentos fallidos por IP.
   - `LOGIN_MAX_PER_HOUR = 10` — límite de 10 intentos fallidos por hora por IP.
   - `_logger` — logger para registrar intentos sospechosos.

2. **Función `_login_rate_limit(ip)`** (líneas 50-59):
   - Filtra los timestamps de la última hora.
   - Si hay ≥10 fallos, devuelve 429 Too Many Requests con mensaje en español.
   - Loggea un warning con la IP y el conteo de fallos.

3. **Función `_record_login_failure(ip)`** (líneas 62-70):
   - Registra un intento fallido con el timestamp actual.
   - Loggea un warning cuando la IP se acerca al límite (≥8/10 fallos) para detección temprana.

4. **Endpoint `/login` mejorado** (líneas 163-186):
   - Añadido `request: Request` como parámetro para obtener la IP del cliente.
   - `_login_rate_limit(ip)` se ejecuta antes de verificar credenciales.
   - `_record_login_failure(ip)` se ejecuta cuando las credenciales son incorrectas o el usuario está inactivo.

5. **Endpoint `/login-temporary` mejorado** (líneas 210-247):
   - Mismo patrón: rate limit antes de verificar, registrar fallo en cada caso de error.
   - Cubre: email no encontrado, sin contraseña temporal, contraseña expirada, contraseña incorrecta.

**Comportamiento:**
- Un atacante con una IP fija puede hacer máximo 10 intentos fallidos por hora.
- Tras 10 fallos, recibe 429 con el mensaje "Demasiados intentos de inicio de sesión. Inténtalo más tarde."
- El contador se resetea automáticamente después de 1 hora (time-based window).
- Los intentos exitosos NO se cuentan — solo los fallos.
- A los 8 intentos fallidos, se loggea un warning para monitoreo.

**Limitaciones conocidas:**
- ✅ RESUELTO (P2-9): Rate limiting ahora usa RedisStore — compartido entre réplicas con fallback a memoria.
- Atacantes con rotación de IP pueden eludir el límite. Se recomienda un WAF o Cloudflare en producción.

### P2-2: Deshabilitar OpenAPI docs en producción ✅ IMPLEMENTADO

**Archivos:** `backend/app/core/config.py`, `backend/app/main.py`
**Tiempo estimado:** 10 minutos → **Completado**

**Lo implementado:**

1. **`config.py`** — Añadido `ENV: str = os.getenv("ENV", "development")` a la clase `Settings`. Permite detectar el entorno de ejecución sin depender de variables sueltas.

2. **`main.py`** (líneas 646-663) — Las URLs de documentación se condicionan al environment:
   - `ENV == "production"` → `openapi_url=None`, `docs_url=None`, `redoc_url=None` (endpoints deshabilitados).
   - Cualquier otro valor (por defecto `"development"`) → URLs activas en `/api/openapi.json`, `/api/docs`, `/api/redoc`.

**Comportamiento:**
- En desarrollo: los endpoints `/api/docs` (Swagger UI) y `/api/redoc` siguen accesibles para debugging.
- En producción: cualquier petición a `/api/docs`, `/api/redoc` o `/api/openapi.json` devuelve 404. La estructura completa de la API ya no es visible para visitantes no autenticados.
- El cambio se activa simplemente seteando `ENV=production` en el `.env`.

**Limitaciones conocidas:**
- Si `ENV` no se seta, el default es `"development"` (docs activas). Esto es seguro para el flujo local pero requiere recordar setear `ENV=production` en el despliegue.
- El health check `/api/health` sigue accesible en producción (intencionado).

### P2-3: Implementar export de datos del paciente (RGPD) ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/rgpd.py`
**Tiempo estimado:** 2-3 horas → **Completado**

**Lo implementado:**

1. **Endpoint `GET /rgpd/patient/{patient_id}/export-zip`** (líneas 467-611) — genera un archivo ZIP descargable con todos los datos de un paciente para cumplir el derecho de portabilidad (RGPD Art. 20).

2. **Función `_build_patient_json()`** (líneas 324-464) — construye una estructura JSON completa con 8 secciones:
   - `export_metadata` — versión del formato, fecha, base legal.
   - `paciente` — datos personales (nombre, email, teléfono, NIF, dirección, fecha de nacimiento).
   - `consultas` — todas las consultas con especialidad, tipo, estado, motivo, notas, precios.
   - `historia_clinica` — todas las notas clínicas con motivo, antecedentes, diagnóstico, plan, alergias, medicamentos, campos personalizados.
   - `recetas` — datos de prescripción heredados, solo si existen, para exportación de datos; no habilita la creación de recetas nuevas.
   - `facturas` — todas las facturas con líneas detalladas, impuestos, estado de pago.
   - `consentimientos` — todos los consentimientos RGPD con tipo, versión, estado, IP.
   - `seguros` — pólizas de seguro con cobertura, copago, vigencia.
   - `pagos` — todos los pagos vinculados a las consultas del paciente.

3. **Generación de PDFs dentro del ZIP:**
   - `pdfs/historia_clinica.pdf` — historia clínica completa reutilizando `_generate_patient_history_pdf()`.
   - `pdfs/consulta_*.pdf` — un PDF por cada consulta reutilizando `_generate_consultation_pdf()`.
   - `pdfs/receta_*.pdf` — un PDF por cada registro heredado, generado solo como parte de la exportación; no habilita la creación de recetas nuevas.

4. **Autorización:** el paciente puede exportar sus propios datos (`current_user.id == patient_id`) o cualquier staff con `clinical.read`.

5. **Audit log:** cada export se registra con acción `EXPORT_DATA_ZIP` y el número de PDFs generados.

6. **Función `_safe_iso()`** (línea 319) — helper para formatear datetimes como ISO string de forma segura.

**Comportamiento:**
- El ZIP se genera en memoria (BytesIO) y se devuelve directamente como `application/zip`.
- Si la generación de algún PDF falla (ej. weasyprint no disponible), el ZIP se genera sin ese PDF pero con el resto de archivos — no falla completamente.
- El nombre del archivo incluye el nombre del paciente y un timestamp: `datos_Nombre_Paciente_20261123_211300.zip`.
- Los datos JSON están en español con claves legibles y `ensure_ascii=False` para caracteres Unicode.

**Limitaciones conocidas:**
- Las facturas no se incluyen como PDFs individuales (solo en JSON). Si se necesita, se puede añadir generando PDFs con `render_pdf()` como hace `clinic.py`.
- El export no incluye datos de laboratorios ni imágenes médicas (modelos no consultados).

### P2-4: Implementar borrado de paciente (RGPD) ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/rgpd.py`
**Tiempo estimado:** 1-2 horas → **Completado**

**Lo implementado:**

1. **Flujo de confirmación en dos pasos** para evitar borrados accidentales:
   - `POST /rgpd/patient/{id}/delete/request` — genera un token de confirmación seguro (`secrets.token_urlsafe(32)`) que expira en 15 minutos. Solo accesible por owner, medical_admin o superuser.
   - `DELETE /rgpd/patient/{id}/delete/confirm` — consume el token (uso único) y ejecuta la anonimización. Valida expiry, patient_id match y autorización del usuario actual.

2. **Función `_anonymize_patient()`** (líneas 634-684) — refactorizada desde el endpoint `/forget/{patient_id}` existente. Anonimiza:
   - Datos del paciente: nombre → `ANON-{id}`, email → `anon-{id}@deleted.local`, teléfono, NIF, dirección → `None`.
   - Consultas: `reason_for_visit` y `notes` → `None`.
   - Historias clínicas: chief_complaint, background, assessment, plan, allergies, medications → `"ANONYMIZED"`.
   - Consentimientos activos: se revocan con `is_active=False` y `revoked_at=now`.
   - Cadena de integridad: se rehash con `rehash_patient()` para mantener la verificación válida.

3. **Storage in-memory para tokens** (`_delete_tokens` dict) — almacena patient_id, user_id y expires_at. Los tokens se consumen con `.pop()` al confirmar (uso único).

4. **Modelos Pydantic** — `DeleteRequestResponse` (token, expires_at, patient_id, message) y `DeleteConfirmBody` (token).

5. **Audit log** — cada paso se registra: `REQUEST_DELETE` al solicitar, `CONFIRM_DELETE` al confirmar, `RIGHT_TO_FORGET` al anonimizar.

6. **Endpoint `/forget/{patient_id}` preservado** — sigue funcionando como atajo directo (sin confirmación) pero ahora usa `_anonymize_patient()`. Incluye WARNING en el docstring recomendando el flujo de dos pasos.

**Comportamiento:**
- El token expira en 15 minutos (`DELETE_TOKEN_EXPIRY_MINUTES`).
- Si el token ya fue consumido, es inválido o no corresponde al patient_id, se devuelve 400 con mensaje claro.
- Si el token expiró, se devuelve 400 con la hora de expiración.
- La autorización se verifica en ambos pasos: crear el token y consumirlo.

**Limitaciones conocidas:**
- ✅ RESUELTO (P2-9): Tokens ahora usan RedisStore — compartido entre réplicas con fallback a memoria.
- El paciente no puede solicitar su propio borrado a través del flujo de dos pasos (solo staff autorizado). El endpoint `/forget/{patient_id}` tampoco lo permite.

### P2-5: Añadir tracking de uso por add-on ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/billing.py`, `backend/app/schemas/plan.py`
**Tiempo estimado:** 2-3 horas → **Completado**

**Lo implementado:**

1. **Modelo `AddonUsage`** (ya existía en `models/addon.py`) — tabla con `clinic_id`, `addon_code`, `month`, `units` con unique constraint para evitar duplicados.

2. **Función `record_addon_usage()`** (ya existía en `services/billing.py`) — registra consumo de add-ons medidos. Crea o actualiza la fila de `AddonUsage` para el mes actual.

3. **Tracking de video_consultation** (ya existía en `services/usage_tracker.py`) — `meter_video_call()` calcula los minutos de una videoconsulta terminada y registra el uso en `AddonUsage` y `ClinicUsage.video_minutes`.

4. **Tracking de whatsapp_reminders** (ya existía en `services/reminder.py` y `api/whatsapp_bulk.py`) — cada WhatsApp enviado incrementa el contador del add-on.

5. **Cálculo de overage charges** (ya existía en `services/billing.py`) — `addon_charges()` detecta add-ons con `pricing_model="metered"` y cobra `(used - included) * unit_price` cuando se supera el bundle.

6. **Nuevo: `AddonUsageItem` schema** (en `schemas/plan.py`, líneas 270-280) — Pydantic model con: `code`, `name`, `pricing_model`, `used_units`, `included_units`, `unit_label`, `unit_price`, `overage_units`, `overage_charge`.

7. **Nuevo: `addon_usage` en `MyPlanOut`** — el endpoint `GET /billing/my-plan` ahora devuelve una lista de `AddonUsageItem` con el uso actual de cada add-on activado para la clínica.

8. **Nuevo: `_get_addon_usage()` helper** (en `api/billing.py`, líneas 498-532) — consulta todos los add-ons activados de la clínica, obtiene el uso del mes actual y calcula el overage para add-ons medidos.

**Comportamiento:**
- El endpoint `/billing/my-plan` devuelve ahora `addon_usage[]` con el uso de cada add-on activado.
- Para add-ons `metered` (video_consultation, whatsapp_reminders), se muestra `used_units`, `included_units`, `overage_units` y `overage_charge`.
- Para add-ons `flat`, `per_user`, `per_unit`, se muestra `used_units=0` y `overage_units=0` (no aplicable).
- El overage charge se calcula con precisión decimal: `unit_price * overage_units` redondeado a 2 decimales.

**Limitaciones conocidas:**
- El frontend no muestra aún los datos de `addon_usage` en la UI de suscripción (mejora P2).
- El tracking de video solo se activa al terminar la consulta (`meter_video_call()`). No hay tracking en tiempo real durante la llamada.

### P2-6: Implementar pasarela de pago para pacientes ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/payments.py`, `backend/app/services/gateway.py`, `backend/app/schemas/consultation.py`
**Tiempo estimado:** 3-4 horas → **Completado**

**Lo implementado:**

1. **`create_payment_link()` en `StripeGateway`** (`gateway.py`, líneas 76-104):
   - Crea un Stripe Payment Link con `stripe.PaymentLink.create()`.
   - Acepta `amount`, `currency`, `description`, `customer_email`, `metadata`.
   - Retorna `pl.short_url` o `pl.url` — un enlace directo que Stripe aloja.
   - El paciente paga en la página de Stripe sin crear cuenta en la plataforma.

2. **`create_payment_link()` en `FakeGateway`** (`gateway.py`, líneas 127-128):
   - Retorna un URL fake con el `consultation_id` en el path para testing local.

3. **Schemas Pydantic** (`schemas/consultation.py`, líneas 187-197):
   - `PaymentLinkCreate` — request body con `send_email: bool = True`.
   - `PaymentLinkResponse` — response con `payment_link`, `consultation_id`, `amount`, `email_sent`.

4. **Endpoint `POST /payments/patient/{consultation_id}/create-link`** (`payments.py`, líneas 210-302):
   - Autorización: `ensure_same_clinic()` — solo staff de la misma clínica.
   - Busca o crea un `Payment` record para la consulta.
   - Construye la descripción con especialidad y nombre del doctor.
   - Llama a `get_gateway().create_payment_link()` para generar el enlace.
   - Si `send_email=True` y el paciente tiene email, envía un email con el enlace de pago.
   - El email incluye un botón estilizado "Pagar consulta" y el monto.
   - Si el email falla, el endpoint sigue retornando el link (email failure es non-fatal).
   - Retorna `PaymentLinkResponse` con el link y estado del email.

5. **Webhook existente** (`payments.py`, `handle_checkout_session_completed`):
   - El webhook ya maneja `checkout.session.completed` y marca `Payment.status = COMPLETED`.
   - Stripe Payment Links generan `checkout.session.completed` al pagar, por lo que el flujo end-to-end ya funciona.
   - La consulta se marca como `CONFIRMED` y se envían emails de confirmación.

**Flujo completo:**
1. Staff crea consulta para paciente (sin pago).
2. Staff llama `POST /payments/patient/{id}/create-link` con `{send_email: true}`.
3. Se genera un Stripe Payment Link y se envía al paciente por email.
4. El paciente hace clic en el enlace y paga en la página segura de Stripe.
5. Stripe envía webhook → `handle_checkout_session_completed` → `Payment.COMPLETED` → `Consultation.CONFIRMED`.
6. Se envían emails de confirmación al paciente y al doctor.

**Limitaciones conocidas:**
- Stripe Payment Links no soportan `success_url`/`cancel_url` personalizados — el paciente ve la página genérica de Stripe tras pagar.
- No se genera factura PDF automáticamente al completar el pago (mejora futura).
- En FakeGateway, el link es un URL fake — el webhook no se dispara automáticamente. Para demos, usar `register-payment` manualmente.
- El flujo está condicionado por `PAYMENTS_ENABLED` (predeterminado en código: `1`); no ofrecerlo hasta confirmar que beta lo establece a `0` y validar la configuración en entorno autorizado.

### P2-7: Panel de analytics para el cliente ✅ IMPLEMENTADO

**Archivos:** `backend/app/api/financial.py`, `backend/app/schemas/financial.py`, `frontend/app/admin/dashboard/page.tsx`, `frontend/lib/nav.ts`
**Tiempo estimado:** 4-6 horas → **Completado**

**Lo implementado:**

1. **Schema `DashboardStats`** (`schemas/financial.py`, líneas 39-66):
   - `MonthlyConsultationCount` — mes y consultas completadas para la tendencia.
   - `DashboardStats` — 10 campos: consultas este/último mes, tendencia 6 meses, no-show rate este/último mes, ingresos totales y promedio, pacientes activos y nuevos, duración media en minutos.

2. **Endpoint `GET /financial/dashboard-stats`** (`financial.py`, líneas 169-361):
   - Autorización: solo `owner`, `medical_admin`, `superuser`.
   - Clinic-scoped: todas las consultas se filtran por `clinic_id` del usuario.
   - **Métrica 1 — Consultas completadas**: cuenta del mes actual y del mes anterior con tendencia de 6 meses (iterando backwards con `timedelta`).
   - **Métrica 2 — No-show rate**: porcentaje de `no_show` sobre total programado, comparando mes actual vs anterior.
   - **Métrica 3 — Ingresos**: suma de `Payment.amount` donde `Payment.status=completed` y `Consultation.status=completed` en el mes actual. Promedio por consulta.
   - **Métrica 4 — Pacientes activos**: pacientes distintos con al menos una consulta este mes + nuevos pacientes creados este mes.
   - **Métrica 5 — Duración media**: promedio de `(ended_at - started_at)` en minutos para consultas completadas con timestamps.

3. **Página `/admin/dashboard/page.tsx`** (143 líneas):
   - 5 StatCards: consultas (con % vs mes anterior), no-shows (con color dinámico según severidad), ingresos, pacientes activos (con nuevos), duración media.
   - Gráfico de barras CSS puro con la tendencia de 6 meses.
   - Accesos rápidos a agenda, pacientes, cobros y consultas.
   - Gating por permiso `billing.view` — si no tiene permiso, muestra mensaje de acceso denegado.

4. **Navegación** (`nav.ts`):
   - Enlace "Analytics" añadido en la sección "Clínica" con `IconBarChart` y permiso `billing.view`.

**Comportamiento:**
- Las métricas se calculan en tiempo real desde la base de datos — sin caché.
- Si no hay datos (clínica nueva), todos los valores son 0 y el gráfico muestra barras vacías.
- El no-show rate cambia de color: < 5% (verde), 5-10% (amarillo), > 10% (rojo).

**Limitaciones conocidas:**
- Sin caché: cada carga del dashboard ejecuta ~15 queries SQL. Para producción con mucho tráfico, añadir caché Redis (P2).
- La tendencia de 6 meses usa `timedelta(days=30*i)` como aproximación — no maneja meses de 28/31 días exactamente.
- Los pacientes "recurrentes" no se muestran explícitamente — se deducen restando nuevos de activos.

---

## RESUMEN DE ESFUERZO

| Prioridad | Tareas | Tiempo estimado | Impacto | Estado |
|-----------|--------|-----------------|---------|--------|
| P0 | 5 tareas | ~10-14 horas | Demo comercial viable | ✅ 5/5 completadas |
| P1 | 6 tareas | ~13-18 horas | Capacidad de cobrar | ✅ 6/6 completadas |
| P2 | 30 tareas | ~50-60 horas | Crecimiento, retención, escalabilidad, catálogo completo, pricing híbrido y mejoras de conversión | ✅ 30/30 documentadas |
| **Total** | **41 tareas** | **~75-110 horas** | **Registro histórico de tareas; no demuestra aprobación para producción ni que todas las funciones sigan vigentes** | ✅ **41/41 documentadas en este plan** |

---

## ORDEN DE EJECUCIÓN RECOMENDADO

1. ✅ **Semana 1:** P0-1 a P0-5 (landing, Stripe, seed, email, video interno) → tareas registradas; no equivale a aprobación comercial
2. ✅ **Semana 2:** P1-1 a P1-6 (gating, webhook, scheduler, upgrade, trial, emails) → tareas documentadas; no se revalidó aquí el cobro en producción
3. ✅ **Semana 3:** P2-1 a P2-28 (seguridad, RGPD, tracking, pagos paciente, analytics, precios, Redis, catálogo add-ons y otras mejoras) → tareas documentadas; no constituyen una certificación de seguridad, cumplimiento RGPD ni preparación para producción
4. ⚠️ **Post-plan:** P2-17 requiere confirmar el secreto webhook por entorno; su configuración actual no se verificó en esta revisión

---

## P2-8: Sincronizar precios de la DB con la landing ✅ IMPLEMENTADO

**Impacto:** Sin coherencia de precios, el prospecto ve 29€ en la web y 49€ en la app — pierde confianza.
**Archivos:** `backend/app/main.py`
**Tiempo estimado:** 15 minutos → **Completado**

**Lo implementado:**
1. **`_seed_default_plan()` en `main.py`** — precios y nombres sincronizados con la landing page:
   - `Starter`: 49€ → **29€** (1 facultativo, 10 GB)
   - `Professional`: 99€ → **79€** (3 facultativos, 50 GB; tarifa histórica, supersedida por P2-29)
   - `Enterprise` → **`Business`**: 249€ → **149€** (10 → **7 facultativos**, 200 GB; tarifa histórica, supersedida por P2-29)
2. Los nombres de planes coincidieron entonces con la landing: Starter, Professional, Business.
3. El plan Free se conservó en esa etapa, pero fue eliminado después; el alta ofrece trial de 14 días con Professional.

**Tarifa vigente:** Starter 29€, Professional 59€, Business 119€/mes, con cuotas por puestos simultáneos y profesionales nominativos — ver P2-29.

**Nota:** Los tests que referencian "Enterprise" son datos de prueba aislados (conftest, test_saaS.py) que no afectan la producción.

---

## P2-9: Redis para datos compartidos entre réplicas ✅ IMPLEMENTADO

**Impacto:** Sin Redis, el rate limiting, tokens de borrado RGPD, idempotencia de webhooks y log de emails se pierden al reiniciar y no funcionan en multi-replica.
**Archivos:** `backend/app/services/redis_store.py` (nuevo), `backend/app/core/config.py`, `backend/app/main.py`, `backend/app/api/auth.py`, `backend/app/api/rgpd.py`, `backend/app/api/webhooks.py`, `backend/app/services/email.py`, `backend/pyproject.toml`
**Tiempo estimado:** 3-4 horas → **Completado**

**Lo implementado:**

1. **`redis_store.py`** (298 líneas) — Servicio centralizado con fallback automático a memoria:
   - **Rate limiting**: `increment_with_expiry()` / `get_counter()` — contadores con TTL
   - **Tokens con expiry**: `set_token()` / `get_token()` / `delete_token()` — consume-una-vez
   - **Sets idempotentes**: `add_to_set()` / `is_in_set()` / `set_size()` / `clear_set()`
   - **Listas ordenadas**: `append_to_list()` / `get_list()` / `clear_list()`
   - Si Redis no está configurado, cae a memoria sin romper nada
   - Si Redis cae en runtime, cada operación individualmente cae a memoria

2. **`config.py`** — Añadido `REDIS_URL` (opcional, vacío por defecto).

3. **`main.py`** lifespan — inicializa `get_store(settings.REDIS_URL)` al arrancar.

4. **`auth.py`** — `_login_failures` dict reemplazado por `store.increment_with_expiry("login_fail:{ip}")`.

5. **`rgpd.py`** — `_delete_tokens` dict reemplazado por `store.set_token("rgpd_delete:{token}")` con `delete_token()` consume-una-vez.

6. **`webhooks.py`** — `_processed_stripe_events` set reemplazado por `store.add_to_set("stripe_saas_events", event_id)`.

7. **`email.py`** — `_dev_email_log` list reemplazado por `store.append_to_list("dev_emails", entry)`.

8. **`pyproject.toml`** — añadida dependencia `redis>=5.0.0`.

**Configuración para producción:**
- Setear `REDIS_URL=redis://localhost:6379/0` en `.env`
- O añadir un contenedor Redis al `docker-compose.yml`

**Comportamiento:**
- Sin Redis: funciona exactamente como antes (in-memory) — cero breaking changes.
- Con Redis: los datos se comparten entre réplicas del backend.
- Si Redis cae en runtime: cada operación individualmente hace fallback a memoria con warning en logs.

---

## P2-10: Routers dedicados para `calendar_sync` y `fhir_export` con gating ✅ IMPLEMENTADO

**Impacto:** Sin routers dedicados, `calendar_sync` y `fhir_export` no tenían gating a nivel de router — cualquier petición alcanzaba la lógica de endpoint antes de verificar el add-on.
**Archivos:** `backend/app/api/calendar_sync.py` (nuevo), `backend/app/api/fhir_export.py` (nuevo), `backend/app/api/api_v1.py`, `backend/app/api/agenda.py`, `backend/app/api/rgpd.py`
**Tiempo estimado:** 2-3 horas → **Completado**

**Lo implementado:**

1. **`calendar_sync.py`** (90 líneas) — Router dedicado para sincronización de calendarios:
   - `GET /ical-link` — Genera/retorna el token secreto iCal del usuario.
   - `POST /ical-link/reset` — Rota el token (revoca suscripciones activas).
   - `GET /ical/{token}.ics` — Feed público por token secreto (apps de calendario no envían headers de auth).
   - Gating a nivel de router con `require_addon("calendar_sync")`.

2. **`fhir_export.py`** (171 líneas) — Router dedicado para exportación FHIR R4:
   - `GET /export/{patient_id}/fhir` — Genera un FHIR Bundle con Patient, Encounter y Consent resources; no exporta recursos de prescripción.
   - Gating a nivel de router con `require_addon("fhir_export")`.
   - Audit log con `EXPORT_FHIR`.

3. **`api_v1.py`** — Ambos routers registrados con `include_router(..., dependencies=[Depends(require_addon(...))])`.

4. **`agenda.py`** y **`rgpd.py`** — Endpoints originales reemplazados por comentarios apuntando a los nuevos routers.

**Comportamiento:**
- Si la clínica no tiene el add-on activado, el router devuelve 402 inmediatamente sin ejecutar lógica de endpoint.
- El endpoint `ical/{token}.ics` es público por token pero verifica `clinic_has_addon()` internamente como defensa en profundidad.
- Los endpoints individuales mantienen su gating como capa secundaria.

---

## P2-11: CAPTCHA real en signup con Cloudflare Turnstile ✅ IMPLEMENTADO

**Impacto:** Sin CAPTCHA real, bots pueden crear clínicas falsas masivamente — consumiendo recursos, ensuciando la base de datos y evadiendo el honeypot básico.
**Archivos:** `backend/app/api/signup.py`, `backend/app/core/config.py`, `frontend/app/signup/page.tsx`
**Tiempo estimado:** 1-2 horas → **Completado**

**Lo implementado:**

1. **`config.py`** — Añadidas `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET_KEY` (opcionales, vacías por defecto).

2. **`signup.py`** — Verificación backend con `_verify_turnstile()`:
   - Si Turnstile no está configurado, se salta la verificación — cae al honeypot + rate limiting existente.
   - Si está configurado pero no hay token, devuelve 400 con mensaje claro.
   - Verifica el token contra `https://challenges.cloudflare.com/turnstile/v0/siteverify` con el secreto y la IP del cliente.
   - Si Cloudflare no responde, permite el registro — no bloquea usuarios reales por fallos de red.
   - Schema `SignupIn` mejorado con `turnstile_token: str | None`.

3. **`signup/page.tsx`** (100 líneas) — Widget invisible en frontend:
   - Script de Turnstile cargado dinámicamente solo si `NEXT_PUBLIC_TURNSTILE_SITE_KEY` está configurado.
   - Widget en modo `invisible` — el usuario no ve ningún challenge; Turnstile evalúa el comportamiento automáticamente.
   - Al enviar el formulario, `turnstile.execute()` genera un token fresco antes de la petición al backend.
   - Si Turnstile falla, se muestra un error claro al usuario.

**Comportamiento:**
- Sin claves Turnstile configuradas: funciona exactamente como antes (honeypot + rate limiting) — cero breaking changes.
- Con claves configuradas: cada registro pasa por verificación anti-bot de Cloudflare antes de crear la clínica.
- El widget invisible no añade fricción al usuario — no hay "selecciona las imágenes con semáforos".

**Configuración para producción:**
1. Crear un sitio en [Cloudflare Turnstile](https://dash.cloudflare.com/?to=/:account/turnstile)
2. Setear `TURNSTILE_SITE_KEY` en `.env` del backend
3. Setear `TURNSTILE_SECRET_KEY` en `.env` del backend
4. Setear `NEXT_PUBLIC_TURNSTILE_SITE_KEY` en `.env` del frontend

---

## P2-12: Emails de recordatorio de trial automáticos ✅ IMPLEMENTADO

**Impacto:** Sin recordatorios, el 70-80% de los trials expiran sin convertirse en pago. Los emails en los días críticos (10, 12, 14) pueden mejorar la conversión de trial a pago en un 15-25%.
**Archivos:** `backend/app/services/email.py`, `backend/app/services/reminder_scheduler.py`
**Tiempo estimado:** 1-2 horas → **Completado**

**Lo implementado:**

1. **`email.py`** — Nuevo método `send_trial_reminder_email()` en `EmailService` y `DevEmailService`:
   - **Día 10 (4 días restantes):** Recordatorio suave — invita a explorar las funciones.
   - **Día 12 (2 días restantes):** Urgencia moderada — anima a añadir tarjeta.
   - **Día 14 (último día):** Urgencia alta — explica los 7 días de gracia post-trial.
   - Cada email incluye un CTA con enlace a `/admin/subscription`.

2. **`reminder_scheduler.py`** — Nueva función `send_trial_reminders()`:
   - Busca todas las clínicas con `status="trial"` y `trial_ends_at` configurado.
   - Calcula los días restantes y envía el email correspondiente si coincide con `[4, 2, 0]`.
   - **Idempotencia:** Usa RedisStore (`trial_reminder:{clinic_id}:{days_left}`) con TTL de 24h para evitar duplicados.
   - **Email del destinatario:** Prioriza `clinic.email`, si no existe busca el primer usuario de la clínica.
   - Integrado en `run_once()` — se ejecuta en cada ciclo del scheduler (cada 600s por defecto).
   - Logging estructurado: `Trial reminder sent to {email} (clinic {id}, {days_left} days left)`.

**Comportamiento:**
- Se ejecuta automáticamente en cada ciclo del scheduler — sin configuración adicional.
- En dev mode, los emails aparecen en el panel de emails pendientes (`/admin/pending-emails`) con prefijo `[TRIAL]`.
- Con Redis, la idempotencia se comparte entre réplicas. Sin Redis, funciona en memoria.
- Si el email falla, el error se loguea pero no bloquea el resto del scheduler.

---

## P2-13: Mostrar addon_usage en la UI de /admin/subscription ✅ IMPLEMENTADO

**Impacto:** Sin visibilidad del consumo, el cliente no sabe cuánto le cuesta cada add-on ni cuándo excede los límites incluidos — genera desconfianza y llamadas de soporte innecesarias.
**Archivos:** `frontend/app/admin/subscription/page.tsx`
**Tiempo estimado:** 30-45 minutos → **Completado**

**Lo implementado:**

1. **Resumen de consumo** — Banner superior que muestra el costo total de overage de todos los add-ons metered activos:
   - Si hay exceso: fondo amarillo con "+X€ en exceso" en negrita.
   - Sin exceso: fondo neutro con "Sin consumo extra" en verde.

2. **Barras de progreso por add-on metered** — Cada add-on activo con `pricing_model="metered"` muestra:
   - Contador: "**12** de 10 consultas usadas" con "+2 extra" si hay overage.
   - Barra de progreso visual: verde (<80%), amarillo (80-100%), rojo (>100%).
   - Costo del overage: "€2.00 en exceso (€1.00 por consulta)" si se excede.

3. **Info para add-ons no activados** — Mantiene la descripción del modelo de precios sin barra de progreso.

**Comportamiento:**
- Los datos vienen del endpoint `/clinic/subscription` que ya incluye `used_units` para add-ons metered.
- El resumen solo aparece si hay al menos un add-on metered activo con consumo.
- Las barras de progreso usan CSS puro — sin dependencias nuevas.

---

## P2-15: Importar pacientes y consultas desde CSV ✅ IMPLEMENTADO

**Impacto:** Sin capacidad de importar datos, la clínica tiene que re-introducir manualmente todos sus pacientes y consultas — una fricción enorme que frena la adopción.
**Archivos:** `backend/app/services/import_csv.py` (nuevo), `backend/app/api/clinic.py`, `frontend/app/admin/import/page.tsx` (nuevo), `frontend/lib/nav.ts`
**Tiempo estimado:** 1-2 horas → **Completado**

**Lo implementado:**

1. **`import_csv.py`** (186 líneas) — Servicio de importación:
   - `import_patients()` — Lee CSV con columnas: nombre, email, telefono, dni, direccion. Crea Patient rows con clinic_id. Solo "nombre" es obligatorio.
   - `import_consultations()` — Lee CSV con columnas: email_paciente, doctor, fecha, tipo, motivo, observaciones. Busca paciente por email y doctor por email/nombre. Crea Consultation rows.
   - `get_patient_csv_template()` / `get_consultation_csv_template()` — Plantillas descargables con ejemplos.
   - Manejo de errores por fila con límite de 50 errores reportados.
   - Soporte UTF-8 con BOM (compatible con Excel).

2. **`clinic.py`** — 4 nuevos endpoints:
   - `POST /clinic/import/patients` — Subir CSV de pacientes (máx 5MB).
   - `POST /clinic/import/consultations` — Subir CSV de consultas (máx 5MB).
   - `GET /clinic/import/template/patients` — Descargar plantilla de pacientes.
   - `GET /clinic/import/template/consultations` — Descargar plantilla de consultas.
   - Solo accesible por `settings.manage` (owner).

3. **`frontend/app/admin/import/page.tsx`** (165 líneas) — UI de importación:
   - Toggle entre pacientes y consultas.
   - Botón de descargar plantilla CSV.
   - File input con drag-and-drop visual.
   - Resultado con contadores de creados/omitidos y lista de errores.
   - Tabla de formato esperado con ejemplo.

4. **`nav.ts`** — Enlace "Importar datos (CSV)" en la sección "Clínica" del sidebar.

**Comportamiento:**
- Los pacientes se crean con los campos cifrados (full_name, email, phone, tax_id, address).
- Las consultas se crean como "completed" con la fecha y tipo especificados.
- Si un paciente o doctor no se encuentra en las consultas, la fila se omite con error descriptivo.
- El email de los pacientes se busca en memoria (ineficiente para >1000 pacientes — mejora P3: buscar por email_hash).

---

## P2-16: Documentación de onboarding para clientes ✅ IMPLEMENTADO

**Impacto:** Sin guía de onboarding, cada cliente nuevo requiere intervención directa del equipo de soporte — no escalable.
**Archivos:** `docs/ONBOARDING.md` (nuevo), `frontend/lib/nav.ts`
**Tiempo estimado:** 30 minutos → **Completado**

**Lo implementado:**

1. **`docs/ONBOARDING.md`** (163 líneas) — Guía de 10 pasos:
   - Paso 1: Registro y activación
   - Paso 2: Configura tu clínica
   - Paso 3: Invita a tu equipo
   - Paso 4: Importa tus pacientes (CSV)
   - Paso 5: Importa tus consultas (CSV)
   - Paso 6: Configura servicios y tarifas
   - Paso 7: Configura la tarjeta de pago
   - Paso 8: Crea tu primera cita
   - Paso 9: Explora las funciones (tabla con 7 funciones)
   - Paso 10: Configura los add-ons
   - Sección de soporte con email, teléfono y chat
   - FAQ con 4 preguntas frecuentes

2. **`nav.ts`** — Enlace "Guía de onboarding" en la sección "Clínica" del sidebar.

---

## P2-14: Sección de soporte visible en la landing page ✅ IMPLEMENTADO

**Impacto:** Sin información de soporte visible, el prospecto no confía — no sabe a quién llamar si algo falla. Es una objeción de compra frecuente en demos.
**Archivos:** `frontend/app/page.tsx`
**Tiempo estimado:** 30 minutos → **Completado**

**Lo implementado:**

Sección nueva entre FAQ y CTA final con 3 tarjetas de contacto:

1. **Email** — `soporte@klinetrix.es` con enlace `mailto:`; cualquier promesa de tiempo de respuesta debe confirmarse antes de publicarse.
2. **Teléfono** — `900 000 000` con enlace `tel:` y horario de atención.
3. **Chat en vivo** — Enlace a `/contact` con indicación de disponibilidad en horario laboral.

Cada tarjeta tiene icono SVG inline, hover con borde azul y sombra, y diseño responsive (1 columna en móvil, 3 en desktop).

**Nota:** Los datos de contacto (email, teléfono) son placeholders — el usuario debe reemplazarlos con los reales.

---

## P2-18: Dashboard de Analytics SaaS para superadmin ✅ IMPLEMENTADO

**Impacto:** Sin dashboard de analytics, el IT admin no tiene visibilidad de negocio: no sabe el churn rate, la conversión de trial, la distribución por plan, ni las tendencias de MRR. Es crítico para tomar decisiones de pricing y ventas.
**Archivos:** `backend/app/api/platform.py` (nuevo endpoint), `frontend/app/superadmin/analytics/page.tsx` (nueva), `frontend/lib/nav.ts`
**Tiempo estimado:** 2 horas → **Completado**

**Lo implementado:**

1. **`platform.py`** (`GET /platform/analytics`) — Endpoint con 8 secciones de métricas:
   - `summary`: MRR actual, total de clínicas, usuarios, pacientes
   - `plan_distribution`: clínicas por plan con precio mensual
   - `status_distribution`: clínicas por estado (active, trial, suspended)
   - `trial_conversion`: convertidas, expiradas, en trial ahora, tasa de conversión %
   - `signup_cohort`: clínicas registradas por mes (últimos 12 meses)
   - `top_clinics`: top 10 clínicas por ingreso mensual
   - `top_addons`: add-ons más rentables con número de clínicas
   - `churn_metrics`: facturas perdidas por mes (últimos 3 meses)
   - `mrr_trend`: evolución del MRR (últimos 6 meses)

2. **`superadmin/analytics/page.tsx`** (255 líneas) — Dashboard visual con:
   - 4 KPI cards: MRR, clínicas, usuarios, conversión de trial
   - Gráfico de barras CSS puro: evolución del MRR (6 meses)
   - Gráfico de barras CSS puro: cohort de signups (12 meses)
   - Distribución por plan con barras de progreso
   - Estado de clínicas con badges de color
   - Conversión de trial en 4 tarjetas (convertidas, expiradas, activas, tasa %)
   - Tabla de churn (facturas perdidas, 3 meses)
   - Top 10 clínicas por ingreso
   - Top add-ons por rentabilidad

3. **`nav.ts`** — Enlace "Analytics" en la sección "Plataforma" del sidebar del superadmin.

**Comportamiento:**
- Solo accesible por superadmin (it_admin).
- Los gráficos son CSS puro, sin dependencias de charting.
- Si no hay datos, muestra EmptyState descriptivo.

---

## P2-19: Modo oscuro en el frontend ✅ IMPLEMENTADO

**Impacto:** Sin modo oscuro, los usuarios que trabajan en horarios nocturnos (guardias, telemedicina nocturna) tienen una experiencia visual incómoda. Es una expectativa estándar en aplicaciones SaaS modernas y mejora la percepción de calidad del producto.
**Archivos:** `tailwind.config.js`, `lib/useTheme.tsx` (nuevo), `app/layout.tsx`, `components/ui/layout.tsx`, `components/ui/components.tsx`, `components/ui/icons.tsx`
**Tiempo estimado:** 1.5 horas → **Completado**

**Lo implementado:**

1. **`tailwind.config.js`** — `darkMode: 'class'` para activar/desactivar con la clase `dark` en `<html>`.

2. **`lib/useTheme.tsx`** (57 líneas, nuevo) — Hook y context de React:
   - `ThemeProvider` envuelve toda la app en `app/layout.tsx`
   - `useTheme()` retorna `{ theme, setTheme, toggle }`
   - Persistencia en `localStorage` (`telemed-theme`)
   - Detección automática de preferencia del sistema (`prefers-color-scheme: dark`)
   - `suppressHydrationWarning` en `<html>` para evitar desincronización SSR/CSR

3. **`components/ui/icons.tsx`** — Iconos `IconSun` y `IconMoon` en el mismo estilo que los existentes (SVG stroke, strokeWidth 1.5).

4. **`components/ui/layout.tsx`** (SidebarLayout):
   - Toggle de tema en el header, entre rightActions y logout
   - Muestra sol en modo oscuro, luna en modo claro
   - Header con `dark:bg-surface-900`, textos con `dark:text-surface-100`
   - Banners de impersonación, plan gratuito y trial con variantes oscuras
   - Estado "clínica suspendida" y "sin acceso" con variantes oscuras
   - Main content area con `dark:bg-surface-950`

5. **`components/ui/components.tsx`** — Todos los componentes actualizados:
   - **Button:** secondary y ghost con dark variants
   - **Badge:** todos los variantes con fondo oscuro semitransparente
   - **Card:** `dark:bg-surface-800`, `dark:border-surface-700`
   - **StatCard:** label y value con dark variants
   - **Alert:** todos los variantes con dark variants
   - **Input/Select/Textarea:** fondo oscuro, texto claro, bordes oscuros
   - **EmptyState:** icono y texto con dark variants
   - **ProgressBar:** track con `dark:bg-surface-700`
   - **Modal:** overlay más oscuro, contenido con `dark:bg-surface-800`
   - **Spinner:** texto con dark variant
   - **Toggle:** track con `dark:bg-surface-600`
   - **Table/Tr/Td:** bordes y texto con dark variants

**Comportamiento:**
- La preferencia se guarda en localStorage y persiste entre sesiones
- Si no hay preferencia guardada, se detecta la del sistema operativo
- El toggle es accesible con `aria-label="Cambiar tema"` y tooltip
- No hay flash de tema incorrecto gracias a `suppressHydrationWarning`
- El sidebar permanece oscuro en ambos modos (ya era oscuro)

---

## P2-17: Configurar STRIPE_WEBHOOK_SECRET en producción ⚠️ REQUIERE ACCESO A STRIPE DASHBOARD

**Impacto:** Sin el webhook secret real, los eventos de Stripe (pagos fallidos, pagos exitosos, setup de tarjeta) no se procesan — las clínicas no se suspenden/reactivan automáticamente y los pagos no se marcan.

**Estado según el plan original:** Se anotó que el `.env` contenía un placeholder y que faltaba el valor real. Esta revisión no inspeccionó la configuración; confirmar el secreto en cada entorno de despliegue y no guardar su valor en documentación ni en el repositorio.

**Pasos para configurar (acción del usuario):**

1. **Obtén la URL pública del backend:**
   - En desarrollo local: usa [ngrok](https://ngrok.com/) o similar: `ngrok http 8000`
   - En producción: la URL del servidor (ej. `https://api.tuclinica.com`)
   - El endpoint completo será: `POST https://tu-url.com/api/v1/webhooks/stripe-saas`

2. **En el dashboard de Stripe:**
   - Ve a [Stripe Dashboard → Developers → Webhooks](https://dashboard.stripe.com/test/webhooks)
   - Pulsa "Add endpoint"
   - Introduce la URL: `https://tu-url.com/api/v1/webhooks/stripe-saas`
   - Selecciona los eventos a escuchar:
     - `invoice.payment_failed`
     - `invoice.payment_succeeded`
     - `checkout.session.completed`
     - `payment_intent.payment_failed`
     - `payment_intent.succeeded`
   - Pulsa "Add endpoint"

3. **Copia el Webhook signing secret:**
   - Tras crear el endpoint, Stripe muestra un `whsec_...` (ej. `whsec_a1b2c3d4e5f6...`)
   - Copia este valor

4. **Configura el entorno de despliegue:**
   ```
   # Inyecta el valor mediante el gestor de secretos o una variable protegida
   STRIPE_WEBHOOK_SECRET=whsec_TU_VALOR_REAL_AQUI
   ```

5. **Reinicia el backend** para que cargue el nuevo valor.

6. **Verifica:**
   - En el dashboard de Stripe → Webhooks → pulsa "Send test helper" en el endpoint
   - El backend debe loguear el evento de prueba
   - El endpoint devuelve `200 OK`

**Nota:** El webhook ya está implementado en `backend/app/api/webhooks.py` (P1-2). La configuración efectiva del secreto y su recepción deben probarse en cada entorno antes de habilitar los cobros.

---

## P2-20: Add-ons publicados disponibles durante el trial ✅ IMPLEMENTADO

**Impacto histórico:** Durante los 14 días de trial, el gating impedía probar add-ons. El estado actual incluye en trial solo productos publicados: reserva online, portal, recordatorios por WhatsApp y exportación FHIR R4; la videoconsulta no forma parte de esa oferta.
**Archivos:** `backend/app/core/permissions.py`
**Tiempo estimado:** 0.5 horas → **Completado**

**Lo implementado:**

1. **`_clinic_is_in_trial()`** (nueva función helper) — verifica si `clinic.status == "trial"` con caché en memoria por `clinic_id` para evitar queries N+1 cuando se llama desde router-level dependency + endpoint-level.

2. **`clinic_has_addon()`** mejorada — durante el trial permite solo add-ons activos y publicados; no consulta `ClinicAddon` para conceder el acceso incluido.

3. **`enabled_addons()`** mejorada — durante el trial devuelve add-ons activos/publicados, excluyendo productos en desarrollo y códigos retirados.

4. **`require_addon()`** mejorada — aplica el acceso incluido de trial solo a complementos activos y publicados; lo demás conserva el 402.

**Comportamiento:**
- **Actualización 1-dic-2026:** solo los add-ons activos y publicados están disponibles durante el trial; los excesos medidos no se cobran y tras el trial se exige contratación explícita.
- El trial no permite productos de roadmap ni códigos retirados.
- Al expirar el trial y pasar a "active" con plan de pago, el gating funciona normalmente: solo los add-ons contratados están disponibles.
- Al expirar el trial sin tarjeta, la clínica se suspende y pierde acceso a todo.
- El caché en memoria evita queries repetidas para la misma clínica en la misma request.
- El caché se invalida implícitamente al reiniciar el proceso. Para producción, migrar a Redis (ya resuelto con P2-9).

---

## P2-21: Templates de emails profesionales ✅ IMPLEMENTADO

**Impacto:** Los 10 tipos de email del sistema usaban HTML inline mínimo — sin branding, sin tablas para compatibilidad con clientes de email (Gmail/Outlook), sin botones estilizados, sin footer con datos de la clínica. Esto hacía que los emails parecieran genéricos y poco profesionales, reduciendo la confianza del cliente y la tasa de apertura/clic.
**Archivos:** `backend/app/services/email_templates.py` (nuevo, 318 líneas), `backend/app/services/email.py` (integración)
**Tiempo estimado:** 1 hora → **Completado**

**Lo implementado:**

1. **`email_templates.py`** — Módulo completo con:
   - **Constantes de marca** centralizadas — cambiar colores, nombre y URL afecta a todos los templates
   - **Bloques reutilizables:** `_header()` (banner azul con logo + nombre de clínica), `_button()` (CTA compatible Gmail/Outlook), `_info_table()` (tabla clave-valor), `_alert()` (banners de info/success/warning/danger), `_footer()` (datos de clínica, enlace de baja, copyright), `_wrap()` (layout completo 600px con tablas)
   - **10 templates profesionales:**
     - `consultation_confirmation` — confirmación de cita con tabla de detalles y botón de sala Jitsi
     - `temporary_password` — contraseña destacada en caja con borde punteado + botón de login
     - `password_reset` — enlace de restablecimiento con advertencia de expiry
     - `patient_invoice` — factura con tabla de detalles
     - `dunning` — cobro fallido con alert rojo/amarillo según si está bloqueado
     - `portal_link` — acceso al portal con advertencia de seguridad
     - `welcome` — bienvenida con lista de features y botón al dashboard
     - `reminder_24h` — recordatorio de consulta con detalles y sala Jitsi
     - `invoice_saaS` — factura de suscripción SaaS
     - `trial_reminder` — 3 variantes (4 días, 2 días, último día) con urgencia progresiva

2. **`email.py`** — Los 10 métodos de `EmailService` ahora llaman a `email_templates.*` en lugar de generar HTML inline. Parámetro `clinic_name` opcional añadido para personalizar por clínica.

**Características técnicas:**
- Tablas HTML con `role="presentation"` para compatibilidad máxima con Gmail, Outlook, Apple Mail
- Estilos inline (no CSS externo) — los clientes de email eliminan `<style>` tags
- Ancho fijo 600px — estándar de la industria para emails transaccionales
- Colores de marca consistentes (#2563eb azul primario)
- Footer con enlace de baja RGPD y copyright
- Doctype HTML5 con meta viewport para móvil

---

## P2-22: Panel de soporte integrado ✅ IMPLEMENTADO

**Impacto:** Las clínicas no tenían un canal estructurado para reportar incidencias. Dependían del email, lo que hacía imposible rastrear el estado, priorizar o medir tiempos de respuesta.
**Archivos:** `backend/app/models/support.py`, `backend/app/schemas/support.py`, `backend/app/api/support.py`, `frontend/app/admin/support/page.tsx`, `frontend/app/superadmin/support/page.tsx`, `nav.ts`

**Lo implementado:**

1. **Modelos:** `SupportTicket` (clinic_id, subject, category, status, priority, assigned_to) y `SupportMessage` (body, is_internal para notas internas del superadmin).
2. **API:** 7 endpoints — crear ticket, listar, ver detalle, añadir mensaje, actualizar estado, listar admin con filtros, estadísticas admin.
3. **UI clínica:** Formulario de creación, lista con badges, vista de detalle con mensajes y respuesta.
4. **UI superadmin:** 4 KPI cards, filtros por estado/prioridad, lista expandible con cambio de estado, distribución por categoría y prioridad.
5. **Navegación:** "Soporte" en admin, "Tickets soporte" en superadmin.

---

## P2-23: Audit log mejorado ✅ IMPLEMENTADO

**Impacto:** El sistema de audit log existía pero la API no tenía filtros avanzados y la UI usaba un patrón antiguo. Sin filtros, era difícil investigar accesos específicos o generar reportes para el DPO.
**Archivos:** `backend/app/api/rgpd.py`, `frontend/app/admin/audit-logs/page.tsx`

**Lo implementado:**

1. **API mejorada** (`GET /rgpd/audit/logs`) — filtros por `action`, `resource_type`, `from_date`, `to_date` además de `patient_id` y `clinic_id`. Query SQL dinámica con `.filter()` encadenado.
2. **UI modernizada** — `useSession()` + `api()` en lugar de fetch directo. `SidebarLayout` con title. Filtros dinámicos por acción y tipo de recurso (se llenan automáticamente desde los datos).
3. **Stats** — 3 KPI cards: total registros, tipos de acción, tipos de recurso.
4. **Búsqueda** — filtro en cliente por usuario, acción, recurso y detalles.

---

## P2-24: Consentimiento explícito antes de tratamiento ✅ IMPLEMENTADO

**Impacto:** El modelo `PatientConsent` existía y se creaba al hacer la primera consulta, pero no había validación de que el consentimiento existiera antes de crear registros clínicos. Esto era un riesgo legal: se podían crear historias clínicas sin consentimiento activo del paciente.
**Archivos:** `backend/app/api/doctor.py`, `backend/app/api/rgpd.py`

**Lo implementado:**

1. **Validación en `create_patient_record`** (`doctor.py`) — antes de crear un `ClinicalRecord`, se verifica que exista un `PatientConsent` activo de tipo `data_processing`. Si no existe, devuelve 403 con mensaje claro indicando que se necesita consentimiento.

2. **Endpoint `GET /rgpd/consent/{patient_id}/check`** (`rgpd.py`) — retorna el estado del consentimiento del paciente: `has_consent` (booleano), versión, fecha de consentimiento y si tiene firma. Permite al frontend verificar antes de intentar crear un registro.

**Comportamiento:**
- Si el paciente ya dio consentimiento en la primera consulta (`accept_privacy=True`), los registros clínicos se crean sin problema.
- Si alguien intenta crear un registro sin consentimiento, la API devuelve 403 con instrucciones claras.
- El consentimiento se puede registrar vía `POST /rgpd/consent/{patient_id}` (endpoint existente).

---

## P2-25: Trial individual por add-on (14 días) ✅ IMPLEMENTADO

**Impacto:** Sin trial individual, las clínicas ya activas no podían probar add-ons publicados específicos sin activar un trial completo de la clínica. No se aplica a productos retirados ni a funciones todavía no disponibles.
**Archivos:** `frontend/components/superadmin/ClinicCommercial.tsx`
**Tiempo estimado:** 0.5 horas → **Completado**

**Lo implementado:**

1. **`ClinicCommercial.tsx`** (169 líneas añadidas) — Funciones `startTrial()` y `revokeTrial()`:
   - `startTrial()` activa un add-on publicado con `expires_at` a 14 días desde hoy.
   - `revokeTrial()` desactiva el add-on y limpia el campo `expires_at`.
   - Badge visual con días restantes del trial (warning), expirado (danger) o permanente (success).
   - Botón "Trial 14d" / "Revocar" por cada add-on.

2. **Backend sin cambios:** `platform.py` ya soporta `expires_at` en `PUT /clinics/{id}/addons/{code}` y `permissions.py` ya respeta el campo en `clinic_has_addon()`.

**Comportamiento:**
- El superadmin puede activar durante 14 días un add-on activo y publicado para que una clínica lo pruebe.
- Funciona con cualquier clínica, no solo las en trial global (diferencia con P2-20).
- Productos de roadmap o retirados no se pueden activar ni ofrecer como trials.
- El badge muestra los días restantes en tiempo real.

---

## P2-26: Datos fiscales obligatorios para upgrade a plan de pago ✅ IMPLEMENTADO

**Impacto histórico:** No había forma de ver ni editar los datos fiscales de una clínica desde el panel del superadmin. La validación de campos requeridos mejora la calidad de los datos para facturación, pero no determina por sí sola la validez fiscal de una factura ni el cumplimiento tributario.
**Archivos:** `backend/app/api/billing.py`, `backend/app/schemas/plan.py`, `frontend/components/superadmin/ClinicFiscal.tsx` (nuevo), `frontend/app/superadmin/clinics/[id]/page.tsx`, `backend/app/api/clinic.py`
**Tiempo estimado:** 1.5 horas → **Completado**

**Lo implementado:**

1. **Backend — Schema** (`schemas/plan.py`) — `BillingClinicDetail` ampliado con `legal_name`, `tax_id`, `address`, `phone`, `email`, `invoice_prefix`. Nuevo schema `ClinicFiscalDataIn` para actualizar datos fiscales.

2. **Backend — API** (`billing.py`) — Nuevo endpoint `POST /billing/clinics/{clinic_id}/fiscal-data` para que el superadmin actualice los datos fiscales de la clínica. Endpoint `assign_plan_to_clinic` mejorado: valida que `legal_name`, `tax_id` y `address` estén completos antes de asignar un plan de pago. Si faltan, devuelve 422 con lista de campos que faltan.

3. **Backend — Self-service** (`clinic.py`) — El endpoint `POST /clinic/billing/plan` (cambio de plan por el propio admin de la clínica) ahora valida los mismos datos fiscales antes de permitir el upgrade. Mensaje de error indica dónde rellenar los datos.

4. **Frontend — Componente** (`ClinicFiscal.tsx`, 224 líneas) — Panel integrado en `/superadmin/clinics/{id}` con:
   - Vista de solo lectura con 6 campos fiscales y badges de completado/incompletado
   - Alerta visible cuando faltan datos obligatorios
   - Modo edición con formulario completo (razón social, NIF/CIF, dirección fiscal, teléfono, email, prefijo de factura)
   - Indicadores visuales: ✓ verde para campos completos, ✗ rojo para campos faltantes
   - Reload automático de la página tras guardar

5. **Frontend — Integración** (`clinics/[id]/page.tsx`) — `ClinicFiscal` añadido entre "Información General" y "Uso del mes". Interfaz `ClinicDetail` ampliada con los 6 campos fiscales.

**Comportamiento:**
- El superadmin ve los datos fiscales de cada clínica con un vistazo rápido.
- Si faltan datos obligatorios, no puede asignar un plan de pago (ni desde el superadmin ni desde el self-service de la clínica).
- Los planes gratuitos no requieren datos fiscales.
- Los datos fiscales se guardan en el modelo `Clinic` que ya tenía los campos (`legal_name`, `tax_id`, `address`, `phone`, `email`, `invoice_prefix`).

---

## P2-27: Status page pública ✅ IMPLEMENTADO

**Impacto:** Sin status page, las clínicas no tienen visibilidad del estado de los servicios. Cuando algo falla, no saben si es un problema de Klinetrix o de su conexión — generan llamadas de soporte innecesarias y pierden confianza. Una status page pública es estándar en SaaS y transmite profesionalidad.
**Archivos:** `backend/app/models/extras.py`, `backend/app/api/monitoring.py`, `frontend/app/status/page.tsx` (nueva), `frontend/app/superadmin/status/page.tsx` (nueva), `frontend/lib/nav.ts`, `frontend/app/page.tsx`
**Tiempo estimado:** 2 horas → **Completado**

**Lo implementado:**

1. **Modelo `StatusIncident`** (`extras.py`) — tabla con `title`, `description`, `service`, `severity`, `status`, `started_at`, `updated_at`, `resolved_at`. Permite registrar incidencias con historial completo.

2. **Backend — 4 nuevos endpoints** (`monitoring.py`):
   - `GET /monitoring/status` — estado detallado de 6 servicios (DB, Backend API, Redis, Email, Stripe, Jitsi) con estado general, incidencias activas y uptime 30 días.
   - `GET /monitoring/status/incidents` — lista pública de incidencias (incluyendo resueltas).
   - `POST /monitoring/status/incidents` — crear incidente (solo it_admin/superuser).
   - `PATCH /monitoring/status/incidents/{id}` — actualizar estado de incidente (solo it_admin/superuser).

3. **Página pública `/status`** (276 líneas) — estado en tiempo real con:
   - Indicador general con color (operativo, degradado, interrupción parcial, interrupción mayor)
   - Disponibilidad 30 días calculada a partir de incidencias resueltas
   - Lista de 6 servicios con estado individual
   - Incidencias activas destacadas con badges de estado y severidad
   - Historial completo de incidencias
   - Auto-refresh cada 30 segundos
   - Modo oscuro soportado

4. **Panel de gestión `/superadmin/status`** (392 líneas) — para el IT admin:
   - Vista del estado general y servicios
   - Formulario para crear incidencias (título, descripción, servicio, severidad, estado)
   - Cambio de estado inline con select (investigating → identified → monitoring → resolved)
   - Incidencias activas y resueltas separadas
   - Enlace a la página pública

5. **Navegación** — "Estado del sistema" en el sidebar del superadmin y en el footer de la landing page.

**Comportamiento:**
- La página pública es accesible sin login — cualquier persona puede ver el estado.
- Solo el IT admin puede crear y actualizar incidencias.
- El estado general se calcula automáticamente: error en cualquier servicio → major_outage, incidencias activas → degraded, servicios degradados → partial_outage, todo OK → operational.
- El uptime se calcula restando el tiempo de incidencias resueltas de los últimos 30 días.
- Al marcar un incidente como "resolved", se registra automáticamente `resolved_at`.

---

## P2-28: Páginas legales públicas y registro de actividades ✅ IMPLEMENTADO

**Impacto histórico:** El plan registró la creación de páginas públicas y una herramienta de registro de actividades. Este informe no verifica el texto legal actual, la aplicabilidad de obligaciones a cada organización ni el cumplimiento normativo; se requiere revisión jurídica independiente.
**Archivos:** `frontend/app/privacidad/page.tsx` (nueva), `frontend/app/terminos/page.tsx` (nueva), `backend/app/models/extras.py`, `backend/app/api/rgpd.py`, `frontend/app/superadmin/dpo-register/page.tsx` (nueva), `frontend/lib/nav.ts`
**Tiempo estimado:** 2 horas → **Completado**

**Lo implementado:**

1. **Página `/privacidad`** (208 líneas) — Política de Privacidad completa con 9 secciones:
   - Responsable del tratamiento con contacto DPO
   - Datos que se recogen y finalidad (4 categorías: identificación, salud, facturación, navegación)
   - Base legal del tratamiento (Art. 6 y 9 RGPD)
   - Destinatarios y subresponsables (Stripe, Postmark, Jitsi, infraestructura)
   - Medidas de seguridad (cifrado, RBAC, audit log, anonimización)
   - Plazo de conservación (el texto histórico menciona 25 años para historia clínica y 4 años para facturación; verificar su validez jurídica y ámbito antes de aplicarlo)
   - Derechos del usuario (Arts. 15-22 RGPD) con enlace a la AEPD
   - Cookies (solo esenciales)
   - Modificaciones con aviso de 30 días

2. **Página `/terminos`** (275 líneas) — Términos y Condiciones con 14 secciones:
   - Partes y objeto del contrato
   - Descripción del servicio SaaS
   - Registro y cuenta
   - Período de prueba (14 días, sin tarjeta)
   - Suscripción y pagos (Stripe, prorate, sin reembolsos)
   - Obligaciones del cliente (legislación sanitaria, consentimientos)
   - Propiedad intelectual
   - Protección de datos (responsable vs subresponsable)
   - Disponibilidad y SLA (99.5% en la versión histórica; confirmar que ese compromiso sigue en el contrato antes de anunciarlo)
   - Limitación de responsabilidad
   - Modificaciones del servicio
   - Resolución del contrato (export 30 días, anonimización)
   - Legislación aplicable y jurisdicción
   - Contacto legal

La descripción anterior enumera secciones técnicas del contenido que se propuso; no constituye una evaluación legal del contenido vigente ni confirma un SLA contractual.

3. **Modelo `DataProcessingRegister`** (`extras.py`) — tabla con todos los campos del Art. 30 RGPD:
   - `processing_name`, `purpose`, `data_categories`, `recipients`
   - `transfers_outside_eu` (boolean), `transfer_mechanism` (SCC/adequacy/BCR)
   - `retention_period`, `security_measures`
   - `dpo_name`, `dpo_email`, `dpo_address`
   - `last_reviewed_at`, `next_review_at`, `is_active`

4. **Backend — 4 endpoints CRUD** (`rgpd.py`):
   - `GET /rgpd/dpo/register` — lista todas las entradas
   - `POST /rgpd/dpo/register` — crea nueva entrada
   - `PUT /rgpd/dpo/register/{id}` — actualiza entrada (incluyendo fechas de revisión)
   - `DELETE /rgpd/dpo/register/{id}` — elimina entrada
   - Solo accesible por it_admin/superuser

5. **Panel `/superadmin/dpo-register`** (509 líneas) — CRUD completo con:
   - Estadísticas resumen: total entradas, activas, transferencias fuera UE
   - Lista expandible con badges de estado y transferencias
   - Formulario modal con todos los campos del Art. 30
   - Botón "Marcar como revisada" que setea `last_reviewed_at` y `next_review_at` (+1 año)
   - Caja informativa sobre el Art. 30 RGPD

6. **Navegación** — "Registro DPO (RGPD)" en el sidebar del superadmin.

**Comportamiento:**
- Las páginas legales son públicas, accesibles sin login, con diseño consistente con la app y modo oscuro.
- El registro de actividades es solo para el superadmin; contar con la herramienta no acredita por sí solo el cumplimiento del Art. 30 RGPD.
- Cada entrada puede marcarse como revisada anualmente para mantener el registro actualizado.

---

## P2-29: Tarifa híbrida por puestos simultáneos y profesionales nominativos ✅ IMPLEMENTADO

**Impacto:** El cobro solo por médico penalizaba clínicas con turnos rotativos; el cobro solo por puesto tampoco reconocería el trabajo clínico individual. La tarifa híbrida busca equilibrar concurrencia, identidades individuales y precio de entrada.
**Archivos:** `backend/app/models/plan.py`, `backend/app/models/clinic.py`, `backend/app/models/saas.py`, `backend/app/services/billing.py`, `backend/app/api/clinic.py`, `backend/app/api/platform.py`, `backend/app/main.py`, `backend/alembic/versions/add_hybrid_pricing.py`, landing y pantallas de suscripción/superadmin.

**Catálogo nuevo (mensual, antes de IVA):**

| Plan | Base | Puestos | Profesionales | Puesto extra | Profesional extra |
|------|-----:|--------:|--------------:|-------------:|-------------------:|
| Starter | 29€ | 1 | 2 | 15€ | 8€ |
| Professional | 59€ | 3 | 6 | 14€ | 6€ |
| Business | 119€ | 6 | 12 | 13€ | 5€ |

**Reglas implementadas:**
- El cálculo SaaS suma cuota base, profesionales excedentes, puestos contratados excedentes, administrativos excedentes y add-ons/consumo.
- Superadmin configura puestos contratados en la ficha de clínica; las cuentas profesionales siguen siendo individuales y no compartibles.
- El prorrateo de cambio de plan incluye cuotas y sobrecostes de licencias; add-ons no cambian con el plan y quedan fuera de ese diferencial.
- La actualización del catálogo crea condiciones heredadas para clínicas existentes: conserva cuotas y límites previos y no agrega cargos por puestos. Las clínicas con precio especial requieren soporte para cambiar de plan.
- El backend limita las sesiones de puesto activas conforme al número configurado para la clínica. La reserva/renovación usa una lease de navegador de cinco minutos; no detecta ni cuenta ordenadores físicos.

**Ejemplos probados:** 3 profesionales/2 puestos = 52€ con Starter o 59€ con capacidad de Professional; 15 profesionales/8 puestos = 160€ con Business.

---

## PRÓXIMOS PASOS (fuera del plan original)

Los siguientes items se han identificado como mejoras post-plan que no bloquean demos ni ventas:

| Prioridad | Tarea | Impacto |
|-----------|-------|---------|
| P2 | ✅ Añadir CAPTCHA real al signup — P2-11: Cloudflare Turnstile invisible | Seguridad |
| P2 | ⚠️ Verificar `STRIPE_WEBHOOK_SECRET` por entorno — P2-17; no verificado en esta revisión | Webhook funcional |
| P2 | ✅ Emails de recordatorio de trial — P2-12: día 10, 12, 14 automáticos | Conversión de trial a pago |
| P2 | ✅ Mostrar `addon_usage[]` en la UI — P2-13: barras de progreso y overage | Transparencia para el cliente |
| P3 | ✅ Sección de soporte visible en la landing — P2-14: email, teléfono, chat | Confianza |
| P3 | ✅ Script de migración CSV — P2-15: Importar pacientes y consultas | Reducir fricción de onboarding |
| P3 | ✅ Documentación de onboarding — P2-16: Guía paso a paso de 10 pasos | Soporte escalable |
| P2 | ✅ Modo oscuro en el frontend — P2-19: Toggle en header, todos los componentes UI | Experiencia de usuario |
| P2 | ✅ Add-ons disponibles en trial — P2-20: bypass de gating para clínicas en trial | Conversión de trial a pago |
| P2 | ✅ Templates de emails profesionales — P2-21: 10 templates con branding, tablas HTML, botones CTA | Percepción de calidad |
| P2 | ✅ Panel de soporte integrado — P2-22: sistema de tickets con API, UI clínica y panel superadmin | Soporte escalable |
| P2 | ✅ Audit log mejorado — P2-23: filtros avanzados en API, UI modernizada con stats y filtros dinámicos | Herramientas de trazabilidad; no certificación |
| P2 | ✅ Consentimiento explícito — P2-24: validación antes de crear historia clínica + endpoint de check | Control técnico; no acredita cumplimiento legal completo |
| P2 | ✅ Trial de add-on individual — P2-25: activar cualquier add-on durante 14 días desde /superadmin/clinics/{id} con badge de días restantes y botón de revocar | Demo de add-ons |
| P2 | ✅ Datos fiscales obligatorios para upgrade — P2-26: panel de datos fiscales en /superadmin/clinics/{id} con validación antes de asignar plan de pago (superadmin y self-service) | Validación de campos; no determina cumplimiento tributario |
| P2 | ✅ Status page pública — P2-27: página /status con estado en tiempo real de 6 servicios, historial de incidencias, uptime 30 días y panel de gestión en /superadmin/status | Transparencia operativa |
| P2 | ✅ Páginas legales públicas — P2-28: /privacidad (9 secciones RGPD) y /terminos (14 secciones) accesibles desde el footer | Contenido requiere revisión jurídica |
| P2 | ✅ Registro de actividades — P2-28: modelo + API CRUD + panel /superadmin/dpo-register con estadísticas y revisión anual | Herramienta de apoyo; no garantiza cumplimiento |
| P2 | ✅ Tarifa híbrida — P2-29: cuota, puestos y profesionales nominativos, migración de catálogo y preservación de tarifas anteriores | Competitividad y transparencia |

### Mejoras futuras (no bloquean demos ni ventas)

| Prioridad | Tarea | Impacto |
|-----------|-------|---------|
| P2 | Programa de referral — incentivar a clientes satisfechos con meses gratis | Crecimiento orgánico |
| P2 | Blog + SEO — contenido para inbound orgánico | Adquisición de tráfico |
| P2 | API pública — para integraciones con farmacias y laboratorios | Ecosistema de partners |
| P2 | Retry con backoff exponencial — mejorar reintento de pagos (1d, 3d, 7d, 14d) | Reducir churn por fallos temporales |
| P3 | Backups automáticos de PostgreSQL — pg_dump diario con retención | Protección de datos |
| P3 | Stripe Tax — cálculo automático de IVA por país | Expansión internacional |
