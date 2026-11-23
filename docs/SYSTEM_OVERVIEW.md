# Telemed — Descripción General del Sistema

**Última actualización:** Noviembre 2026 (40 tareas implementadas)

---

## Qué es Telemed

Telemed es una **plataforma SaaS multi-tenant** para gestión de clínicas y telemedicina. Permite a clínicas pequeñas y medianas gestionar pacientes, consultas, historia clínica, recetas, facturación y videoconsultas desde un único sistema en la nube.

El modelo de negocio es **suscripción mensual** con 3 planes (Starter, Professional, Business) y add-ons opcionales (WhatsApp, portal del paciente, laboratorios, imágenes médicas, etc.).

---

## 🏗️ Arquitectura

### Stack tecnológico

| Capa | Tecnología |
|------|-----------|
| **Frontend** | Next.js 14 (App Router) + TypeScript + Tailwind CSS |
| **Backend** | FastAPI + Python 3.11+ |
| **Base de datos** | PostgreSQL 15 con cifrado AES-256 (Fernet) en datos de pacientes |
| **Video** | Jitsi Meet auto-hospedado (Prosody + Jicofo + JVB) |
| **Pagos** | Stripe (SaaS + paciente→clínica) |
| **Email** | Postmark/SMTP con templates profesionales |
| **Cache** | Redis (opcional, para multi-replica) |
| **Infraestructura** | Docker Compose + Nginx (reverse proxy con TLS) |

### Modelo multi-tenant

Cada clínica es un **tenant aislado** con:
- Propio plan de suscripción (Starter/Professional/Business)
- Propio conjunto de usuarios (médicos, administrativos, pacientes)
- Propios datos clínicos, facturación y configuración
- Aislamiento garantizado por middleware de tenant en cada request

---

## 👥 Roles y Permisos

| Rol | Descripción | Acceso |
|-----|-------------|--------|
| **Superadmin** (it_admin) | IT admin de la plataforma | Todo: gestión de clínicas, planes, add-ons, analytics SaaS, soporte, DPO |
| **Owner** | Propietario de la clínica | Todo dentro de su clínica |
| **Medical Admin** | Admin médico de la clínica | Pacientes, consultas, facturación, analytics |
| **Doctor** (specialist) | Médico/especialista | Historia clínica, agenda, recetas, videoconsultas |
| **Recepcionista** | Administrativo de la clínica | Agenda, pacientes, facturación (sin historia clínica) |
| **Paciente** | Paciente registrado | Portal del paciente (con add-on) |

---

## 📁 Estructura del Backend

```
backend/app/
├── main.py                 # FastAPI app, lifespan, seed de datos
├── api/                    # Rutas API v1
│   ├── auth.py             # Login, registro, reset password, rate limiting
│   ├── signup.py           # Registro SaaS de clínicas (con Turnstile)
│   ├── admin.py            # Panel admin de clínica
│   ├── billing.py          # Facturación SaaS, my-plan, prorate
│   ├── clinic.py           # Configuración de clínica, tarjeta demo
│   ├── consultations.py    # CRUD de consultas
│   ├── doctor.py           # Historia clínica, recetas, video
│   ├── payments.py         # Pagos paciente→clínica, Payment Links
│   ├── video.py            # Salas Jitsi
│   ├── templates.py        # Plantillas clínicas
│   ├── pdf_clinica.py      # Generación de PDFs
│   ├── financial.py        # Analytics financiero, dashboard stats
│   ├── platform.py         # Superadmin: gestión de clínicas, analytics SaaS
│   ├── billing.py          # Superadmin: facturación
│   ├── plans.py            # Superadmin: gestión de planes
│   ├── addons.py           # Superadmin: gestión de add-ons
│   ├── rgpd.py             # RGPD: export ZIP, borrado, consentimiento, DPO
│   ├── monitoring.py       # Status page, health checks
│   ├── webhooks.py         # Webhook Stripe SaaS
│   ├── support.py          # Tickets de soporte
│   ├── calendar_sync.py    # iCal sync (con gating)
│   ├── fhir_export.py      # Export FHIR R4 (con gating)
│   ├── portal.py           # Portal del paciente (con gating)
│   ├── labs.py             # Laboratorios (con gating)
│   ├── imaging.py          # Imágenes médicas (con gating)
│   ├── whatsapp_bulk.py    # WhatsApp bulk (con gating)
│   ├── import_csv.py       # Importación CSV
│   └── api_v1.py           # Router principal con gating de add-ons
├── core/
│   ├── config.py           # Settings, variables de entorno
│   ├── security.py         # JWT, bcrypt, Fernet encryption
│   ├── database.py         # Sesión de base de datos
│   ├── permissions.py      # RBAC, gating de add-ons, trial check
│   └── tenant_middleware.py # Aislamiento multi-tenant
├── models/                 # SQLAlchemy ORM
│   ├── user.py             # Usuarios + pacientes (cifrados)
│   ├── clinic.py           # Clínicas, planes, add-ons
│   ├── consultation.py     # Consultas
│   ├── history.py          # Historia clínica
│   ├── prescription.py     # Recetas
│   ├── consent.py          # Consentimientos RGPD
│   ├── insurance.py        # Seguros
│   ├── saas.py             # Facturación SaaS
│   ├── addon.py            # Add-ons y uso
│   ├── plan.py             # Planes de suscripción
│   ├── audit.py            # Audit log
│   ├── extras.py           # Status incidents, DPO register, support tickets
│   └── clinic_ops.py       # Operaciones de clínica
├── services/
│   ├── email.py            # Envío de emails (con templates profesionales)
│   ├── email_templates.py  # 10 templates HTML profesionales
│   ├── gateway.py          # Stripe gateway + FakeGateway
│   ├── saas_billing.py     # Facturación SaaS
│   ├── billing.py          # Prorate, facturación clínica-paciente
│   ├── reminder_scheduler.py # Scheduler de recordatorios + billing auto
│   ├── redis_store.py      # Redis con fallback a memoria
│   ├── audit.py            # Audit log service
│   ├── pdfs.py             # Generación de PDFs
│   ├── records.py          # Historial clínico
│   ├── usage_tracker.py    # Tracking de uso por add-on
│   ├── commercial_seed.py  # Seed de datos comerciales para demo
│   └── demo_seed.py        # Seed de datos de prueba
└── schemas/                # Pydantic models
    ├── plan.py             # Planes, add-ons, usage
    ├── consultation.py     # Consultas, payment links
    ├── financial.py        # Dashboard stats
    └── ...
```

---

## 🌐 Estructura del Frontend

```
frontend/app/
├── page.tsx                # Landing page comercial (rediseñada)
├── contact/page.tsx        # Página de contacto
├── privacidad/page.tsx     # Política de privacidad (RGPD)
├── terminos/page.tsx       # Términos y condiciones
├── status/page.tsx         # Status page pública
├── login/page.tsx          # Login unificado
├── signup/page.tsx         # Registro SaaS (con Turnstile)
├── reserva/                # Reserva pública de citas
├── booking/                # Reserva alternativa
├── video-room/             # Sala de videoconsulta Jitsi
│
├── admin/                  # Panel de la clínica
│   ├── page.tsx            # Dashboard
│   ├── dashboard/page.tsx  # Analytics (5 métricas)
│   ├── patients/           # Gestión de pacientes
│   ├── consultations/      # Gestión de consultas
│   ├── settings/           # Configuración de clínica
│   ├── subscription/       # Plan y facturación (con prorate)
│   ├── pending-emails/     # Panel de emails pendientes (demo)
│   ├── audit-logs/         # Audit log con filtros
│   ├── support/            # Tickets de soporte
│   └── import/             # Importación CSV
│
├── doctor/                 # Panel del médico
│   ├── patients/           # Pacientes del doctor
│   ├── consultations/      # Consultas del doctor
│   ├── agenda/             # Agenda médica
│   ├── templates/          # Plantillas clínicas
│   └── payments/           # Pagos recibidos
│
├── superadmin/             # Panel IT admin (superadmin)
│   ├── page.tsx            # Dashboard SaaS
│   ├── analytics/page.tsx  # Analytics SaaS (MRR, churn, cohort, etc.)
│   ├── clinics/            # Gestión de clínicas
│   ├── clinics/[id]/page.tsx # Detalle de clínica (con datos fiscales, add-ons trial)
│   ├── billing/            # Facturación SaaS
│   ├── plans/              # Gestión de planes
│   ├── addons/             # Gestión de add-ons
│   ├── support/            # Gestión de tickets de soporte
│   ├── status/             # Gestión de status page
│   └── dpo-register/       # Registro DPO (Art. 30 RGPD)
│
└── components/
    ├── ui/                 # Componentes reutilizables (modo oscuro)
    └── superadmin/         # Componentes del superadmin
```

---

## 💳 Sistema de Facturación

### Facturación SaaS (clínica → plataforma)

- **3 planes:** Starter (29€), Professional (79€), Business (149€)
- **Trial de 14 días** con plan Professional sin tarjeta
- **Webhook Stripe** para eventos de pago (5 eventos)
- **Scheduler automático** para generar facturas mensuales
- **Self-service upgrade** con prorrateo automático
- **Datos fiscales obligatorios** antes de upgrade a plan de pago

### Facturación clínica-paciente

- **Stripe Payment Links** para pagos sin cuenta
- **Facturas PDF** con numeración correlativa
- **Webhook** para procesar pagos completados

### Add-ons

10+ add-ons disponibles con gating a nivel de router + endpoints:
- WhatsApp reminders, portal del paciente, laboratorios, imágenes médicas
- Calendar sync (iCal), FHIR export, online booking, firma biométrica, etc.
- **Trial individual de 14 días** por add-on (desde superadmin)
- **Add-ons gratuitos durante trial global** de la clínica

---

## 🔐 Seguridad

- **Cifrado AES-256** (Fernet) en nombre, email, teléfono de pacientes
- **bcrypt** para contraseñas
- **JWT** con expiración de 30 minutos
- **Rate limiting** por IP en login (10 intentos/hora)
- **Cloudflare Turnstile** en signup (protección anti-bot)
- **RBAC** con 6 roles y permisos granulares
- **Aislamiento multi-tenant** por middleware
- **Audit log** con filtros avanzados
- **OpenAPI docs** deshabilitadas en producción (`ENV=production`)
- **Redis** para datos compartidos entre réplicas (rate limiting, tokens, idempotencia)

---

## 🛡️ Cumplimiento RGPD

- **Export ZIP** de datos del paciente (Art. 20 — portabilidad)
- **Borrado en dos pasos** con token seguro (Art. 17 — derecho al olvido)
- **Consentimiento explícito** obligatorio antes de crear historia clínica
- **Registro DPO** (Art. 30 — registro de procesamiento de datos)
- **Páginas legales públicas:** /privacidad (9 secciones), /terminos (14 secciones)
- **Banner de cookies** con persistencia en localStorage
- **Cifrado de datos** en reposo y en tránsito

---

## 📹 Videoconsultas (Jitsi)

- Salas Jitsi auto-generadas por consulta
- Nombres de sala criptográficamente seguros
- Integración con frontend vía Jitsi External API
- Documentación detallada en [JITSI_INTEGRATION.md](./JITSI_INTEGRATION.md)

---

## 📧 Email

- **10 templates profesionales** con branding de la clínica
- **Postmark/SMTP** como provider
- **DevEmailService** para desarrollo (panel de emails pendientes)
- **Recordatorios de trial** automáticos (días 10, 12, 14)

---

## 📊 Status Page

- **Página pública** en `/status` con estado de 6 servicios
- **Panel de gestión** en `/superadmin/status` para crear/incidentar
- **Auto-refresh** cada 30 segundos
- **Indicador general** calculado automáticamente

---

## 🎫 Soporte

- **Sistema de tickets integrado** dentro de la app
- **Panel de clínicas** para crear/ver tickets
- **Panel de superadmin** para gestionar todos con filtros y stats

---

## 🗄️ Base de Datos

### Tablas principales

```
users              # Usuarios (médicos, admins, IT, pacientes)
patients           # Pacientes (datos cifrados AES-256)
clinics            # Clínicas (multi-tenant)
consultations      # Consultas/citas
clinical_records   # Historia clínica
prescriptions      # Recetas electrónicas
consents           # Consentimientos RGPD
invoices           # Facturas SaaS
clinic_addons      # Add-ons contratados por clínica
addon_usage        # Tracking de uso por add-on
audit_log          # Registro de auditoría
status_incidents   # Incidencias de status page
data_processing    # Registro DPO (Art. 30 RGPD)
support_tickets    # Tickets de soporte
```

---

## 🚀 Comandos de Desarrollo

```bash
make setup              # Generar .env y claves de cifrado
make multidebug         # Stack completo (db + backend debugger + frontend)
make debug              # Solo backend con debugpy
make debug-frontend     # Solo Next.js dev server
make unit-tests         # Ejecutar pytest
make lint               # flake8, black, isort
make deploy             # Iniciar todos los servicios Docker
make down               # Detener servicios
make logs               # Ver logs
```

---

## 📋 Variables de Entorno Clave

```bash
# Base de datos
DATABASE_URL=postgresql+asyncpg://user:pass@host/dbname

# Seguridad
SECRET_KEY=jwt_secret
ENCRYPTION_KEY=fernet_key
ENV=development          # "production" deshabilita OpenAPI docs

# Stripe
STRIPE_SECRET_KEY=sk_test_...
STRIPE_WEBHOOK_SECRET=whsec_...
NEXT_PUBLIC_STRIPE_PUBLISHABLE_KEY=pk_test_...

# Email
EMAIL_PROVIDER=smtp      # "smtp" o "postmark"
SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD
# o
POSTMARK_TOKEN=...

# Jitsi
JITSI_DOMAIN=meet.yourdomain.com

# Redis (opcional, para multi-replica)
REDIS_URL=redis://localhost:6379/0

# Cloudflare Turnstile
TURNSTILE_SITE_KEY=...
TURNSTILE_SECRET_KEY=...
NEXT_PUBLIC_TURNSTILE_SITE_KEY=...
```

---

## 📈 Estado Actual

**Veredicto:** ✅ Listo para demos comerciales (9/10)

**40 tareas implementadas:**
- P0-1 a P0-5: Demo comercial viable (landing, Stripe, seed, email, video)
- P1-1 a P1-6: Capacidad de cobrar (gating, webhook, scheduler, upgrade, trial, emails)
- P2-1 a P2-28: Producto maduro (seguridad, RGPD, analytics, modo oscuro, soporte, etc.)

**Documentación de auditoría:** Ver [`auditoria_producto/`](../auditoria_producto/) para el análisis detallado.
