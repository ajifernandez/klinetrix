# Prioridades de Lanzamiento — Telemed

> **Fecha:** 20 de noviembre de 2026 (actualizado tras revisión del código)
> **Propósito:** Identificar las funciones imprescindibles para lanzar Telemed y empezar a captar clientes.

---

## Estado actual del código (revisado)

He revisado a fondo toda la base de código de Telemed. Aquí está el inventario real:

### Lo que YA tenemos funcional

| Función | Backend | Frontend | Estado |
|---|---|---|---|
| **Auth + RBAC** | `auth.py` (JWT, roles) | `/login`, `/doctor/login`, `/admin/login`, `/it/login`, `/superadmin/login` | ✅ Completo |
| **Reserva de citas (pública)** | `consultations.py` (`/public/book`) | `/booking`, `/reserva` | ✅ Funciona |
| **Videoconsulta Jitsi** | `video.py`, sala auto-generada en booking | `/video-room` | ✅ Funciona |
| **Sala de espera virtual** | `waiting_room.py` (join, accept, queue) | `/waiting-room` | ✅ Funciona |
| **Historia clínica (SOAP)** | `doctor.py` (CRUD `ClinicalRecord`) | `/doctor/patients/[id]` (timeline, crear, editar) | ✅ Funciona |
| **Plantillas clínicas** | `templates.py` | `/doctor/templates` | ✅ Funciona |
| **Consulta en curso** | `consultations.py` | `/doctor/consultations/[id]` (notas SOAP, video, historial) | ✅ Funciona |
| **Agenda del doctor** | `doctor.py` (`/consultations`) | `/doctor/agenda` (lista de citas) | ⚠️ Básico — solo lista |
| **Pagos Stripe** | `payments.py` (checkout, webhook) | `/doctor/payments` | ✅ Funciona |
| **Panel de ganancias** | `financial.py` (resumen, CSV) | `/doctor/ganancias` | ✅ Funciona |
| **Recetas (backend)** | `prescriptions.py` (CRUD, PDF) | ❌ Sin vista en doctor | ⚠️ Solo backend + vista admin |
| **Prescripciones (admin)** | `prescriptions.py` (listar) | `/admin/prescriptions` | ✅ Vista de solo lectura |
| **PDFs clínicos** | `pdf_clinica.py` | ❌ Sin vista dedicada | ⚠️ Solo backend |
| **Admin: pacientes** | `admin.py` (lista, búsqueda) | `/admin/patients` | ✅ Funciona |
| **Admin: consultas** | `admin.py` (lista, filtros, update) | `/admin/consultations` | ✅ Funciona |
| **Admin: pagos** | `admin.py` | `/admin/payments` | ✅ Funciona |
| **Admin: prescripciones** | `prescriptions.py` | `/admin/prescriptions` | ✅ Vista de solo lectura |
| **Admin: audit logs** | `rgpd.py` (audit logs) | `/admin/audit-logs` | ✅ Funciona |
| **Admin: monitorización** | `monitoring.py` (métricas, uso) | `/admin/monitoring` | ✅ Funciona |
| **Multi-tenencia SaaS** | `billing.py`, `plan.py`, `clinic.py` | `/superadmin` | ✅ Funciona |
| **Billing completo** | `billing.py` (planes, invoices, límites, suspensión) | `/superadmin/clinics/[id]` | ✅ Completo |
| **Usage tracking** | `usage_tracker.py` (consultas, doctores, video) | — | ✅ Backend |
| **Limit checker** | `limit_checker.py` (alertas yellow/red) | — | ✅ Backend |
| **Impersonation (superadmin)** | `impersonation.py` (emular usuario/clínica) | `/superadmin/impersonate` | ✅ Completo |
| **RGPD: consentimientos** | `rgpd.py` (crear, revocar, listar) | ❌ Sin vista frontend | ⚠️ Solo backend |
| **RGPD: export datos** | `rgpd.py` (export JSON) | ❌ Sin vista frontend | ⚠️ Solo backend |
| **RGPD: derecho al olvido** | `rgpd.py` (anonimizar) | ❌ Sin vista frontend | ⚠️ Solo backend |
| **RGPD: audit logs** | `audit.py` + `rgpd.py` | `/admin/audit-logs` | ✅ Funciona |
| **Recordatorios (servicio)** | `reminder.py` (24h, 1h, WhatsApp) | ❌ Sin trigger automático | ⚠️ Solo servicio, sin scheduler |
| **Recordatorios email** | `email.py` (`send_reminder_24h`, `send_reminder_1h`) | ❌ Sin trigger automático | ⚠️ Solo método, sin scheduler |
| **Modelo Insurance** | `insurance.py` | ❌ Sin API ni vista | ❌ Solo modelo |
| **Modelo Consent** | `consent.py` | ❌ Sin vista frontend | ⚠️ API en `rgpd.py` |
| **WhatsApp reminders** | `whatsapp-reminder/` (app separada) | ❌ No integrado | ❌ App independiente |

---

## Cambios desde la última revisión

### Nuevas funcionalidades encontradas (no estaban en el inventario anterior):

1. **`/admin/prescriptions`** — Vista de solo lectura de prescripciones con búsqueda y modal de detalle. El admin puede ver todas las recetas pero no crearlas.
2. **`/admin/audit-logs`** — Vista completa de logs de auditoría RGPD con búsqueda por usuario, acción, recurso.
3. **`/admin/monitoring`** — Dashboard de monitorización con métricas del sistema (consultas hoy/semana, duración media, usuarios, clínicas activas, desglose por estado y especialidad).
4. **`/superadmin/impersonate`** — Panel completo de emulación de usuarios/clínicas para customer success. Incluye búsqueda, motivo de emulación, y redirección automática al dashboard correspondiente.
5. **`/admin/personal`** — Vista de perfil personal del admin.
6. **`/doctor/new-consultation`** — Vista para crear nueva consulta desde el panel del doctor.
7. **`/dashboard`** — Dashboard genérico.
8. **Billing completo** — Sistema completo de facturación SaaS con planes Starter/Professional/Enterprise, generación de invoices, check de límites, suspensión automática por impago, override de límites, tracking de uso mensual.
9. **RGPD completo (backend)** — API completa de RGPD: consentimientos (crear/revocar/listar), export de datos en JSON, derecho al olvido (anonimización), audit logs con purge.
10. **`reminder.py`** — Servicio de recordatorios ya existe con soporte para email 24h, WhatsApp 1h, y consulta de próximas consultas. Falta solo el scheduler.

---

## Lo imprescindible para lanzar (orden de prioridad, actualizado)

> **Nota:** El usuario decidió posponer la agenda con huecos libres (MVP por teléfono). Se reordena la lista.

### 1. 🚨 Recordatorios automáticos (email + WhatsApp)

**Por qué es imprescindible:** Sin recordatorios, el tasa de no-show es del 30-40%. Las clínicas necesitan esto para funcionar. Axón lo incluye; DriCloud lo incluye; Clinic Cloud lo incluye. Es una expectativa básica.

**Qué ya tenemos:**
- `reminder.py` con `send_reminder_24h()` y `send_reminder_1h()` — ya consulta la BD, envía email y WhatsApp.
- `email.py` con `send_reminder_24h()` — template de SendGrid listo.
- `_send_whatsapp_reminder()` en `reminder.py` — ya intenta enviar WhatsApp vía HTTP a `whatsapp-reminder`.

**Qué falta:**
- **Scheduler:** APScheduler o Celery beat que ejecute `send_reminder_24h()` cada hora y `send_reminder_1h()` cada 15 minutos.
- **Integración WhatsApp:** Conectar `whatsapp-reminder` como servicio accesible por HTTP (ya existe el código pero necesita el endpoint real).

**Archivos afectados:**
- Nuevo: `backend/app/services/reminder_scheduler.py` — scheduler con APScheduler (más simple que Celery para este caso).
- `backend/app/main.py` — iniciar el scheduler en `lifespan()`.
- `whatsapp-reminder/` — asegurar que el servicio escucha en el puerto correcto.

---

### 2. 🚨 Gestión de seguros del paciente

**Por qué es imprescindible:** La mayoría de pacientes tienen seguro médico privado (Adeslas, Sanitas, DKV, etc.). Las clínicas necesitan registrar el seguro del paciente para facturar correctamente. Axón lo incluye; DriCloud lo incluye.

**Qué ya tenemos:**
- `insurance.py` — Modelo completo con provider, policy_number, group_number, coverage_percentage, copay_amount, fechas de validez.

**Qué falta:**
- **Backend:** API CRUD para `Insurance` (crear, listar, editar, eliminar seguros de un paciente).
- **Frontend:** Vista en el perfil del paciente para gestionar seguros.

**Archivos afectados:**
- Nuevo: `backend/app/api/insurance.py` — endpoints CRUD para seguros
- `backend/app/api/api_v1.py` — registrar el nuevo router
- `frontend/app/doctor/patients/[id]/page.tsx` — añadir sección de seguros en la vista del paciente

---

### 3. 🚨 Resumen del paciente (dashboard)

**Por qué es imprescindible:** Es la primera pantalla que ve el doctor al abrir un paciente. Sin un resumen ejecutivo, el doctor pierde tiempo buscando información crítica (alergias, medicaciones, historial reciente). Axón lo tiene como pantalla principal.

**Qué ya tenemos:**
- `doctor.py` — Endpoints para listar pacientes, obtener historial, crear/editar registros clínicos.
- `/doctor/patients/[id]` — Vista con timeline de registros clínicos.

**Qué falta:**
- **Backend:** Endpoint que agregue datos del paciente: alergias, medicaciones actuales, últimas 5 visitas, seguros activos, recetas recientes.
- **Frontend:** Dashboard del paciente con secciones visuales: alertas de alergias (rojo), problemas activos, últimas visitas, medicaciones.

**Archivos afectados:**
- `backend/app/api/doctor.py` — nuevo endpoint `GET /patients/{id}/summary`
- `frontend/app/doctor/patients/[id]/page.tsx` — añadir sección de resumen en la parte superior

---

### 4. ⚠️ Recetas con vista frontend (para el doctor)

**Por qué es imprescindible:** Los doctores prescriben medicamentos en casi cada consulta. Tener el backend sin frontend significa que esta función no existe para el usuario. Es una función diaria.

**Qué ya tenemos:**
- `prescriptions.py` — API completa: crear receta con items, listar por paciente, obtener detalle, cancelar.
- `/admin/prescriptions` — Vista de solo lectura para el admin.
- Modelo `Prescription` + `PrescriptionItem` completo.

**Qué falta:**
- **Frontend (doctor):** Formulario para crear recetas desde la consulta o desde el perfil del paciente.
- **PDF:** Generación de PDF de receta (si no existe aún).

**Archivos afectados:**
- Nuevo: `frontend/app/doctor/prescriptions/new/page.tsx` — formulario de receta
- `frontend/app/doctor/consultations/[id]/page.tsx` — botón para crear receta desde la consulta
- `backend/app/api/prescriptions.py` — ya tiene todo lo necesario

---

### 5. ⚠️ Consentimientos digitales (vista frontend)

**Por qué es imprescindible:** RGPD exige consentimiento explícito para tratamiento de datos de salud. Axón lo incluye con firma digital. Sin esto, hay riesgo legal.

**Qué ya tenemos:**
- `rgpd.py` — API completa: `POST /consent/{patient_id}`, `POST /consent/{patient_id}/revoke`, `GET /consent/{patient_id}`.
- `consent.py` — Modelo completo con tipo, versión, hash del texto, IP, user agent.
- Export de datos y derecho al olvido ya implementados en `rgpd.py`.

**Qué falta:**
- **Frontend:** Flujo de consentimiento en la vista del paciente: mostrar estado de consentimientos, crear/revocar.
- **Firma digital:** Canvas para firma del paciente (opcional para MVP, pero deseable).

**Archivos afectados:**
- `frontend/app/doctor/patients/[id]/page.tsx` — añadir sección de consentimientos
- Nuevo: componente de firma digital (canvas)

---

### 6. 📋 Agenda con búsqueda de huecos libres (pospuesta por el usuario)

**Decisión del usuario:** Posponer para MVP. Las clínicas usarán el teléfono para coordinar citas inicialmente.

**Qué falta (para cuando se implemente):**
- **Backend:** Endpoint que devuelva los slots disponibles para un doctor en un día.
- **Frontend:** En `/booking`, mostrar un calendario con los huecos libres.

**Archivos afectados:**
- `backend/app/api/consultations.py` — nuevo endpoint `GET /public/availability/{doctor_id}`
- `frontend/app/booking/page.tsx` — reemplazar campo de fecha/hora por selector de slots

---

## Lo que PODEMOS posponer (no bloquea el lanzamiento)

| Función | Razón para posponer |
|---|---|
| **Portal del paciente** | Esfuerzo alto. Los pacientes pueden acceder por email (confirmaciones, recordatorios). |
| **Actos médicos + facturación** | Stripe ya permite cobrar por consulta. Los actos médicos son para facturación a aseguradoras — complejo. |
| **VeriFactu** | Obligatorio en algunas CCAA, pero requiere integración con AEAT. Posponer a fase 2. |
| **Visita estructurada** | La historia clínica SOAP actual funciona. Mejorarla es un "nice to have". |
| **Protocolos por especialidad** | Las plantillas genéricas cubren el caso básico. |
| **Subida de documentos** | Útil pero no crítico. Los doctores pueden adjuntar info en las notas. |
| **Imágenes de radiología** | Esfuerzo muy alto (almacenamiento, visor DICOM). No es telemedicina básica. |
| **Liquidación a profesionales** | El panel de ganancias ya da visibilidad. La liquidación formal puede esperar. |
| **Agenda con huecos libres** | El usuario decidió posponer: las clínicas usarán teléfono para coordinar. |

---

## Resumen: orden de implementación (actualizado)

1. **Recordatorios automáticos** — sin esto, los no-shows destruyen el negocio. (El servicio ya existe, falta solo el scheduler.)
2. **Gestión de seguros** — sin esto, las clínicas con aseguradoras no pueden operar. (Modelo ya existe, falta API + vista.)
3. **Resumen del paciente** — sin esto, la experiencia del doctor es deficiente.
4. **Recetas frontend (doctor)** — sin esto, los doctores no pueden prescribir. (API ya existe, falta solo la vista.)
5. **Consentimientos digitales (vista)** — sin esto, hay riesgo legal RGPD. (API ya existe, falta solo la vista.)
6. **Agenda con huecos libres** — pospuesta por el usuario. MVP por teléfono.

Con las funciones 1-5 implementadas, Telemed es competitivo frente a Axón y puede empezar a captar clientes.

---

## Observaciones clave

- **El backend está más avanzado de lo que parecía:** RGPD completo, billing completo, impersonation, monitoring, audit logs, reminder service. La mayoría de lo que falta es frontend.
- **Las 5 prioridades restantes son principalmente trabajo de frontend** (excepto el scheduler de recordatorios y la API de seguros), lo que reduce significativamente el esfuerzo.
- **El modelo Insurance ya existe** con todos los campos necesarios. Solo falta exponerlo vía API y crear la vista.
