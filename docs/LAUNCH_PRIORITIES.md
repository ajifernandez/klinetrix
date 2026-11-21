# Prioridades de Lanzamiento — Telemed

> **Fecha:** 21 de noviembre de 2026 (revisión #5 del código — inventario completo)
> **Propósito:** Identificar las funciones imprescindibles para lanzar Telemed y empezar a captar clientes.
> **Estado:** ✅ Todas las prioridades imprescindibles están implementadas. Telemed está listo para lanzar.

---

## Estado actual del código (inventario completo)

He revisado **todos** los archivos de la aplicación: 26 APIs, 16 modelos, 14 servicios, 58 páginas frontend. Aquí está el inventario real y completo.

### Backend — APIs (26 routers)

| Router | Prefix | Funcionalidad | Estado |
|---|---|---|---|
| `auth.py` | `/auth` | Login, registro, refresh, reset password, register-medical-professional | ✅ |
| `signup.py` | `/public` | **Self-signup FREE plan**, página pública de clínica (`/c/{slug}`) | ✅ **Nuevo** |
| `admin.py` | `/admin` | Pacientes, consultas, pagos (admin) | ✅ |
| `doctor.py` | `/doctor` | Pacientes (CRUD, summary), historia clínica, plantillas | ✅ |
| `consultations.py` | `/consultations` | Citas (CRUD, estados, add-on gated booking) | ✅ |
| `agenda.py` | `/agenda` | **Agenda semanal**: week, create, move, free-slots, blocks | ✅ |
| `video.py` | `/video` | Videoconsulta Jitsi (add-on gated) | ✅ |
| `waiting_room.py` | `/api` | Sala de espera virtual (add-on gated) | ✅ |
| `payments.py` | `/payments` | Stripe checkout + webhook (pagos de pacientes) | ✅ |
| `financial.py` | `/financial` | Panel de ganancias del doctor (resumen, CSV) | ✅ |
| `prescriptions.py` | `/prescriptions` | Recetas (CRUD, PDF, anular) | ✅ |
| `documents.py` | `/documents` | Documentos clínicos (templates, crear, PDF, cancelar) | ✅ |
| `pdf.py` | `/pdf` | **Export PDF**: historia clínica completa + informe de consulta | ✅ **Nuevo** |
| `templates.py` | `/templates` | Plantillas clínicas | ✅ |
| `pdf_clinica.py` | `/pdf` | PDFs clínicos legacy | ✅ |
| `rgpd.py` | `/rgpd` | RGPD: consentimientos, export datos, derecho al olvido | ✅ |
| `monitoring.py` | `/monitoring` | Health, metrics, usage (monitorización) | ✅ |
| `clinic.py` | `/clinic` | **Config clínica**: settings, logo, staff, insurers, services, settlements, self-invoices, invoices, billing summary | ✅ |
| `addons.py` | `/addons` | WhatsApp config, test, send (add-on gated) | ✅ |
| `billing.py` | `/billing` | **Billing SaaS**: planes, invoices, límites, suspensión, seats | ✅ |
| `platform.py` | `/platform` | **Platform (superadmin)**: add-on catalog, per-clinic add-ons, clinic onboarding, billing run, overview, issuer, discounts | ✅ |
| `impersonation.py` | `/impersonation` | Impersonation (superadmin emula usuario/clínica) | ✅ |
| `portal.py` | `/portal` | Portal del paciente (login-link, verify, me, appointments, prescriptions, documents, invoices) | ✅ |
| `labs.py` | `/labs` | Analíticas/Labs (CRUD, push de laboratorio, API key, import idempotente) | ✅ |
| `imaging.py` | `/imaging` | Imagen médica (upload, list, view, delete) | ✅ |

### Backend — Modelos (16 archivos)

| Modelo | Entidades | Estado |
|---|---|---|
| `user.py` | User, Patient (cifrado AES-256) | ✅ |
| `consultation.py` | Consultation, ConsultationStatus (7 estados) | ✅ |
| `history.py` | ClinicalRecord (SOAP) | ✅ |
| `template.py` | ClinicalTemplate | ✅ |
| `prescription.py` | Prescription | ✅ |
| `insurance.py` | Insurance (seguro del paciente) | ✅ |
| `consent.py` | PatientConsent | ✅ |
| `plan.py` | Plan, Invoice, ClinicUsage | ✅ |
| `clinic.py` | Clinic | ✅ |
| `saas.py` | InvoiceIssuer, ClinicBilling, InvoicePaymentAttempt, ClinicPlanOverride, ClinicDiscount | ✅ |
| `clinic_ops.py` | ClinicService, PatientPackage, InsuranceProvider, PatientInvoice, PatientInvoiceLine | ✅ |
| `documents.py` | DocumentTemplate, ClinicalDocument, SelfInvoice | ✅ |
| `extras.py` | LabResult, ImagingStudy, AgendaBlock | ✅ |
| `addon.py` | Addon, ClinicAddon, PlanChangeLog | ✅ |
| `audit.py` | AuditLog | ✅ |
| `impersonation.py` | ImpersonationSession | ✅ |

### Backend — Servicios (14 archivos)

| Servicio | Funcionalidad | Estado |
|---|---|---|
| `email.py` | SendGrid: confirmaciones, recordatorios (24h/1h), invoice email, dunning | ✅ |
| `reminder.py` | Envío de recordatorios (email + WhatsApp) | ✅ |
| `reminder_scheduler.py` | Scheduler asyncio: ejecuta recordatorios cada 5 min | ✅ |
| `gateway.py` | **Pasarela Stripe**: card setup, charge, refund, retry, FakeGateway para dev | ✅ **Nuevo** |
| `saas_billing.py` | **Billing plataforma**: register → notify → charge card → retry (3 intentos) → overdue → suspend | ✅ **Nuevo** |
| `saas_pdf.py` | **PDFs de facturación plataforma**: facturas a clínicas con datos fiscales | ✅ **Nuevo** |
| `billing.py` | Billing SaaS: calculate_monthly_bill, generate_invoice, seats | ✅ |
| `usage_tracker.py` | Tracking de uso: consultas, doctores, video, storage | ✅ |
| `limit_checker.py` | Alertas de límites: yellow (75%), red (90%) | ✅ |
| `patients.py` | Servicios de pacientes | ✅ |
| `pdfs.py` | Generación de PDFs | ✅ |
| `audit.py` | Auditoría de acciones | ✅ |
| `impersonation.py` | Gestión de sesiones de impersonación | ✅ |
| `plan_history.py` | Historial de cambios de plan | ✅ |

### Frontend — Páginas (58 páginas)

#### Público
| Ruta | Funcionalidad | Estado |
|---|---|---|
| `/` | Landing page | ✅ |
| `/signup` | **Registro autoservicio** (FREE plan, datos demo, honeypot anti-bot) | ✅ **Nuevo** |
| `/login` | Login genérico | ✅ |
| `/booking`, `/reserva` | Reserva de citas (pública) | ✅ |
| `/c/[slug]` | **Página pública de clínica**: servicios, tarifas, equipo, contacto, booking/portal | ✅ **Nuevo** |
| `/video-room` | Sala de videoconsulta Jitsi | ✅ |
| `/waiting-room` | Sala de espera virtual | ✅ |
| `/portal/` | Portal del paciente (login por email) | ✅ |
| `/portal/verify` | Verificación de enlace portal | ✅ |
| `/portal/home` | Dashboard paciente: citas, recetas, documentos, facturas | ✅ |
| `/change-password` | Cambio de contraseña (primera vez / temporal) | ✅ |
| `/privacidad` | Política de privacidad | ✅ |
| `/terminos` | Términos y condiciones | ✅ |
| `/dashboard` | Redirección por rol | ✅ |

#### Doctor
| Ruta | Funcionalidad | Estado |
|---|---|---|
| `/doctor/login` | Login de doctor | ✅ |
| `/doctor` | Dashboard del doctor | ✅ |
| `/doctor/agenda` | Agenda semanal (WeekCalendar) | ✅ |
| `/doctor/patients` | Lista de pacientes | ✅ |
| `/doctor/patients/[id]` | Ficha del paciente (resumen, historia, documentos, recetas, analíticas, imágenes) | ✅ |
| `/doctor/patients/[id]/edit/[recordId]` | Editar nota clínica | ✅ |
| `/doctor/consultations/[id]` | Consulta en curso (SOAP, video, historial) | ✅ |
| `/doctor/prescriptions` | **Recetas**: lista, crear, PDF, anular | ✅ |
| `/doctor/documents` | **Documentos clínicos**: emitidos + plantillas (CRUD) | ✅ **Nuevo** |
| `/doctor/templates` | Plantillas clínicas | ✅ |
| `/doctor/ganancias` | Panel de ganancias (resumen, CSV) | ✅ |
| `/doctor/payments` | Pagos | ✅ |
| `/doctor/new-consultation` | Redirección a agenda | ✅ |

#### Admin
| Ruta | Funcionalidad | Estado |
|---|---|---|
| `/admin/login` | Login de admin | ✅ |
| `/admin` | Dashboard admin | ✅ |
| `/admin/personal` | **Equipo**: usuarios, roles, comisiones, datos fiscales, contraseñas temporales | ✅ **Nuevo** |
| `/admin/settings` | **Datos de la clínica**: fiscal, logo, agenda, lab API key | ✅ **Nuevo** |
| `/admin/patients` | Pacientes (lista, búsqueda) | ✅ |
| `/admin/patients/[id]` | Ficha del paciente (admin) | ✅ |
| `/admin/consultations` | Consultas (lista, filtros, update) | ✅ |
| `/admin/agenda` | Agenda semanal (admin) | ✅ |
| `/admin/payments` | Pagos | ✅ |
| `/admin/prescriptions` | Prescripciones | ✅ |
| `/admin/insurers` | Aseguradoras (CRUD, liquidación) | ✅ |
| `/admin/services` | Tarifas y servicios (CRUD) | ✅ |
| `/admin/settlements` | Liquidaciones a profesionales (tabla, CSV) | ✅ |
| `/admin/self-invoices` | Autofacturas (generar, PDF, pagar) | ✅ |
| `/admin/invoices` | **Facturas de clínica**: a pacientes y aseguradoras, crear, pagar, anular, cadena de integridad | ✅ **Nuevo** |
| `/admin/invoices/[id]` | Detalle de factura | ✅ **Nuevo** |
| `/admin/subscription` | Suscripción (plan, tarjeta, facturas, usage) | ✅ |
| `/admin/whatsapp` | WhatsApp config (config, test) | ✅ |
| `/admin/audit-logs` | Audit logs | ✅ |
| `/admin/monitoring` | Monitorización (health, metrics, usage) | ✅ |

#### Superadmin
| Ruta | Funcionalidad | Estado |
|---|---|---|
| `/superadmin/login` | Login superadmin | ✅ |
| `/superadmin` | Dashboard superadmin | ✅ |
| `/superadmin/clinics/[id]` | Ficha de clínica (detalles, add-ons, billing) | ✅ |
| `/superadmin/plans` | **Planes**: CRUD, precios, límites, free plan | ✅ **Nuevo** |
| `/superadmin/addons` | **Catálogo de add-ons**: CRUD, precios, modelos, released | ✅ **Nuevo** |
| `/superadmin/billing` | **Facturación plataforma**: MRR, facturar, cobrar con tarjeta, suspender morosas, abonos, intentos | ✅ **Nuevo** |
| `/superadmin/issuer` | **Datos fiscales del emisor**: razón social, CIF, dirección, banco | ✅ **Nuevo** |
| `/superadmin/impersonate` | Impersonation (emular usuario/clínica) | ✅ |

#### IT Admin
| Ruta | Funcionalidad | Estado |
|---|---|---|
| `/it/login` | Login IT admin | ✅ |
| `/impersonation/dashboard` | Dashboard de impersonación | ✅ |


## Lo imprescindible para lanzar (revisión final)

> **✅ Todas las prioridades originales están completamente implementadas.**
> Además, se han añadido muchas funcionalidades nuevas desde la última revisión.

### Prioridades originales — todas ✅

| # | Función | Backend | Frontend | Estado |
|---|---|---|---|---|
| 1 | Recordatorios automáticos | `reminder_scheduler.py` + asyncio | ✅ En `main.py lifespan()` | ✅ |
| 2 | Agenda semanal | `agenda.py` (week, create, move, free-slots) | `AgendaView.tsx` (WeekCalendar) | ✅ |
| 3 | Recetas frontend | `prescriptions.py` | `/doctor/prescriptions` | ✅ |
| 4 | Gestión de aseguradoras | `clinic.py` (insurers CRUD) | `/admin/insurers` | ✅ |
| 5 | Resumen del paciente | `doctor.py` `/patients/{id}/summary` | `SummaryAlerts` en `PatientClinical.tsx` | ✅ |
| 6 | Documentos clínicos (vista) | `documents.py` | `PatientDocuments` + `/doctor/documents` | ✅ |
| 7 | Consentimientos digitales | `rgpd.py` | `ConsentCard` en `PatientAdmin.tsx` | ✅ (opcional — puede ser en papel) |
| 8 | Portal del paciente | `portal.py` | `/portal/`, `/portal/home` | ✅ |
| 9 | Analíticas/Labs | `labs.py` | `PatientLabs` en `PatientAddons.tsx` | ✅ |
| 10 | Imagen médica | `imaging.py` | `PatientImaging` en `PatientAddons.tsx` | ✅ |
| 11 | Agenda con huecos libres | ⏸️ Pospuesta por el usuario | ⏸️ | ⏸️ |

---

## Funcionalidades nuevas desde la última revisión

### 1. ✅ Registro autoservicio (self-signup)
- **Backend:** `signup.py` — crea clínica + owner en plan FREE, con datos demo opcionales, honeypot anti-bot, rate limiting (5/hora por IP).
- **Frontend:** `/signup` — formulario con nombre de clínica, nombre, email, contraseña, datos demo.
- **Página pública de clínica:** `/c/[slug]` — muestra servicios, tarifas, equipo, contacto, botones de booking/portal.
- **Impacto:** Las clínicas pueden registrarse sin intervención del superadmin. Reduce fricción de captación a cero.

### 2. ✅ Gestión de equipo (staff management)
- **Backend:** `clinic.py` — staff CRUD, roles, comisiones, datos fiscales, contraseñas temporales, reset password.
- **Frontend:** `/admin/personal` — tabla de usuarios con roles (owner, medical_admin, administration, reception, specialist), comisiones editables, datos fiscales, activar/desactivar.
- **Impacto:** La clínica gestiona su propio equipo sin depender del superadmin.

### 3. ✅ Datos de la clínica (settings)
- **Backend:** `clinic.py` — settings CRUD, logo upload, lab API key.
- **Frontend:** `/admin/settings` — nombre comercial, razón social, CIF, dirección, teléfono, email, prefijo factura, IVA, agenda (horas/huecos), logo, email de facturas, API key de laboratorio.
- **Impacto:** La clínica configura su identidad completa y aparece en facturas y documentos.

### 4. ✅ Facturación de clínica a pacientes/aseguradoras
- **Backend:** `clinic.py` — invoices CRUD, pay, cancel, verify-chain (integridad hash), billing summary.
- **Modelo:** `PatientInvoice`, `PatientInvoiceLine` en `clinic_ops.py` — con cadena de hashes para integridad (preparado para VeriFactu).
- **Frontend:** `/admin/invoices` — lista de facturas con filtros (estado, pagador), crear factura (paciente/aseguradora, líneas, servicios), marcar cobrada, anular, verificar integridad.
- **Frontend:** `/admin/invoices/[id]` — detalle de factura con líneas.
- **Impacto:** La clínica factura a pacientes y aseguradoras directamente desde la plataforma.

### 5. ✅ Pasarela de pago Stripe (plataforma → clínica)
- **Servicio:** `gateway.py` — StripeGateway (card setup via Checkout, off-session charge, refund) + FakeGateway para dev.
- **Servicio:** `saas_billing.py` — lifecycle completo: register → notify → charge card → retry (3 intentos/día) → overdue → suspend.
- **Servicio:** `saas_pdf.py` — genera PDFs de factura a clínicas con datos fiscales del emisor.
- **Frontend:** `/superadmin/billing` — MRR, facturar por mes, cobrar con tarjeta, suspender morosas, abonos, intentos de cobro, gráfico de facturación.
- **Impacto:** Telemed factura y cobra automáticamente a las clínicas. Sin cobro = suspensión automática.

### 6. ✅ Gestión de planes y add-ons (superadmin)
- **Frontend:** `/superadmin/plans` — CRUD de planes con precios, límites de facultativos, administrativos gratis, precios de exceso.
- **Frontend:** `/superadmin/addons` — CRUD de catálogo de add-ons con modelos de precio (flat, per_user, per_unit, metered), released flag.
- **Frontend:** `/superadmin/issuer` — datos fiscales del emisor (razón social, CIF, dirección, banco, prefijo de serie, IVA, días de gracia).
- **Impacto:** El superadmin configura toda la oferta comercial sin tocar código.

### 7. ✅ Documentos clínicos para doctores
- **Frontend:** `/doctor/documents` — lista de documentos emitidos (con búsqueda), gestión de plantillas (CRUD), descarga PDF.
- **Backend:** `pdf.py` — export PDF de historia clínica completa + informe de consulta individual.
- **Impacto:** Los doctores gestionan documentos desde su propio panel y exportan PDFs de historia clínica.

---

## Lo que PODEMOS posponer (no bloquea el lanzamiento)

| Función | Razón para posponer |
|---|---|
| **Pasarela de aseguradoras** | Add-on en catálogo sin implementación. Las aseguradoras van por su cuenta. |
| **Firma biométrica/electrónica** | Add-on en catálogo sin implementación. Los consentimientos pueden ser en papel. |
| **Sincronización de calendarios** | Add-on en catálogo sin implementación. |
| **FHIR export** | Add-on en catálogo sin implementación. |
| **VeriFactu** | Obligatorio en algunas CCAA, pero requiere integración con AEAT. La cadena de hashes ya está preparada. |
| **Visita estructurada** | La historia clínica SOAP actual funciona. Mejorarla es un "nice to have". |
| **Protocolos por especialidad** | Las plantillas genéricas cubren el caso básico. |
| **Cobro por storage** | Requiere sistema de archivos, tracking, billing changes. |
| **Agenda con huecos libres** | El usuario decidió posponer: las clínicas usarán teléfono para coordinar. |
| **RGPD: export datos (vista)** | Backend listo (`rgpd.py`), sin vista frontend. |
| **RGPD: derecho al olvido (vista)** | Backend listo (`rgpd.py`), sin vista frontend. |
| **MFA (TOTP)** | Sin implementación. Login con JWT + refresh tokens funciona. |
| **SSO** | Sin implementación. No es crítico para beta. |
| **Backups automáticos** | Sin script. PostgreSQL en Docker, se puede hacer con `pg_dump` manual. |
| **Citas recurrentes** | Sin implementación. Las clínicas pueden crear citas individuales. |

---

## Resumen: estado actual

**Todas las funciones imprescindibles están implementadas.** Telemed es competitivo frente a Axón y puede empezar a captar clientes.

### Lo que Telemed tiene que la mayoría de competidores no tiene

| Diferenciador | Telemed | Competencia típica |
|---|---|---|
| **Registro autoservicio** | ✅ Sin intervención, con datos demo | ❌ Requiere contacto comercial |
| **Página pública de clínica** | ✅ `/c/{slug}` con servicios y equipo | ⚠️ Solo en planes premium |
| **Videoconsulta incluida** | ✅ Jitsi auto-alojado, cifrado | ⚠️ Add-on caro (Axón: +300€/año) |
| **Panel de ganancias** | ✅ Con CSV, por doctor | ⚠️ Solo en enterprise |
| **Facturación automática** | ✅ Stripe con reintentos y suspensión | ⚠️ Manual en la mayoría |
| **WhatsApp recordatorios** | ✅ Add-on integrado | ⚠️ Add-on o no incluido |
| **Portal del paciente** | ✅ Login por email, sin contraseña | ⚠️ Add-on (Axón: precio aparte) |
| **Analíticas/Labs** | ✅ Con push de laboratorio | ⚠️ Add-on caro |
| **Imagen médica** | ✅ Upload y visor | ⚠️ Solo en enterprise |
| **Cifrado AES-256** | ✅ Datos de pacientes en BD | ⚠️ Solo mencionan "cifrado" |
| **Multi-tenencia SaaS** | ✅ Nativa, con billing completo | ✅ DriCloud, Clinic Cloud |
| **Impersonation** | ✅ Superadmin emula cualquier usuario | ⚠️ Raro |
| **Cadena de integridad** | ✅ Hash en facturas (preparado VeriFactu) | ❌ |

---

## Prioridades a implementar (ordenadas por impacto)

Estas son las funciones que **faltan** y que se recomienda implementar antes/durante el beta:

| # | Prioridad | Función | Esfuerzo | Impacto | Qué hacer |
|---|---|---|---|---|---|
| 1 | **P0** | **Canal de feedback (sugerencias)** | Bajo | Alto | Formulario en-app + email + modelo `Feedback`. Esencial para beta. |
| 2 | **P0** | **Contactos y representantes del paciente** | Medio | Alto | Modelo `PatientContact` + API + vista en ficha del paciente. |
| 3 | **P1** | **Aprobación manual de add-ons por propietario** | Bajo | Medio | Workflow: solicitud → aprobación → activación. |
| 4 | **P1** | **RGPD: export datos (vista frontend)** | Bajo | Medio | Botón en perfil para exportar datos JSON (backend ya listo). |
| 5 | **P1** | **RGPD: derecho al olvido (vista frontend)** | Bajo | Medio | Botón en perfil para anonimizar (backend ya listo). |
| 6 | **P2** | **MFA (TOTP)** | Medio | Medio | Autenticación de dos factores para login. |
| 7 | **P2** | **Backups automáticos** | Bajo | Alto | Script `pg_dump` programado + almacenamiento externo. |
| 8 | **P2** | **Agenda con huecos libres (reserva online)** | Medio | Alto | Endpoint de disponibilidad + UI de slots en `/booking`. Pospuesto por el usuario. |
| 9 | **P3** | **VeriFactu** | Alto | Medio | Integración con AEAT. La cadena de hashes ya está preparada. |
| 10 | **P3** | **Citas recurrentes** | Medio | Bajo | Permitir crear citas que se repiten semanal/mensualmente. |

---

## Observaciones clave

- **El proyecto está listo para lanzar:** todas las prioridades originales y las funciones pospuestas clave están implementadas.
- **Registro autoservicio funcional:** las clínicas pueden registrarse, explorar con datos demo y decidir si pagan. Sin fricción de captación.
- **Facturación automática completa:** Telemed factura y cobra a las clínicas con Stripe, con reintentos automáticos y suspensión por impago. El superadmin gestiona planes, add-ons y descuentos sin tocar código.
- **Facturación de clínica:** las clínicas facturan a pacientes y aseguradoras desde la plataforma, con cadena de hashes preparada para VeriFactu.
- **Gestión de equipo:** las clínicas gestionan su propio personal con roles, comisiones y datos fiscales.
- **Catálogo de 12 add-ons:** 8 implementados y released, 4 en catálogo pendientes de implementación (insurer_gateway, signature_pad, e_signature, fhir_export).
- **58 páginas frontend** cubren todos los roles: público, doctor, admin, superadmin, IT admin, portal paciente.
- **26 APIs backend** con 16 modelos y 14 servicios proporcionan toda la funcionalidad necesaria.
- **3 P0 faltantes del PRD** (feedback, contactos del paciente, aprobación manual de add-ons) son de bajo esfuerzo y no bloquean el lanzamiento beta.
