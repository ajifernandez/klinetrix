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
| Gestionar configuración de clínica | `settings.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ver suscripción/plan | `subscription.view` | ✓ | ✓ | ✗ | ✗ | ✗ | ✗ |
| **RGPD y auditoría** | | | | | | | |
| Ver audit logs | `audit.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| Ver monitorización del sistema | `monitoring.view` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |
| **Plantillas clínicas** | | | | | | | |
| Gestionar plantillas clínicas | `templates.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✓ |
| Configurar perfiles por especialidad | `settings.manage` | ✓ | ✓ | ✓ | ✗ | ✗ | ✗ |

---

## Add-ons (funcionalidades opcionales)

Algunas funcionalidades están ocultas hasta que el superadmin las activa para una clínica concreta. Sin el add-on, la API devuelve 402 y el menú no muestra la opción.

El superadmin gestiona el catálogo desde `/superadmin/addons`. Cada clínica puede activar los add-ons que necesite.

### Disponibles

| Add-on | Código | Precio | Modelo | Qué desbloquea |
|--------|--------|--------|--------|----------------|
| **Recordatorios WhatsApp** | `whatsapp_reminders` | 29€/mes + 0,06€/mensaje extra (300 incluidos) | Metered | Checkbox en cada cita + página `/admin/whatsapp` para configurar el servicio |
| **Reserva online** | `online_booking` | 19€/mes | Flat | Página pública `/booking?clinic=slug` con huecos libres |
| **Sala de espera virtual** | `waiting_room` | 19€/mes | Flat | Cola con posición y tiempo estimado (`/waiting-room`) |
| **Videoconsulta** | `video_consultation` | 35€/mes + 0,03€/min extra (600 incluidos) | Metered | Citas de tipo vídeo con sala Jitsi integrada |
| **Portal del paciente** | `patient_portal` | 39€/mes | Flat | Acceso por enlace: citas, recetas, documentos y facturas |
| **Integración laboratorio** | `lab_integration` | 49€/mes | Flat | Pestaña *Analíticas* en la historia del paciente |
| **Imágenes médicas** | `medical_imaging` | 59€/mes | Flat | Pestaña *Imágenes* en la historia del paciente |
| **Sincronización calendario** | `calendar_sync` | 9€/mes por usuario | Per user | Enlace iCal privado de la agenda |
| **Exportación FHIR** | `fhir_export` | 49€/mes | Flat | Exportar paciente como Bundle FHIR R4 |
| **Facturación al paciente** | `patient_invoicing` | 19€/mes | Flat | Emitir facturas a pacientes privados con número fiscal, cadena hash VeriFactu y envío por email. Botón "Facturar y cobrar" en cada cita |

### Próximamente (roadmap)

| Add-on | Código | Precio estimado | Modelo | Descripción |
|--------|--------|-----------------|--------|-------------|
| **Pasarela de aseguradoras** | `insurer_gateway` | 59€/mes | Flat | Conexión directa con sociedades médicas para validar tarjeta y facturar automáticamente |
| **Firma biométrica** | `signature_pad` | 9€/mes por tableta | Per unit | Licencia por cada tableta de firma en recepción |
| **Firma electrónica** | `e_signature` | 19€/mes | Flat | Firma con validez legal de recetas, partes y consentimientos |

### Add-ons desactivados (no en catálogo)

| Funcionalidad | Estado | Notas |
|---------------|--------|-------|
| **Recetas electrónicas** | Desactivado | El backend existe pero está oculto tras add-on guard. Las clínicas hacen recetas en papel. Se activará como add-on cuando se decida. |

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
- **Facturación al paciente** — add-on `patient_invoicing` (19€/mes). Permite emitir facturas a pacientes privados. La facturación a aseguradoras funciona sin add-on. El superadmin puede activarlo desde `/superadmin/addons`.
- **Cobros vs Facturas** — Cobros (`/admin/payments`) = dinero que entra (efectivo, tarjeta, transferencia). Facturas (`/admin/invoices`) = documentos fiscales emitidos a aseguradoras o pacientes. Son entidades separadas que a veces van vinculadas.
