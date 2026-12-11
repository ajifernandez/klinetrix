# Cuentas profesionales en varias clínicas

## Modelo de identidad y acceso

Una persona mantiene una única cuenta global (email, contraseña y perfil). Cada relación con una clínica se almacena en `clinic_memberships`, con rol y estado independientes. El `clinic_id` legado en `users` se conserva como clínica inicial durante la transición; no debe usarse como fuente de autorización.

Las clínicas invitan por email desde **Administración → Equipo**. El enlace de un solo uso caduca en siete días. Si el email ya tiene cuenta, se añade la membresía a esa identidad y conserva sus credenciales; si es una cuenta nueva, la persona crea nombre y contraseña en el enlace.

Configura `PUBLIC_APP_URL` con la URL pública del frontend para que los enlaces de invitación apunten al dominio correcto.

## Cambio de clínica y aislamiento

El selector aparece en el encabezado si la cuenta tiene más de una membresía activa. La API solo acepta un `membership_id` que pertenezca al usuario autenticado; no confía en `X-Clinic-Id`. Al cambiar, el backend reserva un puesto en la clínica destino, liga los tokens a esa membresía y libera el puesto anterior en una operación de base de datos. Una clínica sin puestos disponibles no reemplaza el contexto actual.

Cada petición vuelve a comprobar que la membresía está activa. Desactivarla revoca las sesiones de puesto de esa clínica, pero no la cuenta ni las membresías de otros tenants. Los datos de pacientes, citas, facturación, auditoría y registros clínicos históricos siguen aislados por `clinic_id`; tener varias membresías no comparte historias clínicas.

La suscripción, add-ons, roles y cupos de profesionales se calculan por clínica. Los profesionales nominativos cuentan en cada clínica que los contrata; los puestos simultáneos se reservan por clínica y perfil de navegador.

## Migración y operación

- Aplicar la migración `add_clinic_memberships` antes de desplegar el frontend/API nuevos; copia `users.clinic_id`, rol y comisión actuales a la membresía inicial.
- Las nuevas cuentas con clínica reciben automáticamente su membresía inicial; las rutas existentes de login/refresh siguen usando esa relación inicial.
- Verificar `alembic heads` y aplicar `alembic upgrade head` en una copia/backup de la base antes de producción.
- Probar invitación de una cuenta existente, alta nueva, cambio de clínica, denegación de una membresía inactiva, revocación y separación de datos.
- No borrar una cuenta global al eliminar una clínica si tiene otras membresías; el script `clean_demo_data` conserva y reubica esos perfiles.