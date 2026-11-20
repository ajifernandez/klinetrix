# Prioridades de Lanzamiento — Telemed

> **Fecha:** 20 de noviembre de 2026
> **Propósito:** Identificar las funciones imprescindibles para lanzar Telemed y empezar a captar clientes.

---

## Estado actual del código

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
| **Recetas (backend)** | `prescriptions.py` (CRUD, PDF) | ❌ Sin vista frontend | ⚠️ Solo backend |
| **PDFs clínicos** | `pdf_clinica.py` | ❌ Sin vista dedicada | ⚠️ Solo backend |
| **Admin: pacientes** | `admin.py` (lista, búsqueda) | `/admin/patients` | ✅ Funciona |
| **Admin: consultas** | `admin.py` (lista, filtros, update) | `/admin/consultations` | ✅ Funciona |
| **Multi-tenencia SaaS** | `billing.py`, `plan.py`, `clinic.py` | `/superadmin` | ✅ Funciona |
| **Recordatorios email** | `email.py` (`send_reminder_24h`, `send_reminder_1h`) | ❌ Sin trigger automático | ⚠️ Solo método, sin scheduler |
| **Modelo Insurance** | `insurance.py` | ❌ Sin API ni vista | ❌ Solo modelo |
| **Modelo Consent** | `consent.py` | ❌ Sin API ni vista | ❌ Solo modelo |
| **WhatsApp reminders** | `whatsapp-reminder/` (app separada) | ❌ No integrado | ❌ App independiente |

---

## Lo imprescindible para lanzar (orden de prioridad)

### 1. 🚨 Agenda con búsqueda de huecos libres

**Por qué es imprescindible:** Sin esto, la reserva online (`/booking`) no funciona bien. El paciente no sabe qué horas están disponibles — tiene que adivinar o llamar. Una clínica no puede operar así.

**Qué falta:**
- **Backend:** Endpoint que devuelva los slots disponibles para un doctor en un día, considerando las citas existentes y las duraciones por tipo de consulta.
- **Frontend:** En `/booking`, mostrar un calendario con los huecos libres en lugar de un campo `datetime-local` libre.

**Archivos afectados:**
- `backend/app/api/consultations.py` — nuevo endpoint `GET /public/availability/{doctor_id}`
- `frontend/app/booking/page.tsx` — reemplazar campo de fecha/hora por selector de slots

---

### 2. 🚨 Recordatorios automáticos (email + WhatsApp)

**Por qué es imprescindible:** Sin recordatorios, el tasa de no-show es del 30-40%. Las clínicas necesitan esto para funcionar. Axón lo incluye; DriCloud lo incluye; Clinic Cloud lo incluye. Es una expectativa básica.

**Qué falta:**
- **Backend:** Scheduler (Celery beat o APScheduler) que ejecute los recordatorios 24h y 1h antes de cada consulta confirmada.
- **Integración WhatsApp:** Conectar `whatsapp-reminder` con la API de Telemed para enviar recordatorios automáticos, no manuales.

**Archivos afectados:**
- `backend/app/services/email.py` — ya tiene `send_reminder_24h` y `send_reminder_1h`, pero nadie los llama automáticamente.
- Nuevo: `backend/app/services/reminder_scheduler.py` — scheduler que itera consultas próximas y envía recordatorios.
- `whatsapp-reminder/` — integrar con la API de Telemed en lugar de ser una app manual.

---

### 3. 🚨 Gestión de seguros del paciente

**Por qué es imprescindible:** La mayoría de pacientes tienen seguro médico privado (Adeslas, Sanitas, DKV, etc.). Las clínicas necesitan registrar el seguro del paciente para facturar correctamente. Axón lo incluye; DriCloud lo incluye.

**Qué falta:**
- **Backend:** API CRUD para `Insurance` (crear, listar, editar, eliminar seguros de un paciente).
- **Frontend:** Vista en el perfil del paciente para gestionar seguros.

**Archivos afectados:**
- Nuevo: `backend/app/api/insurance.py` — endpoints CRUD para seguros
- `backend/app/api/api_v1.py` — registrar el nuevo router
- `frontend/app/doctor/patients/[id]/page.tsx` — añadir sección de seguros en la vista del paciente

---

### 4. 🚨 Resumen del paciente (dashboard)

**Por qué es imprescindible:** Es la primera pantalla que ve el doctor al abrir un paciente. Sin un resumen ejecutivo, el doctor pierde tiempo buscando información crítica (alergias, medicaciones, historial reciente). Axón lo tiene como pantalla principal.

**Qué falta:**
- **Backend:** Endpoint que agregue datos del paciente: alergias, medicaciones actuales, últimas 5 visitas, seguros activos, recetas recientes.
- **Frontend:** Dashboard del paciente con secciones visuales: alertas de alergias (rojo), problemas activos, últimas visitas, medicaciones.

**Archivos afectados:**
- Nuevo: `backend/app/api/doctor.py` — endpoint `GET /patients/{id}/summary`
- `frontend/app/doctor/patients/[id]/page.tsx` — añadir sección de resumen en la parte superior

---

### 5. ⚠️ Recetas con vista frontend

**Por qué es imprescindible:** Los doctores prescriben medicamentos en casi cada consulta. Tener el backend sin frontend significa que esta función no existe para el usuario. Es una función diaria.

**Qué falta:**
- **Frontend:** Vista para crear recetas desde la consulta. Formulario con medicamentos, dosis, frecuencia, duración.
- **PDF:** Añadir código de barras al PDF de receta (ya existe la generación de PDF).

**Archivos afectados:**
- Nuevo: `frontend/app/doctor/prescriptions/new/page.tsx` — formulario de receta
- `frontend/app/doctor/consultations/[id]/page.tsx` — botón para crear receta desde la consulta
- `backend/app/api/prescriptions.py` — ya tiene todo lo necesario

---

### 6. ⚠️ Consentimientos digitales

**Por qué es imprescindible:** RGPD exige consentimiento explícito para tratamiento de datos de salud. Axón lo incluye con firma digital. Sin esto, hay riesgo legal.

**Qué falta:**
- **Backend:** API para gestionar consentimientos (crear, listar, revocar).
- **Frontend:** Flujo de consentimiento: el doctor presenta el consentimiento, el paciente firma en pantalla.

**Archivos afectados:**
- Nuevo: `backend/app/api/consent.py` — endpoints para consentimientos
- `backend/app/api/api_v1.py` — registrar el nuevo router
- Nuevo: `frontend/app/doctor/consents/` — vista de consentimientos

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

---

## Resumen: orden de implementación

1. **Agenda con huecos libres** — sin esto, la reserva online no funciona bien.
2. **Recordatorios automáticos** — sin esto, los no-shows destruyen el negocio.
3. **Gestión de seguros** — sin esto, las clínicas con aseguradoras no pueden operar.
4. **Resumen del paciente** — sin esto, la experiencia del doctor es deficiente.
5. **Recetas frontend** — sin esto, los doctores no pueden prescribir.
6. **Consentimientos digitales** — sin esto, hay riesgo legal RGPD.

Con estas 6 funciones implementadas, Telemed es competitivo frente a Axón y puede empezar a captar clientes.
