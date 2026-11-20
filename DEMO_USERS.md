# Usuarios de Demo

Todos los usuarios usan la contraseña **`Demo123!`**. Se entra por `/login`: el sistema redirige según el rol y
**el menú lateral se construye con los permisos del rol** (todas las pantallas comparten el mismo layout).

## Plataforma (nosotros)

| Email | Rol | Home | Qué ve |
|-------|-----|------|--------|
| `agustinjf87@gmail.com` | **superadmin** | `/superadmin` | Resumen y MRR por clínica, Facturación a clínicas, Catálogo de add-ons, Emulación. Activa add-ons y planes por clínica en `/superadmin/clinics/{id}`. |

## Demo Clínica

| Email | Rol | Home | Qué ve |
|-------|-----|------|--------|
| `owner.demo@telemed.es` | **owner** | `/admin` | Todo: facturas, cobros, aseguradoras, tarifas, liquidaciones, equipo, datos de clínica, suscripción, auditoría, monitorización |
| `admin.demo@telemed.es` | **medical_admin** | `/admin` | Equipo, pacientes, historias, recetas, auditoría, monitorización, aseguradoras/tarifas |
| `recepcion.demo@telemed.es` | **reception** | `/admin` | Citas, pacientes (seguros y consentimientos), facturas y cobros en mostrador |
| `carlos.demo@telemed.es` | **specialist** | `/doctor` | Su agenda, historias clínicas, recetas, plantillas, ganancias |
| `beatrizjc87@gmail.com` | **specialist** | `/doctor` | Ídem |

Rol **administration** (no sembrado): facturación, cobros, aseguradoras, tarifas y liquidaciones; sin acceso clínico.

## Matriz de permisos

Definida en `backend/app/core/permissions.py` (única fuente de verdad; `/auth/me` la devuelve al frontend).

| Permiso | owner | medical_admin | administration | reception | specialist |
|---|:-:|:-:|:-:|:-:|:-:|
| patients.read / write | ✓ | ✓ | ✓ | ✓ | read |
| clinical.read / write (historia, recetas) | ✓ | ✓ | – | – | ✓ |
| consultations.manage (agenda de la clínica) | ✓ | ✓ | ✓ | ✓ | – |
| consultations.own (su agenda) | ✓ | ✓ | – | – | ✓ |
| billing.view / manage (facturas, cobros) | ✓ | view | ✓ | ✓ | – |
| settlements.view (liquidación a médicos) | ✓ | – | ✓ | – | – |
| insurance.manage / services.manage | ✓ | ✓ | ✓ | – | – |
| staff.manage / settings.manage / subscription.view | ✓ | staff | – | – | – |
| audit.view / monitoring.view | ✓ | ✓ | – | – | – |
| earnings.own (sus ganancias) | ✓ | – | – | – | ✓ |

Aislamiento: toda consulta se filtra por `clinic_id` del usuario; acceder por id al dato de otra clínica devuelve 404.

## Add-ons (solo para las clínicas que indiquemos)

1. `/superadmin/addons` → catálogo (código, precio, fijo por clínica o por usuario). Para vender uno nuevo basta una fila nueva.
2. `/superadmin/clinics/{id}` → interruptor por clínica (+ precio pactado opcional).
3. Código gated con `require_addon("codigo")` (backend) y `addon` en `lib/nav.ts` (menú). Sin el add-on: API 402 y sin menú.
4. Ya incluido: **whatsapp_reminders** (recordatorios 24 h / 1 h vía la app `whatsapp-reminder`; config por clínica en `/admin/whatsapp`).

## Facturación (dos niveles)

* **La clínica → pacientes/aseguradoras/médicos:** `/admin/invoices` (numeración `F-2026-0001`, split aseguradora/copago, imprimir/PDF), `/admin/payments`, `/admin/insurers` (liquidación por mutua), `/admin/settlements` (% de cada médico, CSV).
* **Nosotros → clínica:** plan base + asientos (usuarios activos sobre los incluidos) + consultas/médicos extra + add-ons. Estimación en vivo en `/admin/subscription`; facturas mensuales en `/superadmin/billing`; MRR por clínica en `/superadmin`.

## Notas

- Usuarios nuevos: `/admin/personal` (devuelve contraseña temporal; cambio obligatorio en el primer acceso en `/change-password`).
- El superadmin puede emular cualquier usuario o clínica desde `/superadmin/impersonate`.
- Reservas públicas por clínica: `/booking?clinic=<slug>`.
