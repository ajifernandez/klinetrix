# Informe de ejecución Cypress E2E

**Fecha de actualización:** 2026-11-25
**Entorno:** Docker local, `http://localhost:8080`
**Estado:** suite completa aprobada tras corregir los bloqueos iniciales.

## Resultado más reciente

- Cypress: **5 specs, 13/13 pruebas aprobadas**, sin fallos ni omisiones.
- Regresiones focalizadas del flujo de tarjeta demo: **2/2 aprobadas**; no se contacta Stripe desde Cypress.
- `git diff --check` y compilación Python de los módulos modificados: aprobados.
- `npx tsc --noEmit` no estaba disponible en el entorno local porque TypeScript no estaba instalado; Cypress transpila y ejecuta los specs TypeScript.
- La suite completa de `backend/tests/test_clinic_ops.py` no se considera validada: una ejecución anterior tuvo fallos ajenos a estos cambios (fixtures de sesiones, SendGrid y expectativas RBAC desactualizadas).

## Bloqueos iniciales corregidos

| Hallazgo inicial | Corrección |
|---|---|
| `/contact` devolvía 404 pese a estar enlazada desde la landing. | Añadida `frontend/app/contact/page.tsx`. |
| `/status` intentaba acceder directamente a una IP de LAN. | Usa `getApiBase()` de `frontend/lib/api.ts` y el proxy de API configurado. |
| La base existente no tenía `users.is_demo`, lo que impedía preparar cuentas. | Añadida la columna a `ensure_columns()` y una prueba de migración de esquema. |
| Fechas con zona horaria podían fallar al compararse con columnas `datetime` sin zona. | La agenda normaliza las fechas entrantes a UTC sin zona antes de persistirlas y validar conflictos. |
| Los fixtures de demo usaban dominios `.invalid` y ciertos pacientes no tenían email. | Los datos de demo usan direcciones `example.com` y el schema admite email opcional. |
| Stripe rechazaba el intento de adjuntar una tarjeta usando datos de tarjeta sin tokenizar. | El endpoint demo usa `tok_visa` → PaymentMethod → SetupIntent confirmado, y rechaza claves live antes de crear cliente. |

## Limpieza y seguridad de datos

- El teardown elimina solo registros vinculados a cuentas/clínicas con el prefijo único `qa_e2e_<run-id>_`; no llama al reset global de Super Admin.
- Tras la ejecución E2E: **0 clínicas E2E**, **0 cuentas E2E**, **0 clínicas totales** y **1 usuario preexistente** preservado.
- Cypress utiliza `FakeGateway`; no envía correos ni realiza pagos reales.
- La configuración rechaza destinos públicos y solo permite localhost o direcciones IP privadas para evitar ejecutar la suite contra producción.

## Validación pendiente

- Ejecutar la suite completa de tests backend en un entorno con dependencias y fixtures configurados; resolver por separado los fallos históricos de `test_clinic_ops.py`.
- Confirmar el resultado del workflow GitHub Actions en el primer push, ya que el runner de CI no se ejecuta desde esta sesión local.