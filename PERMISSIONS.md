# Matriz de permisos por rol

Fuente de verdad: `backend/app/core/permissions.py`

## Roles

| Rol | Descripción | Dashboard |
|-----|-------------|-----------|
| **superadmin** | Owner de la plataforma. Acceso total a todas las clínicas. | `/superadmin` |
| **owner** | Propietario de una clínica. Puede hacer todo dentro de su clínica. | `/admin` |
| **medical_admin** | Administrador médico. Gestiona personal, pacientes, consultas y auditoría. | `/admin` |
| **administration** | Administración/finanzas. Gestiona facturación, seguros y pacientes. | `/admin` |
| **reception** | Recepción. Gestiona citas y datos de pacientes. | `/admin` |
| **specialist** | Médico especialista. Atiende pacientes, ve su agenda y historial clínico. | `/doctor` |

---

## Tabla de permisos

Cada celda indica si el rol puede realizar la acción.

| Funcionalidad | Permiso | superadmin | owner | medical_admin | administration | reception | specialist |
|---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| **Pacientes** | | | | | | | |
| Ver pacientes | `patients.read` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Crear/editar pacientes | `patients.write` | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| **Historial clínico** | | | | | | | |
| Ver historial clínico | `clinical.read` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| Crear/editar registros clínicos | `clinical.write` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| **Consultas / Agenda** | | | | | | | |
| Gestionar agenda de la clínica | `consultations.manage` | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Ver propia agenda | `consultations.own` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| **Facturación clínica** *(incluida)* | | | | | | | |
| Ver facturación | `billing.view` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Gestionar facturación (cobros) | `billing.manage` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Ver liquidaciones de médicos | `settlements.view` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| **Seguros y servicios** | | | | | | | |
| Gestionar seguros | `insurance.manage` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Gestionar catálogo de servicios | `services.manage` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| **Personal** | | | | | | | |
| Gestionar personal | `staff.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Configuración** | | | | | | | |
| Gestionar configuración de clínica | `settings.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ver suscripción/plan | `subscription.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **RGPD y auditoría** | | | | | | | |
| Ver audit logs | `audit.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ver monitorización del sistema | `monitoring.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Plantillas clínicas** | | | | | | | |
| Gestionar plantillas clínicas | `templates.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| Configurar perfiles por especialidad | `settings.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |

---

## Add-ons (funcionalidades opcionales)

Algunas funcionalidades están gated hasta activarlas para la clínica. Durante los 14 días de trial solo se incluyen los add-ons activos y publicados. Los productos retirados o no publicados siguen bloqueados y no se pueden vender.

El superadmin gestiona el catálogo desde `/superadmin/addons`. Cada clínica puede activar los add-ons que necesite.

### Disponibles

| Add-on | Código | Precio | Modelo | Qué desbloquea |
|--------|--------|--------|--------|----------------|
| **Recordatorios WhatsApp** | `whatsapp_reminders` | 29€/mes + 0,06€/mensaje extra (300 incluidos) | Metered | Cuenta vinculada mediante QR y cola de envío en el servidor; usa automatización de WhatsApp Web, no la API oficial de Meta |
| **Reserva online** | `online_booking` | 19€/mes | Flat | Página pública `/booking?clinic=slug` con huecos libres |
| **Sala de espera virtual** | `waiting_room` | 19€/mes | Flat | Cola con posición y tiempo estimado (`/waiting-room`) |
| **Portal del paciente** | `patient_portal` | 39€/mes | Flat | Acceso por enlace: citas, recetas, documentos y facturas |
| **Resultados de laboratorio** | `lab_integration` | 49€/mes | Flat | Carga manual y recepción mediante API por clave de clínica; sin conectores preconfigurados |
| **Adjuntos de imagen clínica** | `medical_imaging` | 59€/mes | Flat | Imágenes PNG/JPG/WebP de hasta 4 MB; no es PACS ni visor DICOM |
| **Calendario iCal privado** | `calendar_sync` | 9€/mes | Flat | Feed privado, unidireccional y revocable para la agenda del profesional |
| **Exportación FHIR R4** | `fhir_export` | 49€/mes | Flat | Exportación unidireccional; no garantiza compatibilidad con receptores concretos |

### No disponible

| Complemento | Código | Estado |
|-------------|--------|--------|
| Videoconsulta | `video_consultation` | No disponible para contratación/trial hasta validar llamadas externas, audio, vídeo y reconexión |
| Firma electrónica | `e_signature` | En desarrollo; no se promete validez legal |

No se ofrece una pasarela de integración directa con aseguradoras ni hardware/tabletas de firma.

`patient_invoicing` no es un add-on: la facturación al paciente es funcionalidad base. La facturación/gestión manual de aseguradoras no implica conexión automática con sus sistemas.

## Perfiles por especialidad

Cada especialidad médica puede tener un **perfil visual diferente** en la ficha del paciente:

- El **owner** configura qué secciones muestra el resumen y qué campos incluye el formulario de notas clínicas para cada especialidad (`/admin/specialty-profiles`).
- El **médico** ve automáticamente el formulario adaptado a su especialidad al abrir la ficha de un paciente.
- Si no hay perfil configurado, se usa el layout por defecto.

---

## Permisos especiales del superadmin

El superadmin (`is_superuser=True`) tiene capacidades que van **más allá de la matriz**:

| Capacidad | Descripción |
|-----------|-------------|
| **Multi-tenencia** | Ve y gestiona todas las clínicas, no está limitado a una |
| **Emulación** | Puede emular cualquier usuario de cualquier clínica |
| **Gestión de planes** | Crear, editar y asignar planes configurados en el catálogo |
| **Gestión de add-ons** | Activar/desactivar add-ons por clínica |
| **Facturación de clínicas** | Ver y gestionar facturas de todas las clínicas |
| **Bypass de add-ons** | Accede a endpoints con add-on sin necesidad de que la clínica lo tenga activo |

---

## Notas

- **`admin` es alias de `medical_admin`** — se mantiene por compatibilidad con usuarios existentes.
- **`is_medical_professional`** — si un usuario tiene esta bandera, siempre conserva los permisos de `specialist` (lectura/escritura clínica, agenda propia, plantillas) independientemente de su rol.
- **Add-ons** — algunos endpoints requieren que la clínica tenga el add-on activo. El superadmin los bypass.
- **Escopado por clínica** — todos los roles excepto superadmin ven solo los datos de su `clinic_id`.
- **Owner → grant owner** — solo un owner existente o el superadmin puede asignar el rol owner a otro usuario.
- **Facturación al paciente** — funcionalidad base incluida, no se vende como add-on. La gestión manual de aseguradoras no equivale a una pasarela de integración directa.
- **Cobros vs Facturas** — Cobros (`/admin/payments`) = dinero que entra (efectivo, tarjeta, transferencia). Facturas (`/admin/invoices`) = documentos fiscales emitidos a aseguradoras o pacientes. Son entidades separadas que a veces van vinculadas.
