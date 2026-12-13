# AUDITORÍA DE ROLES, PERMISOS Y QA FUNCIONAL

**Revisión documental:** 13 de diciembre de 2026

> Esta es una actualización focalizada de la matriz RBAC y de los hallazgos que se pudieron contrastar en código. Los puntos marcados para revisar no equivalen a vulnerabilidades confirmadas; no se ejecutó una auditoría de seguridad ni una batería de pruebas en esta revisión. Algunas rutas siguen componiéndose desde `backend/app/api/`, aunque sus handlers se han movido a `backend/app/features/`; consulta [`docs/FEATURE_BOUNDARIES.md`](../docs/FEATURE_BOUNDARIES.md) para ubicar el código actual.

---

## 1. MATRIZ DE ROLES VS PERMISOS

### Roles detectados en código

| Rol | Archivo definición | Descripción |
|-----|-------------------|-------------|
| `owner` | `core/permissions.py` | Propietario de clínica — todos los permisos |
| `it_admin` | `core/permissions.py` | Entrada de permisos heredada; no forma parte de los roles que puede asignar la API estándar de membresías de clínica |
| `medical_admin` | `core/permissions.py` | Admin médico de la clínica |
| `administration` | `core/permissions.py` | Administrativo/recepción con billing |
| `reception` | `core/permissions.py` | Recepción básica |
| `specialist` | `core/permissions.py` | Médico especialista |
| `admin` | `core/permissions.py` (alias) | Alias legacy de `medical_admin` |
| `is_superuser` | `models/user.py` (flag) | Atributo de plataforma; bypass global de permisos. No es un rol de membresía clínica |

### Matriz de permisos (18 permisos definidos en `ALL_PERMS`)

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
| earnings.own | ✓ | | | | | ✓ |

`earnings.own` se asigna a `owner` y `specialist`. `admin` es un alias heredado de `medical_admin`; `it_admin` se conserva en `ROLE_PERMS`, pero no es un rol permitido en la API estándar de gestión de membresías.

### Revisión pendiente: alcance de `is_medical_professional`

**Archivo:** `core/permissions.py:60-62`
**Severidad:** Medio

```python
if user.is_medical_professional:
    perms |= ROLE_PERMS["specialist"]
```

El flag añade los permisos de `specialist` independientemente del rol de membresía. La API de gestión de personal restringe el cambio del flag a owner, medical_admin o superuser; hay que conservar pruebas que verifiquen esa restricción y decidir si conceder permisos clínicos a otros roles es una regla intencional.

**Recomendación:** Documentar este comportamiento y considerar si es intencional. El flag concede acceso a la historia clínica independientemente del rol.

---

## 2. BRECHAS DE SEGURIDAD DETECTADAS

### Puntos de autorización observados (no todos son brechas)

Varios endpoints API no usan `require_perm()` ni `require_addon()`:

| Endpoint | Archivo | Problema |
|----------|---------|----------|
| `GET /api/v1/auth/me` | `backend/app/api/auth.py` | Cualquier usuario autenticado accede para recuperar su propio contexto y permisos; no se considera por sí solo un hallazgo. |
| `GET /api/v1/billing/my-plan` | `backend/app/api/billing.py:597` | Cualquier usuario autenticado con clínica puede consultar plan y consumo; actualmente no exige `subscription.view`. Confirmar si todos los roles de clínica deben ver estos datos comerciales. |
| `POST /api/v1/public/signup` | `backend/app/api/signup.py` | Público intencionalmente; incluye honeypot, rate limit y verificación Turnstile según configuración. |
| `GET /api/v1/public/c/{slug}` | `api/signup.py:177` | Público por diseño — publica identidad, servicios, precios y equipo de la clínica; revisar que cada dato sea deliberadamente público. El antiguo condicional `and False` ya no aparece. |
| Webhook Postmark | `backend/app/api/webhooks.py` | La revisión previa lo describía como protegido por secret; en esta actualización no se revalidó la firma, el scope por clínica ni el rate limiting. |

### Pendiente de revalidación: aislamiento por clínica

Algunos endpoints filtran por `clinic_id` del usuario, pero otros dependen solo del RBAC sin verificar que el recurso pertenece a la clínica del usuario:

- `api/consultations.py` — verificar que todas las rutas usan `clinic_scoped()`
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

### ✅ Resuelto: hash del token de restablecimiento de contraseña

**Archivo:** `api/auth.py:257-262`
**Estado:** Resuelto en el código actual

El token se almacena como SHA-256 (`hash_reset_token`) y se compara con el hash recibido. El endpoint de solicitud también limita peticiones por IP y por email con RedisStore.

**Referencia:** `backend/app/api/auth.py` (`hash_reset_token`, `/reset-password`).

### ✅ Resuelto: registro del inicio de impersonation

**Archivo:** `api/impersonation.py`
**Estado:** Hay registro explícito del inicio; no se afirma cobertura exhaustiva de todas las acciones posteriores.

`POST /impersonate` registra `START_IMPERSONATION` con actor, usuario objetivo, clínica, IP y motivo; `support_access` también crea una sesión revocable. La revisión de retención y de todos los eventos de cierre/uso permanece fuera de este contraste.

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
| `POST /auth/register-medical-professional` | `api/auth.py:326` | `TODO: Validate registration_token`; el endpoint no valida el token. El alta requiere owner, medical_admin o superuser, pero sigue pendiente decidir si se debe exigir el token. | Alto |
| `POST /billing/invoices/generate/{month}` | `api/billing.py:403` | ✅ RESUELTO (P1-3) — Scheduler automático cada 10 min + endpoint manual `POST /admin/billing/run`. | Medio → Resuelto |
| `GET /public/c/{slug}` | `api/signup.py:177` | Endpoint público por diseño; el código actual devuelve servicios, precios, equipo y datos de contacto. Confirmar con cada clínica qué campos quiere publicar. | Revisión |
| Email templates | `services/email.py:123-124` | ✅ RESUELTO (P1-6) — Las líneas 125 y 132 faltaban el prefix `f` para interpolar `{self.from_name}`. | Alto → Resuelto |

### ✅ RESUELTO (P1-6): Bug en email templates

**Archivo:** `services/email.py`
**Severidad:** Alto → Resuelto

**Estado anterior:** Dos líneas usaban `{self.from_name}` dentro de strings concatenados con `+=` sin prefix `f`:
- Línea 125: `send_temporary_password_email()` — `{self.from_name}` se enviaba como texto literal.
- Línea 132: `send_password_reset_email()` — mismo problema.

**Solución:** Se añadió el prefix `f` a ambas líneas. Los 8 templates restantes ya usaban f-strings correctamente.

---

## 4. FLUJO END-TO-END: Crear Paciente → Cita → Consulta → Factura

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

### Paso 4: Facturar al paciente
- **Estado:** ✓ El flujo existe en código; `PAYMENTS_ENABLED` controla el cobro (el valor por defecto es `1`). Verificar que la beta lo establece a `0` antes de ofrecer pagos externos.
- **Archivo:** `api/payments.py`, `services/gateway.py`
- **Nota:** 
  - **Stripe Payment Links:** el endpoint existe; comprobar `PAYMENTS_ENABLED` en el entorno de despliegue (el valor por defecto del código es `1`).
  - Email automático con el enlace de pago y botón estilizado.
  - Webhook existente marca `Payment.COMPLETED` y `Consultation.CONFIRMED` al pagar.
  - Las facturas al paciente (`PatientInvoice`) son funcionalidad base; `patient_invoicing` está retirado como add-on.

### Paso 5: Factura SaaS mensual
- **Estado:** ✓ Funcional (P1-2, P1-3)
- **Archivo:** `services/saas_billing.py` con `run_billing()`
- **Nota:** Scheduler automático cada 10 minutos (P1-3). Webhook Stripe SaaS con 5 handlers (P1-2). Genera invoices, registra números, cobra con Stripe, retries, y suspende si falla.

---

## 5. MULTI-TENANT AISLAMIENTO

### Estado documental; no es una verificación exhaustiva de aislamiento

| Aspecto | Estado | Notas |
|---------|--------|-------|
| Contexto de clínica | Presente | La identidad resuelve la membresía activa y el tenant desde el contexto autenticado; no confiar en un `clinic_id` enviado por el cliente. |
| Middleware y dependencias | Presente | `TenantMiddleware` y dependencias de identidad comparten el contexto; la cobertura de cada ruta requiere pruebas específicas. |
| `clinic_scoped()` / `ensure_same_clinic()` | Helpers disponibles | La existencia de los helpers no demuestra que todos los endpoints los utilicen correctamente. |
| Modelos y datos históricos | Revisar por modelo | No afirmar que todas las tablas/modelos tienen `clinic_id`; hay ownership compartido y migraciones históricas. |
| Acceso de superadmin/soporte | Contextual | `is_superuser` es privilegio de plataforma; soporte puede operar mediante una sesión de acceso limitada a una clínica. |

### Pendiente de revalidación: webhook de Postmark y alcance por clínica

**Archivo:** `api/webhooks.py:60-62`
**Severidad:** Bajo

El informe anterior observó una búsqueda de `PatientInvoice` por ID en un webhook protegido por secret. No se volvió a trazar aquí la validación de firma, el vínculo de la factura con la clínica ni los efectos del evento; tratarlo como una hipótesis de revisión, no como una vulnerabilidad confirmada.

**Recomendación:** Revalidar autorización y firma del webhook y añadir una prueba de aislamiento entre clínicas si el evento modifica registros clínicos.

---

## 6. RESUMEN DE HALLAZGOS POR SEVERIDAD

| Estado | Hallazgos identificados en esta revisión |
|--------|-----------------------------------------|
| Confirmado / decidir política | `/billing/my-plan` es accesible para cualquier miembro autenticado con clínica; confirmar si debe exigir `subscription.view`. |
| Pendiente de revalidación | Aislamiento por clínica en consultas/documentos, publicación de `/public/c/{slug}` y validación de firma/alcance del webhook Postmark. |
| Resuelto en código actual | Token de reset almacenado como hash; registro `START_IMPERSONATION`; permisos `earnings.own` para `specialist`; condicional `and False` retirado. |
| Sigue abierto en código | `register_token` todavía no se valida en `/register-medical-professional`; el alta sigue restringida a owner, medical_admin o superuser. |

**Nota de alcance:** la tabla registra solo hechos contrastados en esta actualización documental. No es un recuento de vulnerabilidades de toda la aplicación ni sustituye una auditoría endpoint por endpoint; los cambios de módulos y rutas recientes también requieren mantener actualizadas las referencias de archivo.
