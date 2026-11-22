# Matriz de permisos por rol

Fuente de verdad: `backend/app/core/permissions.py`

## Roles

| Rol | Descripción | Dashboard |
|-----|-------------|-----------|
| **superadmin** | Owner de la plataforma. Acceso total a todas las clínicas. | `/superadmin` |
| **owner** | Propietario de una clínica. Puede hacer todo dentro de su clínica. | `/admin` |
| **medical_admin** | Administrador médico. Gestiona personal, pacientes, consultas y auditoría. | `/admin` |
| **administration** | Administración/finanzas. Gestiona facturación, seguros y pacientes. | `/admin` |
| **reception** | Recepción. Gestiona citas, datos de pacientes y facturación básica. | `/admin` |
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
| **Facturación** | | | | | | | |
| Ver facturación | `billing.view` | ✓ | ✓ | ✓ | ✓ | ✓ | ✗ |
| Gestionar facturación (cobros) | `billing.manage` | ✓ | ✓ | ✗ | ✓ | ✓ | ✗ |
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
| **Recetas electrónicas** | | | | | | | |
| Ver/crear recetas | `clinical.write` | ✗ | ✗ | ✗ | ✗ | ✗ | ✗ |
| *(Add-on no planificado aún — las clínicas usan recetas en papel)* | | | | | | | |
| **Plantillas clínicas** | | | | | | | |
| Gestionar plantillas clínicas | `templates.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| **Ganancias** | | | | | | | |
| Ver propias ganancias | `earnings.own` | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |

---

## Permisos especiales del superadmin

El superadmin (`is_superuser=True`) tiene capacidades que van **más allá de la matriz**:

| Capacidad | Descripción |
|-----------|-------------|
| **Multi-tenencia** | Ve y gestiona todas las clínicas, no está limitado a una |
| **Emulación** | Puede emular cualquier usuario de cualquier clínica |
| **Gestión de planes** | Crear, editar y asignar planes (Starter, Professional, Enterprise) |
| **Gestión de add-ons** | Activar/desactivar add-ons (WhatsApp, etc.) por clínica |
| **Facturación de clínicas** | Ver y gestionar facturas de todas las clínicas |
| **Bypass de add-ons** | Accede a endpoints con add-on sin necesidad de que la clínica lo tenga activo |

---

## Notas

- **`admin` es alias de `medical_admin`** — se mantiene por compatibilidad con usuarios existentes.
- **`is_medical_professional`** — si un usuario tiene esta bandera, siempre conserva los permisos de `specialist` (lectura/escritura clínica, agenda propia, plantillas) independientemente de su rol.
- **Add-ons** — algunos endpoints (ej. WhatsApp) requieren además que la clínica tenga el add-on activo. El superadmin los bypass.
- **Escopado por clínica** — todos los roles excepto superadmin ven solo los datos de su `clinic_id`.
- **Owner → grant owner** — solo un owner existente o el superadmin puede asignar el rol owner a otro usuario.
