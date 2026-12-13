# Límites de features y preparación para microservicios

## Objetivo y estado actual

La aplicación debe evolucionar primero a un **monolito modular**: mantener un despliegue y contratos estables, pero asignar cada capacidad a un contexto de negocio con dependencias explícitas. No se propone desplegar microservicios ahora.

El despliegue actual de [`compose.yaml`](../compose.yaml) mantiene Next.js, una API FastAPI, PostgreSQL, Redis, Nginx y servicios auxiliares en el mismo stack. El backend usa una única sesión SQLAlchemy y un `Base.metadata` global; las rutas acceden directamente a varios modelos y el arranque de FastAPI también prepara datos e inicia tareas en segundo plano. La carpeta `frontend/app` organiza rutas de pantalla, no módulos de negocio autónomos.

La primera costura de composición está en `backend/app/features/api_registry.py`: cada router conserva su prefijo, etiquetas, dependencias de licencia y orden de registro, pero queda asociado a un contexto propietario. `get_current_user`, el contexto de membresía y la lectura de claims de impersonación viven en `backend/app/features/identity/dependencies.py`; las consultas y la API HTTP de membresías son propiedad de `backend/app/features/identity/`, y `app/api/memberships.py` conserva una fachada temporal. Los ajustes de clínica viven en `features/clinic_operations/api/settings.py`, con la consulta compartida en `features/clinic_operations/application/clinics.py`; los servicios y tarifas privadas viven en `features/clinic_operations/api/tariffs.py`, el directorio de aseguradoras y las pólizas de pacientes en `features/clinic_operations/api/insurance.py`, y los cuatro endpoints HTTP de importación CSV en `features/clinic_operations/api/imports.py`. El servicio de importación de datos sigue en `app/services/import_csv.py`. `app/api/clinic.py` compone estos routers y las demás rutas para compatibilidad; el estado de cuenta de aseguradoras sigue en la fachada por su dependencia de helpers de facturación. Los adaptadores de resumen/exportación financiera y analítica viven en `features/clinic_operations/api/financial.py` y `features/clinic_analytics/api/dashboard.py`; `app/api/financial.py` conserva la composición histórica y las rutas públicas por compatibilidad. Los modelos y consultas siguen compartidos; esto **no implica aislamiento de datos ni permite desplegar una feature por separado todavía**.

## Contextos propuestos

| Contexto | Responsabilidad y datos que debería poseer | Código actual aproximado | Dependencias permitidas |
|---|---|---|---|
| **Identidad y tenancy** (`identity`) | Usuarios, autenticación, membresías, invitaciones, selección de clínica y contexto firmado del tenant. | `features/identity/{dependencies.py,memberships.py,api/memberships.py}`, `api/auth.py`, `api/memberships.py` (fachada), `api/signup.py`, `api/impersonation.py`, `models/user.py`, `models/membership.py`, `core/security.py`, `core/tenant_middleware.py`. | El kernel de seguridad y las interfaces de los demás contextos; no debe depender de sus APIs. |
| **Atención clínica** (`clinical_care`) | Agenda, pacientes clínicos, consultas, notas, resultados/adjuntos clínicos y plantillas; conserva el núcleo clínico. Comprueba consentimientos a través del contrato de privacidad. | `api/doctor.py`, `api/agenda.py`, `api/consultations.py`, `api/templates.py`, `api/documents.py`, `api/pdf_clinica.py`, `api/video.py`, `api/labs.py`, `api/imaging.py`; `models/consultation.py`, `history.py`, `template.py` y los modelos clínicos de `extras.py`. | Identidad/tenancy y contratos de operaciones, privacidad o integraciones; no expone entidades ORM a otros módulos. |
| **Operaciones de clínica** (`clinic_operations`) | Configuración de clínica, personal, facturación paciente-clínica, aseguradoras y pólizas, tarifas, cobros, liquidaciones e importación inicial de datos. | `features/clinic_operations/{api/settings.py,api/tariffs.py,api/insurance.py,api/imports.py,api/financial.py,application/clinics.py}`, `api/clinic.py`, `api/admin.py`, `api/payments.py`; `services/import_csv.py`; `models/clinic_ops.py`, `models/insurance.py`. `api/clinic.py` y `api/financial.py` conservan fachadas de compatibilidad. | Identidad, clínica y consultas mediante IDs/servicios de aplicación. La facturación SaaS no pertenece aquí. |
| **Analítica de clínica** (`clinic_analytics`) | Indicadores agregados de actividad, asistencia y rendimiento de la clínica; no es propietaria de las citas, pacientes ni pagos que analiza. | `features/clinic_analytics/api/dashboard.py`; `frontend/app/admin/dashboard`; esquemas compartidos en `schemas/financial.py`. | Debe consumir datos agregados mediante contratos de atención clínica y operaciones; el adaptador actual aún consulta modelos ORM compartidos directamente. |
| **Interacción con pacientes** (`patient_engagement`) | Reserva pública, portal, sala de espera y comunicaciones/reminders dirigidos al paciente. | Reserva pública dentro de `api/consultations.py`; `api/portal.py`, `api/waiting_room.py`, `api/whatsapp_bulk.py`, `services/patient_access.py`, `services/reminder.py`, `services/whatsapp_queue.py`; rutas `frontend/app/booking`, `frontend/app/portal`, `frontend/app/waiting-room`, `frontend/app/admin/whatsapp`. | Identidad/tenancy y contratos de citas/documentos/facturas; consentimiento y licencias se validan en backend. |
| **Plataforma SaaS** (`saas_platform`) | Altas de clínicas, planes, suscripciones, catálogo de add-ons, facturación plataforma-clínica, leads y soporte SaaS. | `api/billing.py`, `api/platform.py`, `api/addons.py`, `api/leads.py`, `api/support.py`, `services/saas_billing.py`, `models/plan.py`, `models/saas.py`, `models/addon.py`. | Identidad/tenancy, proveedor de pagos y eventos de uso; no debe apropiarse de facturas de pacientes. |
| **Privacidad y cumplimiento** (`privacy_compliance`) | Solicitudes RGPD, consentimientos, trazabilidad/auditoría de accesos y políticas de retención. | `api/rgpd.py`, `services/audit.py`, `models/consent.py`, `models/audit.py`; el acceso de soporte se coordina con `api/impersonation.py`. | Identidad y contratos de exportación/borrado de cada contexto; acceso clínico siempre queda sujeto a autorización. |
| **Integraciones** (`integrations`) | Adaptadores de terceros y formatos/protocolos: Stripe/Postmark, FHIR, iCal, email, vídeo y WhatsApp. | `api/webhooks.py`, `api/fhir_export.py`, `api/calendar_sync.py`, `services/email.py`, `services/video_rooms.py`, `infra/whatsapp-reminder`. | Debe invocarse mediante contratos; los webhooks delegan en el contexto dueño de la factura/evento. No es propietario de los datos del dominio. |
| **Operación técnica** (`operations`) | Salud, versión, migraciones y ejecución de workers; configuración común de despliegue y observabilidad. | `api/monitoring.py`, `api/version.py`, `main.py`, `db/session.py`, `db/migrate.py`, `services/reminder_scheduler.py`. | Kernel y contratos de trabajo; la operación no debe contener reglas comerciales o clínicas. |

El código puede tener más de un responsable durante la transición. Por ejemplo, `clinic.py` aún reúne facturación, el estado de cuenta de aseguradoras, cobros y personal, `admin.py` combina vistas administrativas y consultas, y los recordatorios tocan agenda y mensajería. Settings, catálogo de servicios/tarifas, CRUD del directorio de aseguradoras/pólizas y adaptadores HTTP de importación CSV ya se extrajeron a `clinic_operations`; la lógica de importación aún vive en un servicio compartido. En los demás casos el dueño final se determina por **quién mantiene la regla y los datos**, no por el nombre del archivo ni por el prefijo HTTP.

## Cruces que deben deshacerse

- `api/clinic.py` todavía mezcla personal, facturación, estado de cuenta de aseguradoras, cobros y liquidaciones. Settings, el catálogo de servicios/tarifas, el CRUD de aseguradoras/pólizas y los adaptadores HTTP de importación CSV ya se separaron en `features/clinic_operations`; el resto debe dividirse en casos de uso pequeños conservando temporalmente sus rutas `/clinic`.
- `api/consultations.py` contiene tanto el flujo clínico como la reserva pública y llama a `api/agenda.py` (`assert_free` y `compute_slots`). La reserva pertenece a interacción con pacientes; las reglas de disponibilidad pertenecen a agenda y deben exponerse como contrato de aplicación.
- `api/portal.py` lee modelos de pacientes, citas, documentos y facturas y llama directamente a `api/documents.py` para renderizar PDF. Debe consumir interfaces públicas de esos contextos y limitar las respuestas al paciente autenticado.
- `api/webhooks.py` procesa eventos Postmark de facturas clínicas y eventos Stripe de facturación SaaS. Separar adaptadores por proveedor/contexto y delegar la mutación al dueño de los datos; mantener verificación de firma, idempotencia y auditoría.
- `services/reminder_scheduler.py` ejecuta recordatorios de agenda, avisos de trial y facturación SaaS. No debe arrancar en cada réplica web: primero convertirlo en workers con responsabilidad y exclusión/idempotencia explícitas.
- `features/clinic_analytics/api/dashboard.py` separa la ruta de métricas del router financiero, pero todavía consulta directamente citas, pagos, aseguradoras y pacientes. Sustituir ese acceso ORM por contratos de consulta de clínica y operaciones antes de extraer el contexto.
- `core/tenant_middleware.py` y las dependencias de `core/permissions.py` consumen ahora `features/identity/dependencies.py`, no el router `api/auth.py`. Las consultas y la API HTTP de membresías viven en `features/identity`; se mantienen fachadas en `api/auth.py`, `api/memberships.py` y `services/membership_service.py` durante la transición. La siguiente etapa es separar los casos de uso de autenticación e invitaciones de los handlers HTTP.
- La mayoría de endpoints construyen consultas SQLAlchemy con modelos de varios ámbitos. Separar handlers, casos de uso y repositorios antes de separar procesos; los demás módulos no deben importar modelos ni ejecutar consultas sobre tablas ajenas.

## Reglas de dependencia para el monolito modular

1. Cada feature es dueña de sus reglas, esquemas y repositorios. Un endpoint valida HTTP y delega a un caso de uso; no implementa consultas de otro contexto.
2. Dirección permitida: `API/UI → aplicación de la feature → dominio → repositorio/puerto`. Los adaptadores de infraestructura implementan puertos; el dominio no importa FastAPI, SQLAlchemy ni proveedores externos.
3. La comunicación síncrona entre features usa interfaces de aplicación estables y DTOs/IDs, nunca módulos internos, tablas o entidades ORM de otra feature. Para procesos asíncronos, usar eventos explícitos, idempotentes y sin datos clínicos innecesarios.
4. `clinic_id` se deriva del contexto de identidad firmado y se vuelve a autorizar en el backend. No confiar en identificadores de clínica enviados por el cliente ni en que ocultar un botón proteja una API.
5. El kernel compartido se limita a configuración, identidad autenticada, tenant, seguridad, sesión de transacción y utilidades técnicas. No convertirlo en un lugar común para reglas de negocio.
6. Mientras haya una sola base PostgreSQL, compartir transacciones dentro de una feature es válido; no crear dependencias circulares ni ocultar la propiedad de tablas. Cada tabla debe tener un contexto dueño y un camino de migración documentado.
7. El catálogo/licencia de add-ons controla disponibilidad comercial; no define por sí mismo la arquitectura ni sustituye permisos, consentimiento o validación del dominio.
8. Mantener contratos HTTP y rutas `/api/v1` compatibles durante la reorganización. Las migraciones de datos son aditivas (expand/contract), con backup, pruebas de aislamiento multi-tenant y plan de reversión.

## Estructura objetivo del backend

La estructura puede adoptarse gradualmente, moviendo un caso de uso cada vez y dejando adaptadores de compatibilidad donde sea necesario:

```text
backend/app/
  api/                         # composición HTTP/compatibilidad durante la migración
  kernel/                      # identidad autenticada, tenant, seguridad, config, DB
  features/
    identity/{api,application,domain,repositories}/
    clinical_care/{api,application,domain,repositories}/
    clinic_operations/{api,application,domain,repositories}/
    clinic_analytics/{api,application,domain,repositories}/
    patient_engagement/{api,application,domain,repositories}/
    saas_platform/{api,application,domain,repositories}/
    privacy_compliance/{api,application,domain,repositories}/
    integrations/{api,application,domain,adapters}/
    operations/{jobs,observability}/
```

En el frontend, mantener las rutas de Next.js como composición de pantalla y mover lógica de feature a `frontend/features/<context>/` (tipos, cliente/queries y componentes propios). `frontend/lib/api.ts` puede seguir siendo el transporte común, pero las features no deben depender de páginas de otros contextos.

## Secuencia de extracción

1. **Asignar ownership y contratos:** conservar el registro `FEATURE_ROUTES`, inventariar modelos/consultas por tabla, añadir pruebas de los contratos HTTP y de aislamiento, y acordar responsable por feature.
2. **Romper dependencias de capa:** mover `get_current_user`, el contexto JWT, las consultas y la API HTTP de membresías a `features/identity` (hecho; los módulos antiguos mantienen fachadas de compatibilidad); mover ajustes, catálogo de servicios/tarifas, CRUD de aseguradoras/pólizas y endpoints HTTP de importación CSV a `features/clinic_operations/api/{settings.py,tariffs.py,insurance.py,imports.py}`, el resumen/exportación financiera a `features/clinic_operations/api/financial.py` y separar el endpoint analítico en `features/clinic_analytics` (hecho, con composición compatible); extraer casos de uso de autenticación e invitaciones y de `clinic.py`, `consultations.py`, `portal.py` y `webhooks.py`, e introducir repositorios propiedad de cada contexto.
3. **Separar workers del proceso web:** ejecutar reminders y cola WhatsApp como procesos explícitos; asegurar lease/idempotencia, observabilidad, parada ordenada y que dos réplicas no dupliquen trabajos.
4. **Preparar datos/eventos:** definir dueño de cada tabla; para comunicación asíncrona crítica usar transactional outbox, consumidores idempotentes y reintentos. Mantener Postgres compartido solo como fase transitoria y nunca hacer que servicios nuevos lean/escriban tablas ajenas.
5. **Extraer un candidato acotado:** WhatsApp delivery/worker es un candidato temprano por su adaptador Node y cola durable, pero requiere desacoplar el acceso a consultas y datos; exportación FHIR también puede ser un adaptador separado si mantiene autorización clínica, auditoría y minimización de datos. No desplegar identidad ni el núcleo clínico como primeros microservicios; el cambio de dependencias de identidad descrito arriba es solo una reorganización dentro del monolito.
6. **Desplegar independientemente:** un servicio solo se considera extraído cuando tiene imagen/configuración y despliegue propios, dueño de persistencia, autenticación servicio-a-servicio, health/metrics/logs, pruebas de contrato y procedimiento de rollback. Usar gateway/strangler para conservar las rutas públicas existentes.

La composición de routers de esta entrega es el primer paso reversible, no equivale a completar las fases 2–6 ni a garantizar que cada add-on pueda vivir en su propio proceso.