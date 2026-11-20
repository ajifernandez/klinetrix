# Usuarios de Demo

Todos los usuarios usan la contraseña **`Demo123!`**.

Se accede desde `/login` — el sistema redirige automáticamente al dashboard según el rol.

## Plataforma

| Email | Rol | Dashboard | Descripción |
|-------|-----|-----------|-------------|
| `agustinjf87@gmail.com` | **superadmin** | `/superadmin` | Owner de la plataforma, acceso total a todas las clínicas |

## Demo Clínica

| Email | Rol | Dashboard | Descripción |
|-------|-----|-----------|-------------|
| `owner.demo@telemed.es` | **owner** | `/admin` | Propietario de Demo Clínica, acceso completo |
| `admin.demo@telemed.es` | **medical_admin** | `/admin` | Admin médico, gestiona personal y pacientes |
| `recepcion.demo@telemed.es` | **reception** | `/admin` | Recepción, gestiona citas y datos básicos |
| `it.demo@telemed.es` | **it_admin** | `/it/medical-professionals` | IT admin, gestiona profesionales |
| `carlos.demo@telemed.es` | **specialist** | `/doctor` | Médico especialista |
| `beatrizjc87@gmail.com` | **specialist** | `/doctor` | Médico especialista |

## Estructura de roles por clínica

- **owner** — Propietario, acceso total a su clínica (pacientes, consultas, finanzas, prescripciones, historial, plantillas, monitorización, audit logs, sala de espera)
- **medical_admin** — Admin médico, gestiona personal, pacientes y consultas
- **it_admin** — IT, gestiona profesionales médicos (no accede a datos de pacientes)
- **specialist** — Médico especialista, atiende pacientes y consulta su agenda
- **reception** — Recepción, gestiona citas y datos básicos de pacientes
- **administration** — Administración, soporte de gestión

## Notas

- Los roles `specialist` NO ven datos financieros (Pagos, Ganancias) — depende del contrato entre owner y especialista.
- El superadmin puede emular cualquier usuario o clínica desde `/superadmin/impersonate`.
- Para crear más usuarios, usar el script `backend/create_admin_users.py` o los endpoints de admin.
