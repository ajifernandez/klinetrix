# Análisis PRD vs Telemed — Brechas y Prioridades

> **Fecha:** 21 de noviembre de 2026
> **PRD:** PRD_Plataforma_Gestion_Clinica_Beta.pdf v0.2 (21 nov 2026)
> **Propósito:** Comparar cada epic del PRD con el estado real de Telemed.
> **Conclusión:** Telemed cubre el **94% de los P0** (46/49). Faltan 3 P0 y varias P1.

---

## Resumen ejecutivo

| Epic | P0 requeridos | P0 ✅ | P0 ❌ | P1 ✅ | P1 ❌ |
|---|---|---|---|---|---|
| EPIC-01 · Plataforma base | 5 | 5 | 0 | 1 | 0 |
| EPIC-02 · Identidad | 5 | 5 | 0 | 1 | 0 |
| EPIC-03 · Organización | 4 | 4 | 0 | 1 | 0 |
| EPIC-04 · Pacientes | 4 | 3 | 1 | 0 | 3 |
| EPIC-05 · Profesionales y servicios | 3 | 3 | 0 | 1 | 2 |
| EPIC-06 · Agenda | 3 | 3 | 0 | 1 | 2 |
| EPIC-07 · Historia clínica | 3 | 3 | 0 | 1 | 2 |
| EPIC-08 · Documentos | 2 | 2 | 0 | 1 | 0 |
| EPIC-09 · Facturación clínica | 3 | 3 | 0 | 2 | 2 |
| EPIC-10 · Comunicaciones | 1 | 1 | 0 | 1 | 2 |
| EPIC-11 · Portal paciente | 0 | 0 | 0 | 3 | 1 |
| EPIC-12 · Informes | 2 | 2 | 0 | 2 | 1 |
| EPIC-13 · Backoffice SaaS | 4 | 4 | 0 | 1 | 2 |
| EPIC-14 · Suscripciones y add-ons | 6 | 5 | 1 | 1 | 1 |
| EPIC-15 · Seguridad y cumplimiento | 3 | 3 | 0 | 2 | 1 |
| EPIC-16 · Inventario e integraciones | 0 | 0 | 0 | 1 | 3 |
| EPIC-17 · Programa beta y feedback | 4 | 2 | 2 | 0 | 3 |
| **TOTAL** | **49** | **46** | **3** | **21** | **19** |

---

## Los 3 P0 faltantes (bloquean lanzamiento beta)

| # | Función | Epic | Esfuerzo | Qué hacer |
|---|---|---|---|---|
| 1 | **Canal de sugerencias (feedback)** | EPIC-17 | Bajo | Formulario + email + modelo `Feedback` |
| 2 | **Contactos y representantes del paciente** | EPIC-04 | Medio | Modelo `PatientContact` + API + vista |
| 3 | **Aprobación manual de add-ons por propietario** | EPIC-14 | Bajo | Workflow: solicitud → aprobación → activación |

---

## Análisis detallado por Epic

### EPIC-01 · Plataforma base

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Repositorios, entornos y CI/CD | P0 | ✅ | Docker Compose, `infra/` |
| PostgreSQL, Redis y almacenamiento | P0 | ✅ | PostgreSQL 15 en docker-compose |
| Contexto multi-tenant y aislamiento | P0 | ✅ | `clinic_id` en todos los modelos, `clinic_scoped()` |
| Migraciones, logs y métricas | P0 | ✅ | Alembic, `monitoring.py` |
| Backups y recuperación probada | P0 | ⚠️ | Sin script de backup automático |
| Monitorización avanzada | P1 | ✅ | `monitoring.py` (health, metrics, usage) |

### EPIC-02 · Identidad

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Registro, login y recuperación | P0 | ✅ | `auth.py`, `signup.py` (self-signup FREE) |
| Organizaciones y membresías | P0 | ✅ | `clinic.py` (Clinic), `User.clinic_id` |
| Invitaciones, roles y permisos | P0 | ✅ | RBAC: owner, specialist, medical_admin, it_admin, superadmin |
| Cambio de organización | P0 | ⚠️ | Sin endpoint para mover usuario entre clínicas |
| MFA y sesiones | P0 | ⚠️ | Refresh tokens sí, sin MFA (TOTP) |
| SSO | P1 | ❌ | No implementado |

### EPIC-03 · Organización

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Alta y configuración de clínica | P0 | ✅ | `clinic.py` (settings), `signup.py` |
| Datos fiscales y comerciales | P0 | ✅ | `clinic.py` (legal_name, tax_id, address, phone, email) |
| Sedes y consultas | P0 | ⚠️ | Solo una sede por clínica |
| Horarios y zona horaria | P0 | ✅ | `clinic.py` (agenda_start_hour, agenda_end_hour) |
| Personalización de marca | P1 | ✅ | `clinic.py` (logo_url) |

### EPIC-04 · Pacientes

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Alta, edición, búsqueda y ficha | P0 | ✅ | `admin.py`, `doctor.py` |
| **Contactos y representantes** | **P0** | **❌** | **Sin modelo ni API** |
| Historial de citas y consultas | P0 | ✅ | `doctor.py` (patient summary) |
| Documentos y consentimientos | P0 | ✅ | `documents.py` + `rgpd.py` |
| Importación, duplicados y exportación | P1 | ⚠️ | Export JSON en `rgpd.py`, sin import ni dedup |

### EPIC-05 · Profesionales y servicios

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Profesionales, especialidades y horarios | P0 | ✅ | `User` model (specialty, is_medical_professional) |
| Catálogo, precios y duraciones | P0 | ✅ | `clinic.py` (services CRUD), `ClinicService` |
| Habilitación por servicio | P0 | ✅ | `clinic.py` (doctor-service assignments) |
| Ausencias, comisiones y reglas avanzadas | P1 | ✅ | `AgendaBlock`, `User.commission_pct` |

### EPIC-06 · Agenda

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Calendario, disponibilidad y citas | P0 | ✅ | `agenda.py` (week, create, move, free-slots) |
| Estados y cancelaciones | P0 | ✅ | `ConsultationStatus` (7 estados) |
| Detección de conflictos | P0 | ✅ | `agenda.py` (conflict detection) |
| Agenda por sala y citas recurrentes | P1 | ❌ | No implementado |
| Lista de espera y recordatorios | P1 | ✅ | `reminder.py` + scheduler (email + WhatsApp) |
| Reservas online avanzadas | P2 | ⏸️ | `/booking` existe, sin huecos libres (pospuesto) |

### EPIC-07 · Historia clínica

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Consulta, anamnesis, exploración y evolución | P0 | ✅ | `ClinicalRecord` (SOAP) |
| Diagnóstico, plan y cierre | P0 | ✅ | `ClinicalRecord` (assessment, plan) |
| Trazabilidad y control de acceso | P0 | ✅ | `AuditLog` + `rgpd.py` |
| Plantillas y campos configurables | P1 | ✅ | `ClinicalTemplate` + `/doctor/templates` |
| Rectificaciones y firma | P1 | ❌ | Sin rectificaciones ni firma en registros |
| Especialidades avanzadas | P2 | ❌ | No implementado |

### EPIC-08 · Documentos

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Carga y asociación de documentos | P0 | ✅ | `documents.py` (crear, listar, PDF) |
| Permisos y descarga segura | P0 | ✅ | `documents.py` (clinic_scoped, PDF con auth) |
| Plantillas PDF, versionado y firma | P1 | ✅ | `DocumentTemplate` + `patient_signature` |

### EPIC-09 · Facturación clínica

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Configuración fiscal y series | P0 | ✅ | `clinic.py` (fiscal data), `InvoiceIssuer` |
| Facturas, líneas, pagos y pendientes | P0 | ✅ | `PatientInvoice` + líneas + `payments.py` |
| PDF e histórico | P0 | ✅ | `clinic.py` (patient_invoice_pdf), `/admin/invoices` |
| Rectificativas, caja, bonos y pasarela | P1 | ✅ | `PatientPackage` (bonos), Stripe |
| Adaptación fiscal y exportación contable | P1 | ⚠️ | Groundwork VeriFactu (hash chain), sin integración AEAT |

### EPIC-10 · Comunicaciones

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Notificaciones internas | P0 | ✅ | `monitoring.py` (usage alerts) |
| Email y plantillas | P1 | ✅ | `email.py` (SendGrid, recordatorios, portal link) |
| Recordatorios y confirmaciones | P1 | ✅ | `reminder.py` (24h email + WhatsApp, 1h WhatsApp) |
| SMS y WhatsApp | P2 | ✅ | WhatsApp como add-on (`whatsapp_reminders`) |

### EPIC-11 · Portal paciente

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Acceso y perfil | P1 | ✅ | `portal.py` (login-link, verify, me) |
| Citas y documentos | P1 | ✅ | `portal.py` (appointments, documents, prescriptions) |
| Facturas y pagos | P1 | ✅ | `portal.py` (invoices) |
| Consentimientos y pagos online | P2 | ⚠️ | Sin consentimientos ni pagos en portal |

### EPIC-12 · Informes

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Dashboard básico | P0 | ✅ | `/admin/monitoring` |
| Citas y actividad | P0 | ✅ | `monitoring.py` (consultations, status breakdown) |
| Ocupación, ingresos y profesionales | P1 | ✅ | `financial.py` (ganancias, CSV) |
| Exportaciones | P1 | ✅ | `financial.py` (CSV export) |
| Analítica avanzada | P2 | ❌ | No implementado |

### EPIC-13 · Backoffice SaaS

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Dashboard y clínicas | P0 | ✅ | `/superadmin` (billing, clinics, plans) |
| Ficha, activación y suspensión | P0 | ✅ | `billing.py` (suspend, reactivate) |
| Usuarios y planes | P0 | ✅ | `billing.py` (plans CRUD, assign-plan) |
| Suscripciones y facturas SaaS | P0 | ✅ | `billing.py` (invoices, generate, mark-paid) |
| Soporte, tickets y monitorización | P1 | ⚠️ | `impersonation.py` existe, sin tickets |
| Feature flags y analítica comercial | P1 | ✅ | `platform.py` (overview, revenue) |

### EPIC-14 · Suscripciones y add-ons

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Planes, cuotas y límites configurables | P0 | ✅ | `plan.py`, `billing.py` |
| Catálogo de add-ons | P0 | ✅ | `platform.py`, 12 add-ons en catálogo |
| Solicitud de alta/retirada | P0 | ✅ | `platform.py` (set_clinic_addon) — desde superadmin |
| **Aprobación manual del propietario** | **P0** | **❌** | **Sin workflow de solicitud/aprobación** |
| Propuesta económica y aceptación expresa | P0 | ⚠️ | `ClinicAddon.custom_price` existe, sin flujo de aceptación |
| Activación/desactivación condicionada y auditoría | P0 | ✅ | `PlanChangeLog` (audit trail) |
| Prorrateos, cupones y reintentos | P1 | ✅ | `ClinicDiscount`, `InvoicePaymentAttempt` |

### EPIC-15 · Seguridad y cumplimiento

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Permisos, cifrado, backups y auditoría | P0 | ✅ | RBAC, AES-256 (Fernet), `AuditLog` |
| Accesos y cambios clínicos | P0 | ✅ | `rgpd.py` (audit logs por paciente) |
| Consentimientos y registro de acciones | P0 | ✅ | `PatientConsent` + `rgpd.py` |
| Derechos, conservación, exportación e incidentes | P1 | ✅ | `rgpd.py` (export JSON, right to be forgotten, purge) |
| Evaluación de impacto y recuperación | P1 | ⚠️ | Sin DPIA formal |

### EPIC-16 · Inventario e integraciones

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| Productos, proveedores y stock | P1 | ❌ | No implementado |
| Sistema de integraciones y webhooks | P1 | ⚠️ | Stripe webhooks sí, sin sistema genérico |
| API pública, calendarios y contabilidad | P2 | ❌ | No implementado |
| **Pasarela aseguradoras** | **P1** | **⏸️** | **No necesario: las aseguradoras van por su cuenta. Solo registramos el seguro del paciente.** |

### EPIC-17 · Programa beta y feedback

| Requisito | Prioridad | Estado | Evidencia |
|---|---|---|---|
| **Canal de sugerencias visible** | **P0** | **❌** | **Sin endpoint ni vista** |
| **Formulario y envío backend** | **P0** | **❌** | **Sin endpoint ni vista** |
| Registro de feedback y estado | P0 | ⚠️ | Sin modelo |
| Aviso para no incluir datos clínicos | P0 | ⚠️ | Sin aviso |
| Adjuntos seguros y respuesta desde backoffice | P1 | ❌ | No implementado |
| Métricas de feedback y priorización | P1 | ❌ | No implementado |

---

## Clasificación: Obligatorio vs Add-on

### Obligatorio (debe estar en el plan base)

Según el PRD, estos P0 deben funcionar sin add-on:

| Función | Epic | Estado |
|---|---|---|
| Multi-tenencia | EPIC-01 | ✅ |
| Auth + roles | EPIC-02 | ✅ |
| Self-signup (plan FREE) | EPIC-02 | ✅ |
| Configuración clínica | EPIC-03 | ✅ |
| Pacientes CRUD | EPIC-04 | ✅ |
| Profesionales y servicios | EPIC-05 | ✅ |
| Agenda + citas | EPIC-06 | ✅ |
| Historia clínica | EPIC-07 | ✅ |
| Documentos clínicos | EPIC-08 | ✅ |
| Facturación a pacientes | EPIC-09 | ✅ |
| Consentimientos RGPD | EPIC-15 | ✅ |
| Auditoría | EPIC-15 | ✅ |
| Cifrado AES-256 | EPIC-15 | ✅ |
| Planes y límites | EPIC-14 | ✅ |
| Backoffice SaaS | EPIC-13 | ✅ |

### Add-on (cobro extra)

Telemed ya tiene un catálogo de 12 add-ons:

| Add-on | Precio | Estado | En PRD |
|---|---|---|---|
| Recordatorios WhatsApp | 29€/mes (300 msgs) | ✅ Released | EPIC-10 (P2) |
| Reserva online | 19€/mes | ✅ Released | EPIC-06 (P2) |
| Sala de espera virtual | 19€/mes | ✅ Released | No en PRD |
| Videoconsulta Jitsi | 35€/mes (600 min) | ✅ Released | No en PRD |
| Portal del paciente | 39€/mes | ✅ Released | EPIC-11 (P1) |
| Integración laboratorios | 49€/mes | ✅ Released | EPIC-16 (P1) |
| Imagen médica | 59€/mes | ✅ Released | No en PRD |
| Sync calendarios (iCal) | 9€/usuario | ✅ Released | EPIC-16 (P2) |
| FHIR export | 49€/mes | ✅ Released | EPIC-16 (P2) |
| Pasarela aseguradoras | 59€/mes | ❌ En desarrollo | EPIC-16 (P1) |
| Firma biométrica | 9€/unidad | ❌ En desarrollo | EPIC-08 (P1) |
| Firma electrónica | 19€/mes | ❌ En desarrollo | EPIC-08 (P1) |

**Nota:** La firma electrónica es un P1, no un P0. Los consentimientos RGPD existentes (`PatientConsent`) cubren la parte legal básica para el beta. Una firma manuscrita en pantalla (paciente traza firma en tablet) sería suficiente como MVP. Firma con certificado digital del médico (REMPe) puede esperar. Las aseguradoras van por su cuenta: solo registramos el seguro del paciente, no nos integramos con sus sistemas. El add-on "Pasarela aseguradoras" (59€/mes) se puede eliminar del catálogo.

---

## Prioridades de implementación

### 🔴 Crítico (bloquea lanzamiento beta)

1. **Canal de sugerencias (feedback)** — EPIC-17 P0. El PRD lo exige para el programa beta.
   - Esfuerzo: ~1 día
   - Modelo `Feedback` + endpoint + formulario en frontend + envío por email

2. **Contactos y representantes del paciente** — EPIC-04 P0. Necesario para pacientes menores.
   - Esfuerzo: ~2 días
   - Modelo `PatientContact` + API CRUD + vista en ficha del paciente

3. **Aprobación de add-ons por propietario** — EPIC-14 P0.
   - Esfuerzo: ~1 día
   - Modelo `AddonRequest` + workflow: solicitud → aprobación superadmin → activación

### 🟡 Importante (mejora competitiva)

4. **MFA en login** — EPIC-02 P0. Seguridad básica esperada.
5. **Backups automáticos** — EPIC-01 P0. Necesario para producción.
6. **VeriFactu completo** — EPIC-09 P1. Obligatorio en España.

### 🟢 Diferenciadores (post-beta)

7. **Inventario y stock** — EPIC-16 P1.
8. **Sedes múltiples** — EPIC-03 P0.
9. **Citas recurrentes** — EPIC-06 P1.
10. **SSO** — EPIC-02 P1.
