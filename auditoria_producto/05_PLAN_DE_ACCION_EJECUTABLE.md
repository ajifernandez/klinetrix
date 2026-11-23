# PLAN DE ACCIÓN EJECUTABLE

**Fecha:** 23 de noviembre de 2026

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
2. **Navegación** — Logo Telemed, enlace "Soy paciente" (/portal), "Iniciar sesión" (/login), CTA "Probar gratis" (/signup).
3. **Hero orientado a dolor** — Badge "14 días gratis · Sin tarjeta", H1 con copy principal, subtítulo con métricas (no-shows -25%), CTA dual: "Probar 14 días gratis" + "Solicitar demo", trust signals ("Sin tarjeta · Setup en 5 min · Soporte incluido").
4. **Pain points** — Sección "¿Te suena familiar?" con 5 dolores específicos: no-shows, papeleo, videoconsulta cara, reescritura de historias, falta de visibilidad.
5. **6 Feature cards** — Agenda inteligente, Historia clínica, Videoconsulta, Facturación automática, Portal del paciente, RGPD. Cada una con icono SVG, título y descripción orientada a beneficio con métricas.
6. **Tabla de precios** — 3 planes: Starter (29€/mes), Professional (79€/mes, "Más popular"), Business (149€/mes). Toggle mensual/anual con descuento -20%. Lista de características por plan. Link a Enterprise.
7. **Incluido en todos los planes** — 6 items con checkmark: historial clínico, recetas, agenda, RGPD, actualizaciones, sin permanencia.
8. **3 Testimonios** — Dra. María García (no-shows -30%), Dr. Carlos López (migración fácil, +15% facturación), Ana Martínez (llamadas -40%).
9. **FAQ con 7 preguntas** — Tarjeta de crédito, migración de datos, seguridad, videoconsulta, cancelación, soporte en español, VeriFactu.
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
   - 3 recetas con evolución de medicación (Enalapril → +Metformina → +Atorvastatina)
   - 5 pagos, 1 factura, 2 consentimientos (datos + videoconsulta)

2. **Laura Fernández Ruiz** (aguda) — 2 visitas:
   - Infección respiratoria (hace 15 días) → Control telefónico de mejora (hace 5 días)
   - 1 receta (Paracetamol), 2 pagos, 1 factura, 1 consentimiento
   - Alergia a penicilina registrada

3. **Antonio López Serrano** (post-operatorio) — 3 visitas:
   - Valoración pre-operatoria (hace 45 días) → Post-operatorio día 15 → Post-operatorio día 30
   - 1 receta post-operatoria (Paracetamol + Enoxaparina), 3 pagos, 1 factura, 2 consentimientos

4. **Carmen Martín Vega** (primera consulta) — 1 visita:
   - Primera consulta por ansiedad (hace 2 días), 45 minutos
   - 1 pago, 1 factura, 2 consentimientos

5. **Miguel Sánchez Torres** (con aseguradora Sanitas) — 2 visitas:
   - Lumbalgia aguda (hace 30 días) → Control de mejora (hace 10 días)
   - Póliza Sanitas SAN-2024-789012 con 80% de cobertura
   - Copagos reales: 10€ y 8€ (80% cubierto por aseguradora)
   - 1 receta, 2 pagos (copagos), 1 factura, 1 consentimiento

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

### P0-5: Crear consulta IN_PROGRESS para demo de video ✅ IMPLEMENTADO

**Impacto:** Sin consulta activa, no se puede demostrar Jitsi en vivo.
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

### P1-2: Implementar webhook de Stripe

**Impacto:** Sin webhook, no se detectan fallos de pago en tiempo real.
**Archivos:** `backend/app/api/webhooks.py` (nuevo endpoint)
**Tiempo estimado:** 2-3 horas

**Prompt para ejecutar:**
```
Añadir un endpoint de webhook de Stripe a backend/app/api/webhooks.py.

Requisitos:
1. Endpoint POST /api/v1/webhooks/stripe (sin JWT auth, protegido por signature)
2. Verificar signature con stripe.WEBHOOK_SECRET
3. Manejar estos eventos:
   - invoice.payment_failed → marcar invoice como failed, incrementar payment_failures
   - invoice.payment_succeeded → marcar invoice como paid, reactivar clínica si estaba suspended
   - checkout.session.completed → confirmar tarjeta guardada
4. Usar get_gateway() para interactuar con Stripe si es necesario
5. Loggear todos los eventos recibidos

El webhook debe ser idempotente (no procesar el mismo evento dos veces).
```

### P1-3: Implementar scheduler para run_billing()

**Impacto:** Sin scheduler, las facturas no se generan ni cobran automáticamente.
**Archivos:** `backend/app/main.py` o nuevo `services/billing_scheduler.py`
**Tiempo estimado:** 1-2 horas

**Opciones:**

**Opción A — APScheduler en FastAPI lifespan (recomendado para simple):**
```python
from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()
scheduler.add_job(lambda: run_billing(SessionLocal(), datetime.utcnow().strftime("%Y-%m")),
                  'cron', day=1, hour=2)
scheduler.start()
```

**Opción B — Cron en docker-compose:**
```yaml
billing-cron:
  image: alpine
  command: crond -f
  volumes:
    - ./scripts/billing.sh:/etc/periodic/daily/billing
```

### P1-4: Implementar self-service plan upgrade

**Impacto:** Sin self-service, las clínicas no pueden pagar sin contactar soporte.
**Archivos:** `backend/app/api/clinic.py` o nuevo endpoint, `frontend/app/admin/subscription/page.tsx`
**Tiempo estimado:** 3-4 horas

**Prompt para ejecutar:**
```
Crear un endpoint POST /api/v1/clinic/upgrade-plan que permita a una clínica
cambiar de plan por sí misma.

Requisitos backend:
1. Solo owner o medical_admin puede cambiar plan
2. Aceptar plan_id como body
3. Calcular prorate del mes actual (días restantes / días totales * nuevo precio - días restantes / días totales * viejo precio)
4. Si el prorate es positivo, generar una invoice inmediata con el差额
5. Si el prorate es negativo, generar un credit note
6. Actualizar clinic.plan_id
7. Loggear el cambio en plan_history

Requisitos frontend (en /admin/subscription):
1. Mostrar plan actual y planes disponibles
2. Botón "Cambiar a X" con confirmación
3. Mostrar prorate calculado antes de confirmar
4. Redirigir a Stripe Checkout si se necesita añadir tarjeta
```

### P1-5: Implementar trial de 14 días

**Impacto:** Sin trial con expiry, las clínicas se quedan en Free indefinidamente.
**Archivos:** `backend/app/api/signup.py`, `backend/app/services/saas_billing.py`
**Tiempo estimado:** 2 horas

**Prompt para ejecutar:**
```
Modificar el signup para crear clínicas en trial de 14 días en lugar de Free permanente.

Cambios en signup.py:
1. Al crear la clínica, setear status="trial" y trial_ends_at=now+14 días
2. Asignar el plan Professional (no Free) durante el trial
3. No requerir tarjeta en el signup

Cambios en saas_billing.py run_billing():
1. Cuando trial_ends_at < now:
   - Si la clínica tiene tarjeta → cambiar a status="active"
   - Si no tiene tarjeta → 7 días de grace (ya implementado)
   - Tras 7 días de grace sin tarjeta → status="suspended"
2. Enviar email de recordatorio a los 10, 12 y 14 días del trial

Cambiar el plan Free para que ya sea creado por _ensure_free_plan()
pero no se asigne en signup.
```

### P1-6: Arreglar email templates rotos

**Impacto:** Los emails muestran `{self.from_name}` literal en lugar del nombre.
**Archivos:** `backend/app/services/email.py`
**Tiempo estimado:** 15 minutos

**Prompt para ejecutar:**
```
Arreglar los f-strings rotos en backend/app/services/email.py.

Las siguientes líneas usan {self.from_name} sin prefix f:
- Línea ~124: html += "<p>{self.from_name}</p>"
- Línea ~131: html += "<p>{self.from_name}</p>"
- Línea ~156: html += f"<p>Accede a tu dashboard..."
- Línea ~175: html += f"<p>{self.from_name}</p>"

Añadir el prefix 'f' a cada string que contenga {self.from_name}.
Verificar que TODOS los templates en EmailService usan f-strings correctamente.
```

---

## P2 — MEJORAS DE CONVERSIÓN Y CRECIMIENTO

### P2-1: Implementar login rate limiting

**Archivos:** `backend/app/api/auth.py`
**Tiempo estimado:** 1 hora

**Prompt:**
```
Añadir rate limiting al endpoint /auth/login similar al de /public/signup.

Usar el mismo pattern in-memory por IP:
- Máximo 10 intentos fallidos por hora por IP
- Bloquear con 429 Too Many Requests
- Loggear intentos sospechosos

Para producción, migrar a Redis cuando se despliegue.
```

### P2-2: Deshabilitar OpenAPI docs en producción

**Archivos:** `backend/app/main.py`
**Tiempo estimado:** 10 minutos

**Prompt:**
```
En backend/app/main.py, condicionar openapi_url, docs_url y redoc_url
al environment. En producción, deshabilitarlos:

if settings.ENV == "production":
    openapi_url = None
    docs_url = None
    redoc_url = None
else:
    openapi_url = "/api/openapi.json"
    docs_url = "/api/docs"
    redoc_url = "/api/redoc"
```

### P2-3: Implementar export de datos del paciente (RGPD)

**Archivos:** `backend/app/api/rgpd.py`
**Tiempo estimado:** 2-3 horas

**Prompt:**
```
Añadir endpoint GET /api/v1/rgpd/patient/{id}/export que genere un archivo
ZIP con todos los datos de un paciente:
- Historias clínicas (JSON)
- Recetas (PDF)
- Consultas (JSON)
- Facturas (PDF)
- Consentimientos (JSON)

El paciente o el doctor responsable puede solicitar la export.
El archivo se genera y se descarga directamente.
```

### P2-4: Implementar borrado de paciente (RGPD)

**Archivos:** `backend/app/api/rgpd.py`
**Tiempo estimado:** 1-2 horas

**Prompt:**
```
Añadir endpoint DELETE /api/v1/rgpd/patient/{id} que borre un paciente
y todos sus datos asociados (historias clínicas, recetas, consultas).

Requisitos:
1. Solo owner, medical_admin o el propio paciente pueden borrar
2. Borrar en cascada o anonimizar (no borrar consultas del doctor, solo datos personales)
3. Loggear el borrado en audit log
4. Confirmar con doble paso (endpoint retorna token de confirmación, segundo DELETE con token borra)
```

### P2-5: Añadir tracking de uso por add-on

**Archivos:** `backend/app/services/usage_tracker.py`, `backend/app/models/plan.py`
**Tiempo estimado:** 2-3 horas

**Prompt:**
```
Implementar tracking de uso por add-on para calcular overage charges.

1. Añadir tabla AddonUsage(clinic_id, addon_code, month, usage_count, created_at)
2. En cada endpoint de add-on, incrementar el contador:
   - video_consultation: minutos usados
   - whatsapp_reminders: mensajes enviados
3. En calculate_monthly_bill(), incluir overage charges:
   - Si usage > included_units → charge = (usage - included) * unit_price
4. Mostrar el uso actual en /billing/my-plan
```

### P2-6: Implementar pasarela de pago para pacientes

**Archivos:** `backend/app/api/payments.py`, nuevo servicio
**Tiempo estimado:** 3-4 horas

**Prompt:**
```
Implementar pago online para pacientes usando Stripe Payment Links.

1. Endpoint POST /api/v1/payments/patient/{consultation_id}/create-link
   que genere un Stripe Payment Link para el monto de la consulta
2. El enlace se envía al paciente por email
3. Al pagar, el webhook de Stripe marca el Payment como COMPLETED
4. Generar factura automáticamente al completar el pago

Usar get_gateway() para interactuar con Stripe.
El paciente no necesita cuenta en la plataforma.
```

### P2-7: Panel de analytics para el cliente

**Archivos:** `backend/app/api/financial.py`, `frontend/app/admin/dashboard`
**Tiempo estimado:** 4-6 horas

**Prompt:**
```
Crear un dashboard de analytics en /admin que muestre al cliente:
1. Consultas atendidas este mes (con gráfico mensual)
2. No-shows reducidos (% vs mes anterior)
3. Ingresos por consulta (total y promedio)
4. Pacientes activos (nuevos vs recurrentes)
5. Tiempo promedio de consulta

Los datos deben ser clinic-scoped y solo visibles para owner y medical_admin.
```

---

## RESUMEN DE ESFUERZO

| Prioridad | Tareas | Tiempo estimado | Impacto |
|-----------|--------|-----------------|---------|
| P0 | 5 tareas | ~10-14 horas | Demo comercial viable |
| P1 | 6 tareas | ~13-18 horas | Capacidad de cobrar |
| P2 | 7 tareas | ~16-22 horas | Crecimiento y retención |
| **Total** | **18 tareas** | **~39-54 horas** | **Producto comercialmente viable** |

---

## ORDEN DE EJECUCIÓN RECOMENDADO

1. **Semana 1:** P0-1 a P0-5 (landing, Stripe, seed, email, video) → Demo viable
2. **Semana 2:** P1-1 a P1-6 (gating, webhook, scheduler, upgrade, trial, emails) → Cobro viable
3. **Semana 3:** P2-1 a P2-7 (seguridad, RGPD, tracking, pagos paciente, analytics) → Producto maduro
