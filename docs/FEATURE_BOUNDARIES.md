# Límites de features y preparación para microservicios

## Objetivo y estado actual

La aplicación debe evolucionar primero a un **monolito modular**: mantener un despliegue y contratos estables, pero asignar cada capacidad a un contexto de negocio con dependencias explícitas. El destino acordado es extraer cuatro servicios gradualmente; no se consideran desplegados ni independientes todavía.

El despliegue actual de [`compose.yaml`](../compose.yaml) mantiene Next.js, una API FastAPI, PostgreSQL, Redis, Nginx y servicios auxiliares en el mismo stack. El backend usa una única sesión SQLAlchemy y un `Base.metadata` global; las rutas acceden directamente a varios modelos y el arranque de FastAPI también prepara datos e inicia tareas en segundo plano. La carpeta `frontend/app` organiza rutas de pantalla, no módulos de negocio autónomos.

La primera costura de composición está en `backend/app/features/api_registry.py`: cada router conserva su prefijo, etiquetas y dependencias de licencia, y registra tanto su contexto lógico como su destino de servicio futuro. Las cinco rutas públicas `/consultations/public/*` se registran para `patient_engagement` y las rutas autenticadas de consultas para `clinical_management`, aunque sus handlers siguen definidos juntos en `app/api/consultations.py`. `get_current_user`, el contexto de membresía y la lectura de claims de impersonación viven en `backend/app/features/identity/dependencies.py`; las consultas y la API HTTP de membresías son propiedad de `backend/app/features/identity/`, y `app/api/memberships.py` conserva una fachada temporal. Los ajustes de clínica viven en `features/clinic_operations/api/settings.py`, con la consulta compartida en `features/clinic_operations/application/clinics.py`; los servicios y tarifas privadas viven en `features/clinic_operations/api/tariffs.py`, el directorio de aseguradoras y las pólizas de pacientes en `features/clinic_operations/api/insurance.py`, y los cuatro endpoints HTTP de importación CSV en `features/clinic_operations/api/imports.py`. El servicio de importación de datos sigue en `app/services/import_csv.py`. `app/api/clinic.py` compone estos routers y las demás rutas para compatibilidad; el estado de cuenta de aseguradoras sigue en la fachada por su dependencia de helpers de facturación. Los adaptadores de resumen/exportación financiera y analítica viven en `features/clinic_operations/api/financial.py` y `features/clinic_analytics/api/dashboard.py`; `app/api/financial.py` conserva la composición histórica y las rutas públicas por compatibilidad. Los modelos y consultas siguen compartidos; la etiqueta de destino **no implica aislamiento de datos ni permite desplegar una feature por separado todavía**.

## Destinos de servicio acordados

Estos son límites de despliegue futuros, no servicios ya ejecutables. “Backoffice monolítico” se refiere al backoffice de plataforma/SaaS y sus funciones compartidas; las operaciones propias de la clínica quedan en `clinical_management`, tal como se acordó para agrupar núcleo y operaciones.

| Destino | Alcance previsto | Estado y principal bloqueo |
|---|---|---|
| `clinical_management` | Atención clínica y operaciones de clínica: pacientes, agenda, consultas, notas, documentos clínicos, personal, facturación clínica, aseguradoras e importación. FHIR e iCal se consideran adaptadores de este servicio. | Los endpoints siguen consultando modelos compartidos y dependen de identidad, consentimiento, analítica y contratos de agenda. |
| `notifications` | Workers y entrega de email/WhatsApp, colas, reintentos y estado de entrega. | WhatsApp tiene API/cola, pero sus handlers aún consultan citas y pacientes directamente; el planificador se inicia junto con el backend web y también atiende tareas SaaS. |
| `analytics` | Consultas agregadas e informes clínicos/operativos. | El dashboard ya tiene router propio, pero consulta ORM y tablas propiedad de otros contextos. |
| `patient_engagement` | Reserva online, portal del paciente y sala de espera; flujos públicos y comunicación de estado al paciente. | El portal y la sala de espera tienen routers propios. Las rutas públicas de reserva ya se asignan por separado en la composición, pero el código sigue dentro de `app/api/consultations.py` y escribe directamente citas, pacientes y consentimientos. |
| `backoffice_monolith` | Identidad/tenancy, administración de plataforma, planes y suscripciones, soporte, auditoría y operación compartida. | Se conserva en el monolito actual; no se extrae como microservicio en esta fase. |

Todos los destinos continúan ejecutándose dentro del mismo backend FastAPI, con la misma sesión PostgreSQL, configuración y proceso de despliegue. Antes de extraer procesos habrá que fijar propiedad de tablas, contratos entre servicios, autenticación servicio-a-servicio, observabilidad, workers idempotentes, pruebas de contrato y rollback.

## Contextos propuestos

| Contexto | Responsabilidad y datos que debería poseer | Código actual aproximado | Dependencias permitidas |
|---|---|---|---|
| **Identidad y tenancy** (`identity`) | Usuarios, autenticación, membresías, invitaciones, selección de clínica y contexto firmado del tenant. | `features/identity/{dependencies.py,memberships.py,api/memberships.py}`, `api/auth.py`, `api/memberships.py` (fachada), `api/signup.py`, `api/impersonation.py`, `models/user.py`, `models/membership.py`, `core/security.py`, `core/tenant_middleware.py`. | El kernel de seguridad y las interfaces de los demás contextos; no debe depender de sus APIs. |
| **Atención clínica** (`clinical_care`) | Agenda, pacientes clínicos, consultas, notas, resultados/adjuntos clínicos y plantillas; conserva el núcleo clínico. Comprueba consentimientos a través del contrato de privacidad. | `api/doctor.py`, `api/agenda.py`, `api/consultations.py`, `api/templates.py`, `api/documents.py`, `api/pdf_clinica.py`, `api/video.py`, `api/labs.py`, `api/imaging.py`; `models/consultation.py`, `history.py`, `template.py` y los modelos clínicos de `extras.py`. | Identidad/tenancy y contratos de operaciones, privacidad o integraciones; no expone entidades ORM a otros módulos. |
| **Operaciones de clínica** (`clinic_operations`) | Configuración de clínica, personal, facturación paciente-clínica, aseguradoras y pólizas, tarifas, cobros, liquidaciones e importación inicial de datos. | `features/clinic_operations/{api/settings.py,api/tariffs.py,api/insurance.py,api/imports.py,api/financial.py,application/clinics.py}`, `api/clinic.py`, `api/admin.py`, `api/payments.py`; `services/import_csv.py`; `models/clinic_ops.py`, `models/insurance.py`. `api/clinic.py` y `api/financial.py` conservan fachadas de compatibilidad. | Identidad, clínica y consultas mediante IDs/servicios de aplicación. La facturación SaaS no pertenece aquí. |
| **Analítica de clínica** (`clinic_analytics`) | Indicadores agregados de actividad, asistencia y rendimiento de la clínica; no es propietaria de las citas, pacientes ni pagos que analiza. | `features/clinic_analytics/api/dashboard.py`; `frontend/app/admin/dashboard`; esquemas compartidos en `schemas/financial.py`. | Debe consumir datos agregados mediante contratos de atención clínica y operaciones; el adaptador actual aún consulta modelos ORM compartidos directamente. |
| **Interacción con pacientes** (`patient_engagement`) | Reserva pública, portal y sala de espera; flujos de autoservicio y comunicación del estado de una solicitud al paciente. | Reserva pública dentro de `api/consultations.py`; `api/portal.py`, `api/waiting_room.py`, `services/patient_access.py`; rutas `frontend/app/booking`, `frontend/app/portal`, `frontend/app/waiting-room`. | Identidad/tenancy y contratos de citas/documentos/facturas; consentimiento y licencias se validan en backend. |
| **Notificaciones** (`notifications`) | Entrega de email/WhatsApp, colas, reintentos, plantillas y estado de entrega. | `api/whatsapp_bulk.py`, `services/email.py`, `services/reminder.py`, `services/whatsapp_queue.py`, `services/reminder_scheduler.py`, `infra/whatsapp-reminder`; UI `frontend/app/admin/whatsapp`. | Consume eventos/IDs de citas y pacientes mediante contratos; no debe consultar directamente modelos clínicos. El scheduler actual también gestiona tareas SaaS y requiere dividirse. |
| **Plataforma SaaS** (`saas_platform`) | Altas de clínicas, planes, suscripciones, catálogo de add-ons, facturación plataforma-clínica, leads y soporte SaaS. | `api/billing.py`, `api/platform.py`, `api/addons.py`, `api/leads.py`, `api/support.py`, `services/saas_billing.py`, `models/plan.py`, `models/saas.py`, `models/addon.py`. | Identidad/tenancy, proveedor de pagos y eventos de uso; no debe apropiarse de facturas de pacientes. |
| **Privacidad y cumplimiento** (`privacy_compliance`) | Solicitudes RGPD, consentimientos, trazabilidad/auditoría de accesos y políticas de retención. | `api/rgpd.py`, `services/audit.py`, `models/consent.py`, `models/audit.py`; el acceso de soporte se coordina con `api/impersonation.py`. | Identidad y contratos de exportación/borrado de cada contexto; acceso clínico siempre queda sujeto a autorización. |
| **Integraciones** (`integrations`) | Adaptadores de terceros y formatos/protocolos: Stripe/Postmark, FHIR, iCal y vídeo. | `api/webhooks.py`, `api/fhir_export.py`, `api/calendar_sync.py`, `services/video_rooms.py`. | FHIR e iCal tienen destino `clinical_management`; los webhooks Stripe/Postmark siguen en backoffice hasta separar handlers por dominio. No es propietario de datos. |
| **Operación técnica** (`operations`) | Salud, versión, migraciones y configuración común de despliegue y observabilidad. | `api/monitoring.py`, `api/version.py`, `main.py`, `db/session.py`, `db/migrate.py`. | Kernel y contratos de trabajo; la operación no debe contener reglas comerciales o clínicas. |

El código puede tener más de un responsable durante la transición. Por ejemplo, `clinic.py` aún reúne facturación, el estado de cuenta de aseguradoras, cobros y personal, `admin.py` combina vistas administrativas y consultas, y los recordatorios tocan agenda y mensajería. Settings, catálogo de servicios/tarifas, CRUD del directorio de aseguradoras/pólizas y adaptadores HTTP de importación CSV ya se extrajeron a `clinic_operations`; la lógica de importación aún vive en un servicio compartido. En los demás casos el dueño final se determina por **quién mantiene la regla y los datos**, no por el nombre del archivo ni por el prefijo HTTP.

## Cruces que deben deshacerse

- `api/clinic.py` todavía mezcla personal, facturación, estado de cuenta de aseguradoras, cobros y liquidaciones. Settings, el catálogo de servicios/tarifas, el CRUD de aseguradoras/pólizas y los adaptadores HTTP de importación CSV ya se separaron en `features/clinic_operations`; el resto debe dividirse en casos de uso pequeños conservando temporalmente sus rutas `/clinic`.
- `api/consultations.py` contiene tanto el flujo clínico como la reserva pública y llama a `api/agenda.py` (`assert_free` y `compute_slots`). El registro separa ya sus rutas en `patient_engagement` y `clinical_management`, pero la lógica no se ha movido: extraer el caso de uso de reserva y exponer disponibilidad mediante un contrato de aplicación.
- `api/portal.py` lee modelos de pacientes, citas, documentos y facturas y llama directamente a `api/documents.py` para renderizar PDF. Debe consumir interfaces públicas de esos contextos y limitar las respuestas al paciente autenticado.
- `api/webhooks.py` procesa eventos Postmark de facturas clínicas y eventos Stripe de facturación SaaS. Separar adaptadores por proveedor/contexto y delegar la mutación al dueño de los datos; mantener verificación de firma, idempotencia y auditoría.
- `services/reminder_scheduler.py` ejecuta recordatorios de agenda, avisos de trial y facturación SaaS. La primera parte corresponde a `notifications`, la segunda al backoffice; dividir el scheduler en workers separados y evitar arrancarlo en cada réplica web, con exclusión/idempotencia explícitas.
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
    notifications/{api,application,workers,adapters}/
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
3. **Extraer notifications:** separar envío/recordatorios de tareas SaaS del scheduler, mover el trabajo a procesos explícitos y asegurar outbox o cola durable, lease/idempotencia, observabilidad y parada ordenada.
4. **Desacoplar analytics:** sustituir el ORM compartido del dashboard por contratos de consulta/lecturas agregadas antes de desplegarlo fuera del backend.
5. **Completar patient_engagement:** sacar reserva y portal de los módulos clínicos, definir contratos de consentimiento, citas y documentos, y mantener autorización/tenancy en el servidor.
6. **Desplegar independientemente:** un servicio solo se considera extraído cuando tiene imagen/configuración y despliegue propios, dueño de persistencia, autenticación servicio-a-servicio, health/metrics/logs, pruebas de contrato y procedimiento de rollback. Usar gateway/strangler para conservar las rutas públicas existentes.

La composición de routers de esta entrega es el primer paso reversible, no equivale a completar las fases 2–6 ni a garantizar que cada add-on pueda vivir en su propio proceso.