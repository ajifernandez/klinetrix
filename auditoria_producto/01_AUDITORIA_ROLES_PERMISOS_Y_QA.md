# AUDITORÍA DE ROLES, PERMISOS Y QA FUNCIONAL

**Fecha:** 24 de noviembre de 2026 (actualizado post-P2-29, 41 tareas documentadas)

---

## 1. MATRIZ DE ROLES VS PERMISOS

### Roles detectados en código

| Rol | Archivo definición | Descripción |
|-----|-------------------|-------------|
| `owner` | `core/permissions.py` | Propietario de clínica — todos los permisos |
| `it_admin` | `core/permissions.py` | Administrador IT de la plataforma (superadmin) |
| `medical_admin` | `core/permissions.py` | Admin médico de la clínica |
| `administration` | `core/permissions.py` | Administrativo/recepción con billing |
| `reception` | `core/permissions.py` | Recepción básica |
| `specialist` | `core/permissions.py` | Médico especialista |
| `admin` | `core/permissions.py` (alias) | Alias legacy de `medical_admin` |
| `is_superuser` | `models/user.py` (flag) | Superadmin de plataforma — bypass total |

### Matriz de permisos (22 permisos definidos)

| Permiso | owner | it_admin | medical_admin | administration | reception | specialist |
|---------|:-----:|:--------:|:-------------:|:--------------:|:---------:|:----------:|
| patients.read | ✓ | | ✓ | ✓ | ✓ | ✓ |
| patients.write | ✓ | | ✓ | ✓ | ✓ | |
| clinical.read | ✓ | | ✓ | | | ✓ |
| clinical.write | ✓ | | ✓ | | | ✓ |
| consultations.manage | ✓ | | ✓ | ✓ | ✓ | |
| consultations.own | ✓ | | ✓ | | | ✓ |
| billing.view | ✓ | | ✓ | ✓ | | |
| billing.manage | ✓ | | ✓ | ✓ | | |
| settlements.view | ✓ | | ✓ | ✓ | | |
| insurance.manage | ✓ | | ✓ | ✓ | | |
| services.manage | ✓ | | ✓ | ✓ | | |
| staff.manage | ✓ | ✓ | ✓ | | | |
| settings.manage | ✓ | ✓ | ✓ | | | |
| subscription.view | ✓ | ✓ | ✓ | | | |
| audit.view | ✓ | ✓ | ✓ | | | |
| monitoring.view | ✓ | ✓ | ✓ | | | |
| templates.manage | ✓ | | ✓ | | | ✓ |
| earnings.own | ✓ | | | | | ✓* |

*`earnings.own` está en `ALL_PERMS` pero NO aparece en ningún `ROLE_PERMS`. Solo lo tiene `owner` por tener todos los permisos. Los specialists NO pueden ver sus ganancias a menos que sean `is_medical_professional` (que hereda los permisos de `specialist`, pero `earnings.own` no está en esa lista).

### Hallazgo: `is_medical_professional` flag como bypass implícito

**Archivo:** `core/permissions.py:60-62`
**Severidad:** Medio

```python
if user.is_medical_professional:
    perms |= ROLE_PERMS["specialist"]
```

Cualquier usuario con `is_medical_professional=True` hereda los permisos de `specialist` independientemente de su rol. Esto significa que un `reception` marcado como `is_medical_professional` podría acceder a historias clínicas y recetas.

**Recomendación:** Documentar este comportamiento y considerar si es intencional. Si un recepcionista necesita ver recetas, debería ser por su rol, no por un flag que puede asignarse independientemente.

---

## 2. BRECHAS DE SEGURIDAD DETECTADAS

### 🔴 Crítico: Endpoints sin protección de permisos

Varios endpoints API no usan `require_perm()` ni `require_addon()`:

| Endpoint | Archivo | Problema |
|----------|---------|----------|
| `GET /api/v1/auth/me` | `api/auth.py:423` | Cualquier usuario autenticado accede. OK, pero devuelve `billing` solo si tiene `settings.manage`. |
| `GET /api/v1/billing/my-plan` | `api/billing.py:453` | Cualquier usuario autenticado accede. Debería requerir al menos `subscription.view`. |
| `POST /api/v1/public/signup` | `api/signup.py:108` | Público intencionalmente. ✅ RESUELTO (P2-11) — Cloudflare Turnstile invisible con fallback a honeypot + rate limiting. |
| `GET /api/v1/public/c/{slug}` | `api/signup.py:104` | Público — expone servicios, precios y equipo de cualquier clínica activa. |
| Webhook Postmark | `api/webhooks.py:25` | Protegido por secret, OK. Pero sin rate limiting. |

### 🟡 Alto: IDOR potencial en endpoints sin `ensure_same_clinic`

Algunos endpoints filtran por `clinic_id` del usuario, pero otros dependen solo del RBAC sin verificar que el recurso pertenece a la clínica del usuario:

- `api/consultations.py` — verificar que todas las rutas usan `clinic_scoped()`
- `api/prescriptions.py` — verificar que las recetas se filtran por `clinic_id`
- `api/documents.py` — verificar aislamiento de documentos entre clínicas

**Recomendación:** Auditar todos los endpoints que aceptan IDs de recursos y verificar que usan `ensure_same_clinic()` o `clinic_scoped()`.

### 🟡 Alto: `/api/docs` y `/api/redoc` expuestos en producción ✅ RESUELTO (P2-2)

**Archivo:** `backend/app/main.py:646-663`
**Severidad:** Alto → Resuelto

**Estado anterior:** Los endpoints de documentación OpenAPI estaban siempre activos. Un atacante podía ver toda la API, incluyendo endpoints internos, schemas de datos y lógica de negocio.

**Solución implementada:** Las URLs de documentación se condicionan al environment:
- `ENV == "production"` → `openapi_url=None`, `docs_url=None`, `redoc_url=None` (endpoints deshabilitados, devuelven 404).
- `ENV != "production"` (default `"development"`) → URLs activas para debugging local.
- Se activa seteando `ENV=production` en el `.env`.

**Archivos modificados:** `backend/app/core/config.py` (añadido `ENV`), `backend/app/main.py` (condicionamiento de URLs).

### 🟡 Alto: Login sin rate limiting ✅ RESUELTO (P2-1)

**Archivo:** `api/auth.py:163-186`
**Severidad:** Alto → Resuelto

**Estado anterior:** El login no tenía rate limiting. Solo el signup lo tenía. Un atacante podía hacer brute force contra las credenciales.

**Solución implementada:** Rate limiting por IP en ambos endpoints de login (`/login` y `/login-temporary`):
- Máximo 10 intentos fallidos por hora por IP.
- Bloqueo con 429 Too Many Requests tras superar el límite.
- Almacenado en RedisStore (P2-9) — compartido entre réplicas con fallback a memoria.
- Logging de intentos sospechosos a partir del intento 8/10.
- Solo los intentos fallidos se cuentan; los exitosos no afectan el contador.
- Ventana de 1 hora con auto-reset.

**Archivos modificados:** `backend/app/api/auth.py` (funciones `_login_rate_limit()`, `_record_login_failure()`, integración en ambos endpoints).

### 🟢 Medio: Password reset token en DB sin hash

**Archivo:** `api/auth.py:257-262`
**Severidad:** Medio

El reset token se guarda en texto plano en la DB (`user.password_reset_token = reset_token`). Si la DB se filtra, todos los tokens activos son comprometidos.

**Recomendación:** Almacenar hash del token (como se hace con passwords) y comparar hashes.

### 🟢 Medio: Impersonation sin audit log explícito

**Archivo:** `api/impersonation.py`
**Severidad:** Medio

La impersonation existe pero verificar que cada sesión de impersonation queda registrada en el audit log con quién impersonó a quién y cuándo.

---

## 3. BUGS FUNCIONALES Y ENLACES ROTOS

### Frontend — Rutas y componentes

| Ruta | Archivo | Problema | Severidad |
|------|---------|----------|-----------|
| `/dashboard` | `frontend/app/dashboard/page.tsx` | Ruta existe pero `/auth/me` redirige por rol (`home_for()`). `/dashboard` puede ser un dead end si el usuario no debería estar ahí. | Bajo |
| `/admin/login` | `frontend/app/admin/login/page.tsx` | Login duplicado — ya existe `/login` que redirige por rol. Esta ruta puede ser un remanente. | Bajo |
| `/doctor/login` | `frontend/app/doctor/login/page.tsx` | Igual que arriba — login duplicado. | Bajo |
| `/it/login` | `frontend/app/it/login/page.tsx` | Login duplicado para IT admin. | Bajo |
| `/superadmin/login` | `frontend/app/superadmin/login/page.tsx` | Login duplicado para superadmin. | Bajo |
| `/change-password` | `frontend/app/change-password/page.tsx` | Verificar que funciona con el flujo de password reset del backend. | Medio |
| `/waiting-room` | `frontend/app/waiting-room/page.tsx` | Requiere add-on `waiting_room`. Verificar que el frontend maneja el 402 gracefully. | Medio |

### Backend — Endpoints y lógica

| Endpoint | Archivo | Problema | Severidad |
|----------|---------|----------|-----------|
| `POST /auth/register-medical-professional` | `api/auth.py:306` | `TODO: Validate registration_token` en línea ~321. El token de registro no se valida. Cualquier admin puede crear profesionales sin token. | Alto |
| `POST /billing/invoices/generate/{month}` | `api/billing.py:403` | ✅ RESUELTO (P1-3) — Scheduler automático cada 10 min + endpoint manual `POST /admin/billing/run`. | Medio → Resuelto |
| `GET /public/c/{slug}` | `api/signup.py:110` | `c.plan.is_free and False` — la condición `and False` hace que nunca se evalúe. Las clínicas Free SÍ aparecen. ¿Es intencional? | Bajo |
| Email templates | `services/email.py:123-124` | ✅ RESUELTO (P1-6) — Las líneas 125 y 132 faltaban el prefix `f` para interpolar `{self.from_name}`. | Alto → Resuelto |

### ✅ RESUELTO (P1-6): Bug en email templates

**Archivo:** `services/email.py`
**Severidad:** Alto → Resuelto

**Estado anterior:** Dos líneas usaban `{self.from_name}` dentro de strings concatenados con `+=` sin prefix `f`:
- Línea 125: `send_temporary_password_email()` — `{self.from_name}` se enviaba como texto literal.
- Línea 132: `send_password_reset_email()` — mismo problema.

**Solución:** Se añadió el prefix `f` a ambas líneas. Los 8 templates restantes ya usaban f-strings correctamente.

---

## 4. FLUJO END-TO-END: Crear Paciente → Cita → Consulta → Receta → Factura

### Paso 1: Crear paciente
- **Estado:** ✓ Funcional
- **Archivo:** Backend tiene modelo `Patient` con encriptación. Frontend tiene `/admin/patients` y `/doctor/patients`.
- **Nota:** Los pacientes se crean con `clinic_id` del usuario actual.

### Paso 2: Dar cita
- **Estado:** ✓ Funcional
- **Archivo:** `api/consultations.py` y `api/agenda.py`
- **Nota:** Las consultas tienen estados: `CONFIRMED`, `IN_PROGRESS`, `COMPLETED`, `CANCELLED`, `NO_SHOW`.

### Paso 3: Pasar consulta (historia clínica)
- **Estado:** ✓ Funcional
- **Archivo:** `api/doctor.py` y modelo `ClinicalRecord`
- **Nota:** Templates clínicos disponibles para acelerar la creación.

### Paso 4: Generar receta
- **Estado:** ✓ Funcional
- **Archivo:** `api/prescriptions.py` con modelos `Prescription` y `PrescriptionItem`
- **Nota:** Las recetas se vinculan a consultation y patient.

### Paso 5: Facturar al paciente
- **Estado:** ✓ El flujo existe en código; pagos externos desactivados en la beta salvo habilitación explícita.
- **Archivo:** `api/payments.py`, `services/gateway.py`
- **Nota:** 
  - **Stripe Payment Links:** el endpoint existe, pero el procesamiento de pagos externos está desactivado en la beta salvo habilitación explícita.
  - Email automático con el enlace de pago y botón estilizado.
  - Webhook existente marca `Payment.COMPLETED` y `Consultation.CONFIRMED` al pagar.
  - Las facturas al paciente (`PatientInvoice`) son funcionalidad base; `patient_invoicing` está retirado como add-on.

### Paso 6: Factura SaaS mensual
- **Estado:** ✓ Funcional (P1-2, P1-3)
- **Archivo:** `services/saas_billing.py` con `run_billing()`
- **Nota:** Scheduler automático cada 10 minutos (P1-3). Webhook Stripe SaaS con 5 handlers (P1-2). Genera invoices, registra números, cobra con Stripe, retries, y suspende si falla.

---

## 5. MULTI-TENANT AISLAMIENTO

### Verificación

| Aspecto | Estado | Notas |
|---------|--------|-------|
| `clinic_id` en modelos | ✓ | Todos los modelos principales tienen `clinic_id` |
| `TenantMiddleware` | ✓ | Filtra por header o JWT. Suspended clinics get 403. |
| `clinic_scoped()` helper | ✓ | Usa `model.clinic_id == user.clinic_id` |
| `ensure_same_clinic()` | ✓ | Retorna 404 (no 403) para no leak existence |
| Backfill tenancy | ✓ | `_backfill_tenancy()` asigna rows huérfanas a la primera clínica |
| Superadmin bypass | ✓ | `is_superuser` bypass tenant filtering |

### Hallazgo: Webhook de Postmark sin tenant check

**Archivo:** `api/webhooks.py:60-62`
**Severidad:** Bajo

El webhook busca `PatientInvoice` por ID sin verificar que pertenece a una clínica específica. Dado que es un webhook externo protegido por secret, el riesgo es bajo, pero un ID malicioso podría actualizar la factura de otra clínica si el attacker conoce el ID.

**Recomendación:** No es crítico para el webhook, pero documentar la limitación.

---

## 6. RESUMEN DE HALLAZGOS POR SEVERIDAD

| Severidad | Cantidad | Items clave |
|-----------|----------|-------------|
| Crítico | 1 | Endpoints sin protección de permisos |
| Alto | 1 | IDOR potencial |
| Medio | 3 | `is_medical_professional` bypass, password token sin hash, impersonation audit |
| Bajo | 3 | Login duplicados en frontend, `and False` en signup, webhook sin tenant check |

**Nota:** Los hallazgos "Login sin rate limiting" (Alto), "OpenAPI expuesto" (Alto), "email templates rotos" (Alto) y "run_billing sin cron" (Medio) se han resuelto con P2-1, P2-2, P1-6 y P1-3. La cantidad de hallazgos altos activos baja de 4 a 1 (IDOR potencial). P2-9 (RedisStore) ha resuelto la limitación de datos en memoria para rate limiting, tokens RGPD e idempotencia de webhooks. P2-10 ha completado el catálogo de add-ons con routers dedicados para `calendar_sync` y `fhir_export` con gating a nivel de router. P2-11 añade Cloudflare Turnstile invisible al signup. P2-23 ha mejorado el audit log con filtros avanzados. P2-24 añade validación obligatoria de consentimiento activo antes de crear historia clínica. P2-25 permite trial individual de add-ons durante 14 días. P2-26 valida datos fiscales antes de upgrade a plan de pago. P2-27 añade status page pública con transparencia operativa. P2-28 añade páginas legales públicas y registro DPO (Art. 30 RGPD).
