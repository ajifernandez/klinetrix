# Límites de features y preparación para microservicios

## Objetivo y estado actual

La aplicación debe evolucionar primero a un **monolito modular**: mantener un despliegue y contratos estables, pero asignar cada capacidad a un contexto de negocio con dependencias explícitas. El destino acordado es extraer cuatro servicios gradualmente; no se consideran desplegados ni independientes todavía.

El despliegue de [`compose.yaml`](../compose.yaml) mantiene Next.js, una API FastAPI, PostgreSQL, Redis, RabbitMQ, Nginx y procesos auxiliares en el mismo stack. Las migraciones ya introducen contratos Outbox/RabbitMQ, un worker de Notificaciones, un consumidor de resultados y schedulers separados; siguen compartiendo imagen, `SessionLocal`, base de datos y despliegue, por lo que aún son procesos del monolito modular, no microservicios. La carpeta `frontend/app` organiza rutas de pantalla, no módulos de negocio autónomos.

La primera costura de composición está en `backend/app/features/api_registry.py`: cada router conserva su prefijo, etiquetas y dependencias de licencia, y registra tanto su contexto lógico como su destino futuro. Las cinco rutas públicas `/consultations/public/*` se registran para `patient_engagement` y las autenticadas para `clinical_management`; los handlers siguen en `app/api/consultations.py`, pero reserva/confirmación ahora escriben eventos Outbox en su transacción. `get_current_user`, membresías e impersonación viven en `features/identity`; `app/api/memberships.py` conserva una fachada. Settings, tarifas, seguros, importación CSV y los adaptadores financieros/analíticos conservan los límites ya documentados. Los destinos registrados siguen compartiendo sesión y metadatos SQLAlchemy; los límites de despliegue no significan aislamiento físico.

El flujo durable de Notificaciones es: productor clínico → `outbox_events` en la misma transacción → `outbox-relay` con publisher confirms → RabbitMQ → `features/notifications/workers/consumer.py` → estado cifrado/idempotente → proveedor; los resultados vuelven por RabbitMQ al consumidor clínico y al backoffice con recibos independientes. `Redis` no interviene en ese flujo; queda reservado para estado auxiliar y futuras señales de interfaz. Los schedulers clínicos y SaaS ya no arrancan en cada réplica web. `whatsapp-legacy-drainer` permanece solo para vaciar jobs previos durante la transición.

## Destinos de servicio acordados

Estos son límites de despliegue futuros, no servicios ya ejecutables. “Backoffice monolítico” se refiere al backoffice de plataforma/SaaS y sus funciones compartidas; las operaciones propias de la clínica quedan en `clinical_management`, tal como se acordó para agrupar núcleo y operaciones.

| Destino | Alcance previsto | Estado y principal bloqueo |
|---|---|---|
| `clinical_management` | Atención clínica y operaciones de clínica: pacientes, agenda, consultas, notas, documentos clínicos, personal, facturación clínica, aseguradoras e importación. FHIR es un adaptador de este servicio; el feed iCal fue retirado con su add-on. | Los endpoints siguen consultando modelos compartidos y dependen de identidad, consentimiento, analítica y contratos de agenda. |
| `notifications` | Solicitudes, entrega de email/WhatsApp, reintentos, deduplicación, plantillas y estado cifrado de entrega; prepara un puerto SMS sin proveedor activo. | `features/notifications/{application,domain,adapters,repositories,workers}` consume eventos versionados; no consulta pacientes/citas. La cola SQL antigua queda aislada para drenaje histórico y las rutas existentes siguen como adaptadores compatibles. |
| `analytics` | Consultas agregadas e informes clínicos/operativos. | El dashboard ya tiene router propio, pero consulta ORM y tablas propiedad de otros contextos. |
| `patient_engagement` | Reserva online y portal del paciente; flujos públicos y acceso limitado a datos autorizados. | El portal tiene router propio. Las rutas públicas de reserva ya se asignan por separado en la composición, pero el código sigue dentro de `app/api/consultations.py` y escribe directamente citas, pacientes y consentimientos. |
| `backoffice_monolith` | Identidad/tenancy, administración de plataforma, planes y suscripciones, soporte, auditoría y operación compartida. | Se conserva en el monolito actual; no se extrae como microservicio en esta fase. |

Los destinos siguen dentro del mismo despliegue FastAPI/Compose, aunque relay, workers y schedulers ya son procesos separados con la misma imagen. Antes de extraer servicios habrá que separar persistencia, configuración/secretos, identidad servicio-a-servicio, observabilidad y despliegues con rollback independientes.

## Contextos propuestos

| Contexto | Responsabilidad y datos que debería poseer | Código actual aproximado | Dependencias permitidas |
|---|---|---|---|
| **Identidad y tenancy** (`identity`) | Usuarios, autenticación, membresías, invitaciones, selección de clínica y contexto firmado del tenant. | `features/identity/{dependencies.py,memberships.py,api/memberships.py}`, `api/auth.py`, `api/memberships.py` (fachada), `api/signup.py`, `api/impersonation.py`, `models/user.py`, `models/membership.py`, `core/security.py`, `core/tenant_middleware.py`. | El kernel de seguridad y las interfaces de los demás contextos; no debe depender de sus APIs. |
| **Atención clínica** (`clinical_care`) | Agenda, pacientes clínicos, consultas, notas, resultados/adjuntos clínicos y plantillas; conserva el núcleo clínico. Comprueba consentimientos a través del contrato de privacidad. | `api/doctor.py`, `api/agenda.py`, `api/consultations.py`, `api/templates.py`, `api/documents.py`, `api/pdf_clinica.py`, `api/video.py`; `models/consultation.py`, `history.py`, `template.py` y modelos clínicos históricos de `extras.py`. Los endpoints de laboratorio e imágenes están retirados. | Identidad/tenancy y contratos de operaciones, privacidad o integraciones; no expone entidades ORM a otros módulos. |
| **Operaciones de clínica** (`clinic_operations`) | Configuración de clínica, personal, facturación paciente-clínica, aseguradoras y pólizas, tarifas, cobros, liquidaciones e importación inicial de datos. | `features/clinic_operations/{api/settings.py,api/tariffs.py,api/insurance.py,api/imports.py,api/financial.py,application/clinics.py}`, `api/clinic.py`, `api/admin.py`, `api/payments.py`; `services/import_csv.py`; `models/clinic_ops.py`, `models/insurance.py`. `api/clinic.py` y `api/financial.py` conservan fachadas de compatibilidad. | Identidad, clínica y consultas mediante IDs/servicios de aplicación. La facturación SaaS no pertenece aquí. |
| **Analítica de clínica** (`clinic_analytics`) | Indicadores agregados de actividad, asistencia y rendimiento de la clínica; no es propietaria de las citas, pacientes ni pagos que analiza. | `features/clinic_analytics/api/dashboard.py`; `frontend/app/admin/dashboard`; esquemas compartidos en `schemas/financial.py`. | Debe consumir datos agregados mediante contratos de atención clínica y operaciones; el adaptador actual aún consulta modelos ORM compartidos directamente. |
| **Interacción con pacientes** (`patient_engagement`) | Reserva pública y portal del paciente; flujos de autoservicio con acceso limitado a datos autorizados. | Reserva pública dentro de `api/consultations.py`; `api/portal.py`, `services/patient_access.py`; rutas `frontend/app/booking` y `frontend/app/portal`. Sala de espera y sus rutas fueron retiradas con los add-ons obsoletos. | Identidad/tenancy y contratos de citas/documentos/facturas; consentimiento y licencias se validan en backend. |
| **Notificaciones** (`notifications`) | Entrega de email/WhatsApp, estado cifrado de entrega, reintentos y plantillas; puerto SMS sin proveedor activado. | `features/notifications/`, `app/messaging/`, `api/whatsapp_bulk.py`, adaptadores legacy en `services/reminder.py` y `infra/whatsapp-reminder`; UI `frontend/app/admin/whatsapp`. | Consume payloads mínimos; no hace JOINs ni lee modelos clínicos. RabbitMQ lleva eventos durables; Redis Streams queda reservado para realtime de interfaz. |
| **Plataforma SaaS** (`saas_platform`) | Altas de clínicas, planes, suscripciones, catálogo de add-ons, facturación plataforma-clínica, leads y soporte SaaS. | `api/billing.py`, `api/platform.py`, `api/addons.py`, `api/leads.py`, `api/support.py`, `services/saas_billing.py`, `models/plan.py`, `models/saas.py`, `models/addon.py`. | Identidad/tenancy, proveedor de pagos y eventos de uso; no debe apropiarse de facturas de pacientes. |
| **Privacidad y cumplimiento** (`privacy_compliance`) | Solicitudes RGPD, consentimientos, trazabilidad/auditoría de accesos y políticas de retención. | `api/rgpd.py`, `services/audit.py`, `models/consent.py`, `models/audit.py`; el acceso de soporte se coordina con `api/impersonation.py`. | Identidad y contratos de exportación/borrado de cada contexto; acceso clínico siempre queda sujeto a autorización. |
| **Integraciones** (`integrations`) | Adaptadores de terceros y formatos/protocolos: Stripe/Postmark, FHIR y vídeo interno. | `api/webhooks.py`, `api/fhir_export.py`, `services/video_rooms.py`. El feed iCal fue retirado con `calendar_sync`. | FHIR tiene destino `clinical_management`; los webhooks Stripe/Postmark siguen en backoffice hasta separar handlers por dominio. No es propietario de datos. |
| **Operación técnica** (`operations`) | Salud, versión, migraciones y configuración común de despliegue y observabilidad. | `api/monitoring.py`, `api/version.py`, `main.py`, `db/session.py`, `db/migrate.py`. | Kernel y contratos de trabajo; la operación no debe contener reglas comerciales o clínicas. |

El código puede tener más de un responsable durante la transición. Por ejemplo, `clinic.py` aún reúne facturación, el estado de cuenta de aseguradoras, cobros y personal, `admin.py` combina vistas administrativas y consultas, y los recordatorios tocan agenda y mensajería. Settings, catálogo de servicios/tarifas, CRUD del directorio de aseguradoras/pólizas y adaptadores HTTP de importación CSV ya se extrajeron a `clinic_operations`; la lógica de importación aún vive en un servicio compartido. En los demás casos el dueño final se determina por **quién mantiene la regla y los datos**, no por el nombre del archivo ni por el prefijo HTTP.

## Cruces que deben deshacerse

- `api/clinic.py` todavía mezcla personal, facturación, estado de cuenta de aseguradoras, cobros y liquidaciones. Settings, el catálogo de servicios/tarifas, el CRUD de aseguradoras/pólizas y los adaptadores HTTP de importación CSV ya se separaron en `features/clinic_operations`; el resto debe dividirse en casos de uso pequeños conservando temporalmente sus rutas `/clinic`.
- `api/consultations.py` conserva el flujo clínico y de reserva en el mismo archivo, y aún llama a `api/agenda.py` (`assert_free` y `compute_slots`). La reserva y confirmación publican en Outbox con el cambio de cita; la extracción restante es separar los casos de uso y la disponibilidad.
- `api/portal.py` lee modelos de pacientes, citas, documentos y facturas y llama directamente a `api/documents.py` para renderizar PDF. Debe consumir interfaces públicas de esos contextos y limitar las respuestas al paciente autenticado.
- `api/webhooks.py` procesa eventos Postmark de facturas clínicas y eventos Stripe de facturación SaaS. Separar adaptadores por proveedor/contexto y delegar la mutación al dueño de los datos; mantener verificación de firma, idempotencia y auditoría.
- `services/clinical_reminder_scheduler.py` publica recordatorios clínicos al Outbox; `services/reminder_scheduler.py` conserva avisos de trial/facturación SaaS como backoffice. Ambos son procesos separados del servidor web. El drainer `services/whatsapp_legacy_worker.py` solo procesa filas históricas y puede eliminarse tras verificar que no queda backlog.
- Las marcas de recordatorio `*_queued_at` evitan duplicados durante el cambio de transporte; los resultados de Notificaciones son eventos idempotentes que actualizan marcas clínicas y uso facturable en sus propietarios.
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
    clinical_management/
      clinical_care/{api,application,domain,repositories}/
      clinic_operations/{api,application,domain,repositories}/
    notifications/{api,application,domain,workers,adapters,repositories}/
  messaging/{contracts,outbox,relay,result_consumer}/
    analytics/{api,application,queries}/
    patient_engagement/{api,application,domain,repositories}/
    backoffice_monolith/
      identity/{api,application,domain,repositories}/
      saas_platform/{api,application,domain,repositories}/
      privacy_compliance/{api,application,domain,repositories}/
      operations/{jobs,observability}/
    integrations/{api,application,adapters}/
```

En el frontend, mantener las rutas de Next.js como composición de pantalla y mover lógica de feature a `frontend/features/<context>/` (tipos, cliente/queries y componentes propios). `frontend/lib/api.ts` puede seguir siendo el transporte común, pero las features no deben depender de páginas de otros contextos.

## Secuencia de extracción

1. **Asignar ownership y contratos:** conservar el registro `FEATURE_ROUTES`, mapear rutas a los cuatro destinos y al backoffice monolítico, inventariar modelos/consultas por tabla y probar que los contratos HTTP se preservan (hecho para las rutas públicas de reserva).
2. **Extraer clinical_management:** mover casos de uso de `clinic.py`, `consultations.py` y `portal.py` a `clinical_care`/`clinic_operations`; publicar contratos de agenda y repositorios con ownership claro. Las extracciones previas de settings, tarifas, seguros, importación y analítica son límites de router, no servicios independientes.
3. **Completar producers/consumers:** publicar cancelaciones, reprogramaciones y recordatorios en Outbox; consumir resultados en los contextos clínico/backoffice; conservar el estado legacy con IDs correlacionables hasta vaciar jobs históricos.
4. **Desacoplar clinical_management:** separar casos de uso/repositorios y eliminar las últimas dependencias ORM cruzadas; mantener el core clínico protegido y con migraciones compatibles.
5. **Desacoplar analytics y patient_engagement:** sustituir ORM compartido por contratos agregados/de consulta y extraer reserva/portal de los módulos clínicos manteniendo autorización.
6. **Desplegar independientemente:** un servicio solo se considera extraído cuando tiene imagen/configuración, persistencia, autenticación servicio-a-servicio, health/metrics/logs, pruebas de contrato y rollback propios. Usar gateway/strangler para conservar rutas públicas.

La composición de routers de esta entrega es el primer paso reversible, no equivale a completar las fases 2–6 ni a garantizar que cada add-on pueda vivir en su propio proceso.