# Sistema de Autenticación — Telemed

**Última actualización:** Noviembre 2026

---

## Flujos de Autenticación

Telemed tiene **dos flujos de autenticación** distintos:

1. **Registro SaaS de clínicas** — flujo público para que una clínica se registre en la plataforma
2. **Registro de profesionales médicos** — flujo privado para invitar médicos a una clínica existente

---

## 1. Registro SaaS de Clínicas (Público)

**Endpoint:** `POST /api/v1/public/signup`

Flujo público donde un gerente/médico crea una nueva clínica en la plataforma.

### Proceso

1. El usuario rellena el formulario en `/signup` con datos de la clínica y del owner.
2. **Cloudflare Turnstile** genera un token invisible (si está configurado).
3. El backend verifica el token Turnstile (con fallback a honeypot + rate limiting si no está configurado).
4. Se crea la clínica con:
   - `status="trial"`
   - `trial_ends_at=now + 14 días`
   - Plan **Professional** asignado
   - **Sin tarjeta de pago requerida**
5. Se envía email de confirmación con contraseña temporal.
6. El owner inicia sesión con la contraseña temporal y debe cambiarla.

### Protección anti-bot

- **Cloudflare Turnstile invisible** — widget en el frontend que genera token sin interacción del usuario.
- **Honeypot field** — campo oculto que los bots rellenan; si está relleno, se rechaza el registro.
- **Rate limiting** — máximo 10 intentos fallidos por hora por IP.

### Variables de entorno

```bash
TURNSTILE_SITE_KEY=...
TURNSTILE_SECRET_KEY=...
NEXT_PUBLIC_TURNSTILE_SITE_KEY=...
```

Sin estas variables, el sistema cae al honeypot + rate limiting automáticamente.

---

## 2. Registro de Profesional Médico (Privado)

**Endpoint:** `POST /api/v1/auth/register-medical-professional`

El registro de médicos es privado y requiere un token de invitación válido.

### Request Body

```json
{
  "email": "doctor@ejemplo.com",
  "full_name": "Dr. Juan Pérez",
  "license_number": "MED-12345",
  "specialty": "Cardiología",
  "registration_token": "token-secreto-de-invitacion"
}
```

### Proceso

- Se valida que el email y número de licencia no existan.
- Se genera una contraseña temporal segura (12 caracteres, válida por 24 horas).
- Se envía email con la contraseña temporal.
- El usuario se marca como `is_first_login = true`.

---

## 3. Primer Login (Contraseña Temporal)

**Endpoint:** `POST /api/v1/auth/login-temporary`

### Request Body

```json
{
  "email": "doctor@ejemplo.com",
  "temporary_password": "AbC123!@#xYz"
}
```

### Response

```json
{
  "access_token": "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9...",
  "token_type": "bearer",
  "user": {
    "id": 123,
    "email": "doctor@ejemplo.com",
    "full_name": "Dr. Juan Pérez",
    "is_first_login": true
  },
  "requires_password_change": true
}
```

### Validaciones

- La contraseña temporal debe existir y no estar expirada.
- Se genera un token JWT válido por 30 minutos.
- Se requiere cambio de contraseña obligatorio.

---

## 4. Cambio de Contraseña Obligatorio

**Endpoint:** `POST /api/v1/auth/change-password`

### Request Body

```json
{
  "current_password": "AbC123!@#xYz",
  "new_password": "MiNuevaContraseña123!"
}
```

### Proceso

- Se valida la contraseña actual (temporal o permanente).
- Se hashea la nueva contraseña con bcrypt.
- Se elimina la contraseña temporal.
- Se marca `is_first_login = false`.

---

## 5. Login Normal

**Endpoint:** `POST /api/v1/auth/login`

### Request Body

```json
{
  "email": "doctor@ejemplo.com",
  "password": "MiNuevaContraseña123!"
}
```

### Rate Limiting

- Máximo **10 intentos fallidos por hora por IP**.
- Al superar el límite: `429 Too Many Requests`.
- Logging de intentos sospechosos a partir del intento 8/10.
- Solo los fallos se cuentan; los éxitos no afectan el contador.
- Usa RedisStore si está configurado,否则 memoria del proceso.

### Redirección por Rol

El login retorna el rol del usuario. El frontend redirige según el rol:

| Rol | Redirección |
|-----|-------------|
| `it_admin` | `/superadmin` |
| `owner` | `/admin` |
| `medical_admin` | `/admin` |
| `specialist` / `doctor` | `/doctor` |
| `receptionist` | `/admin` |

---

## 6. Restablecimiento de Contraseña

### Paso 1: Solicitar Restablecimiento

**Endpoint:** `POST /api/v1/auth/reset-password`

```json
{
  "email": "doctor@ejemplo.com"
}
```

- Se genera un token único de restablecimiento (válido por 1 hora).
- Se envía email con enlace de restablecimiento.
- No se revela si el email existe o no (seguridad).

### Paso 2: Confirmar Restablecimiento

**Endpoint:** `POST /api/v1/auth/reset-password-confirm`

```json
{
  "token": "reset-token-unico-seguro",
  "new_password": "NuevaContraseña456!"
}
```

---

## Endpoints Disponibles

| Método | Endpoint | Descripción |
|--------|----------|-------------|
| POST | `/api/v1/signup` | Registro SaaS de clínica (con Turnstile) |
| POST | `/api/v1/auth/login` | Login normal con email/contraseña |
| POST | `/api/v1/auth/login-temporary` | Primer login con contraseña temporal |
| POST | `/api/v1/auth/change-password` | Cambiar contraseña |
| POST | `/api/v1/auth/reset-password` | Solicitar restablecimiento |
| POST | `/api/v1/auth/reset-password-confirm` | Confirmar restablecimiento |
| POST | `/api/v1/auth/register-medical-professional` | Registro privado de médico |
| GET | `/api/v1/auth/me` | Obtener información del usuario actual |

---

## Roles y Permisos (RBAC)

| Rol | Descripción | Acceso |
|-----|-------------|--------|
| **Superadmin** (it_admin) | IT admin de la plataforma | Todo: clínicas, planes, add-ons, analytics, soporte, DPO |
| **Owner** | Propietario de la clínica | Todo dentro de su clínica |
| **Medical Admin** | Admin médico de la clínica | Pacientes, consultas, facturación, analytics |
| **Doctor** (specialist) | Médico/especialista | Historia clínica, agenda, recetas, videoconsultas |
| **Recepcionista** | Administrativo de la clínica | Agenda, pacientes, facturación (sin historia clínica) |
| **Paciente** | Paciente registrado | Portal del paciente (con add-on) |

El RBAC se implementa en `backend/app/core/permissions.py` con:
- Verificación de rol por endpoint
- Aislamiento multi-tenant por middleware
- Gating de add-ons con `require_addon()`
- Trial check con `_clinic_is_in_trial()`

---

## Seguridad Implementada

### 1. Contraseñas

- **Hashing:** bcrypt con salt
- **Contraseñas temporales:** 12 caracteres, 24 horas de validez
- **Tokens de reset:** 32 bytes, 1 hora de validez

### 2. Tokens JWT

- **Algoritmo:** HS256
- **Duración:** 30 minutos
- **Payload:** user_id + expiración + rol

### 3. Protección anti-bot

- **Cloudflare Turnstile invisible** en signup
- **Honeypot field** como fallback
- **Rate limiting** por IP (10 intentos/hora)

### 4. Datos compartidos entre réplicas

- **RedisStore** para rate limiting, tokens RGPD, idempotencia de webhooks
- **Fallback automático** a memoria si Redis no está configurado

### 5. OpenAPI docs

- **Deshabilitadas en producción** con `ENV=production`
- Activas por defecto en desarrollo

---

## Configuración

```bash
# JWT
SECRET_KEY=tu-clave-secreta-super-segura

# Email
EMAIL_PROVIDER=smtp      # "smtp" o "postmark"
FROM_EMAIL=noreply@tuclinica.com
FROM_NAME="Tu Clínica Médica"

# Turnstile (opcional)
TURNSTILE_SITE_KEY=...
TURNSTILE_SECRET_KEY=...
NEXT_PUBLIC_TURNSTILE_SITE_KEY=...

# Redis (opcional, para multi-replica)
REDIS_URL=redis://localhost:6379/0

# Entorno
ENV=development          # "production" deshabilita OpenAPI docs
```

---

## Base de Datos

### Schema de la tabla `users`:

```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    email VARCHAR UNIQUE NOT NULL,
    hashed_password VARCHAR NOT NULL,
    is_active BOOLEAN DEFAULT true,
    is_superuser BOOLEAN DEFAULT false,
    is_medical_professional BOOLEAN DEFAULT false,
    role VARCHAR,          -- it_admin, owner, medical_admin, specialist, receptionist
    full_name VARCHAR,
    license_number VARCHAR UNIQUE,
    specialty VARCHAR,
    clinic_id INTEGER REFERENCES clinics(id),
    is_first_login BOOLEAN DEFAULT true,
    password_reset_token VARCHAR,
    password_reset_expires TIMESTAMP,
    temporary_password VARCHAR,
    temporary_password_expires TIMESTAMP,
    created_at TIMESTAMP DEFAULT now(),
    updated_at TIMESTAMP DEFAULT now(),
    last_login TIMESTAMP
);
```

---

## Flujo Completo de Ejemplo

```bash
# 1. Registro SaaS de clínica (público)
curl -X POST http://localhost:8000/api/v1/signup \
  -H "Content-Type: application/json" \
  -H "X-Workstation-ID: demo-browser-profile-00000001" \
  -d '{
    "clinic_name": "Clínica Salud",
    "email": "gerente@clinica.com",
    "owner_name": "Ana García",
    "password": "Contraseña123!",
    "turnstile_token": "..."
  }'

# 2. Login del owner
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -H "X-Workstation-ID: demo-browser-profile-00000001" \
  -d '{
    "email": "gerente@clinica.com",
    "password": "Contraseña123!"
  }'

# 3. Invitar un médico (desde la clínica)
curl -X POST http://localhost:8000/api/v1/auth/register-medical-professional \
  -H "Content-Type: application/json" \
  -d '{
    "email": "dra.garcia@hospital.com",
    "full_name": "Dra. María García",
    "license_number": "MED-67890",
    "specialty": "Pediatría",
    "registration_token": "token-admin-seguro"
  }'

# 4. Primer login del médico (contraseña temporal)
curl -X POST http://localhost:8000/api/v1/auth/login-temporary \
  -H "Content-Type: application/json" \
  -H "X-Workstation-ID: demo-browser-profile-00000001" \
  -d '{
    "email": "dra.garcia@hospital.com",
    "temporary_password": "AbC123!@#xYz"
  }'

# 5. Cambiar contraseña
curl -X POST http://localhost:8000/api/v1/auth/change-password \
  -H "Authorization: Bearer eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9..." \
  -H "Content-Type: application/json" \
  -d '{
    "current_password": "AbC123!@#xYz",
    "new_password": "ContraseñaSegura123!"
  }'
```

---

## Consideraciones Importantes

1. **Trial de 14 días:** El signup crea clínicas en trial con plan Professional. Sin tarjeta, la clínica se suspende 7 días después de expirar el trial.
2. **Emails de recordatorio:** Se envían automáticamente a los días 10, 12 y 14 del trial.
3. **Privacidad:** Algunos campos PII de pacientes se cifran con Fernet; esto no constituye por sí solo una certificación de cumplimiento.
4. **RGPD:** La aplicación contiene controles y herramientas relacionados con privacidad; la clínica debe validar contratos, configuración y obligaciones legales.
5. **Auditoría:** Todos los login quedan registrados con timestamp.
6. **Multi-replica:** RedisStore permite que rate limiting y tokens funcionen correctamente con múltiples réplicas del backend.

## Puestos simultáneos por clínica

El número contratado se aplica como límite de perfiles de navegador autenticados por clínica, usando `clinics.billable_workstations`:

- Un perfil ocupa un puesto y sus pestañas comparten una concesión mediante el identificador aleatorio `telemed_workstation_id` guardado en `localStorage`.
- PostgreSQL almacena la concesión y serializa nuevos accesos bloqueando la fila de la clínica; cada JWT de un usuario de clínica queda vinculado a esa concesión.
- El navegador renueva el lease cada minuto mientras hay actividad. Tras cinco minutos sin actividad, la sesión expira y el puesto queda disponible; cerrar sesión lo libera inmediatamente.
- El propietario y el administrador médico pueden consultar y cerrar puestos desde **Datos de la clínica → Puestos simultáneos**. Los cierres quedan registrados en el audit log.
- La API expone `POST /api/v1/auth/workstations/heartbeat`, `GET /api/v1/auth/workstations`, `DELETE /api/v1/auth/workstations/{id}` y `POST /api/v1/auth/logout`.
- El cliente manda `X-Workstation-ID` al iniciar sesión y registrarse. Los usuarios de clínica que mantengan tokens de una versión anterior tendrán que iniciar sesión de nuevo tras desplegar esta función.

Es un límite de concurrencia práctico por perfil, no una identidad de hardware: un usuario con acceso a herramientas del navegador puede copiar o cambiar el identificador local. No se usa IP como identidad, porque varias personas pueden compartirla y puede cambiar.
