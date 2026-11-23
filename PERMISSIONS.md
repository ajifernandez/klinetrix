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
| **Facturación** *(add-on)* | | | | | | | |
| Ver facturación | `billing.view` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Gestionar facturación (cobros) | `billing.manage` | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |
| Ver liquidaciones de médicos | `settlements.view` | ✓ | ✓ | ✗ | ✓ | ✗ | ✗ |
| **Seguros y servicios** | | | | | | | |
| Gestionar seguros | `insurance.manage` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| Gestionar catálogo de servicios | `services.manage` | ✓ | ✓ | ✓ | ✓ | ✗ | ✗ |
| **Personal** | | | | | | | |
| Gestionar personal | `staff.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Configuración** | | | | | | | |
| Gestionar configuración de clínica | `settings.manage` | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| Ver suscripción/plan | `subscription.view` | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| **RGPD y auditoría** | | | | | | | |
| Ver audit logs | `audit.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ver monitorización del sistema | `monitoring.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Plantillas clínicas** | | | | | | | |
| Gestionar plantillas clínicas | `templates.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| **Perfiles por especialidad** | | | | | | | |
| Configurar perfiles de especialidad | `settings.manage` | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |

---

## Add-ons (funcionalidades opcionales)

Algunas funcionalidades están ocultas hasta que el superadmin las activa para una clínica concreta. Sin el add-on, la API devuelve 402 y el menú no muestra la opción.

| Add-on | Código | Qué desbloquea | Estado |
|--------|--------|----------------|--------|
| **Recordatorios WhatsApp** | `whatsapp_reminders` | Checkbox 💬 en cada cita + página `/admin/whatsapp` para configurar el servicio | ✓ Disponible |
| **Reserva online** | `online_booking` | Página pública `/booking?clinic=slug` con huecos libres | ✓ Disponible |
| **Sala de espera virtual** | `waiting_room` | Cola con posición y tiempo estimado (`/waiting-room`) | ✓ Disponible |
| **Portal del paciente** | `patient_portal` | Acceso por enlace: citas, recetas, documentos y facturas | ✓ Disponible |
| **Videoconsulta** | `video_consultation` | Citas de tipo vídeo con sala Jitsi | ✓ Disponible |
| **Integración laboratorio** | `lab_integration` | Pestaña *Analíticas* en la historia del paciente | ✓ Disponible |
| **Imágenes médicas** | `medical_imaging` | Pestaña *Imágenes* en la historia del paciente | ✓ Disponible |
| **Sincronización calendario** | `calendar_sync` | Enlace iCal privado de la agenda | ✓ Disponible |
| **Exportación FHIR** | `fhir_export` | Exportar paciente como Bundle FHIR R4 | ✓ Disponible |
| **Recetas electrónicas** | `prescriptions` | Pestaña *Recetas* en la historia + crear recetas | ✗ No planificado |
| **Facturación al paciente** | `patient_billing` | Facturar consultas a pacientes, bonos, email de factura | ✗ No planificado |
| **Firma electrónica** | `e_signature` | Requiere proveedor externo | ✗ Próximamente |

---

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
| **Gestión de planes** | Crear, editar y asignar planes (Starter, Professional, Enterprise) |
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
- **Facturación al paciente** — la clínica NO genera facturas a pacientes por defecto. Esta funcionalidad se mantiene como add-on desactivado hasta que se decida activarla.
