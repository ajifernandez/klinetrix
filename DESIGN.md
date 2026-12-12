# Reglas de diseño y desarrollo — Telemed

Este documento reúne las reglas que deben guiar los cambios de arquitectura y código. Describe el comportamiento que se debe preservar; no sustituye a la documentación funcional, a la matriz de permisos ni a las instrucciones operativas enlazadas abajo.

## Principios

- **Privacidad y seguridad primero.** Telemed maneja datos clínicos y personales: limita el acceso y la exposición a lo estrictamente necesario.
- **Aislamiento por clínica.** Toda lectura o escritura de datos de una clínica debe estar acotada al tenant activo que resolvió el backend.
- **Autorización en el servidor.** Ocultar una pantalla, botón o ruta en el frontend nunca sustituye la autenticación, los permisos ni las comprobaciones de tenant en la API.
- **Compatibilidad antes que conveniencia.** Hay instalaciones y datos existentes; los cambios de contrato o esquema deben considerar clientes, despliegues y registros heredados.
- **Cambios pequeños y verificables.** Reutiliza los patrones y componentes existentes; evita duplicar lógica, helpers o fuentes de verdad.

## Límites de la arquitectura

- El frontend está en `frontend/` (Next.js App Router, React y TypeScript); la API está en `backend/` (FastAPI, SQLAlchemy y Pydantic). Consulta los manifiestos para las versiones vigentes, no fijes versiones copiadas de documentación antigua.
- Mantén responsabilidades separadas: rutas HTTP en `backend/app/api/`, validación y contratos en `backend/app/schemas/`, persistencia en `backend/app/models/` y lógica reutilizable en `backend/app/services/`.
- Registra las rutas API en el router central `backend/app/api/api_v1.py` y configura la aplicación y su ciclo de vida en los puntos de entrada existentes; no montes routers o middleware paralelos sin una necesidad clara.
- En el frontend, conserva las páginas en `frontend/app/`, los componentes compartidos en `frontend/components/` y las utilidades transversales en `frontend/lib/`. Extiende los helpers existentes antes de crear alternativas.
- Los servicios e integraciones externas deben seguir separados de las vistas y rutas HTTP para que su comportamiento pueda probarse sin depender del proveedor real.

## Seguridad, permisos y datos clínicos

- Trata `backend/app/core/permissions.py` como la fuente de verdad de permisos del backend y mantén `PERMISSIONS.md` alineado cuando cambie la matriz o el catálogo de add-ons.
- Resuelve el tenant desde el contexto autenticado y validado por el servidor (membresía activa/JWT o un flujo de soporte explícitamente autorizado). No confíes en `X-Clinic-ID`, parámetros o datos del cliente para conceder acceso.
- Aplica autenticación, permiso requerido, pertenencia al tenant y estado del add-on en cada endpoint protegido. El gating visual del frontend es solo una mejora de experiencia.
- Mantén las rutas públicas explícitas y limitadas. Las excepciones de autenticación del portal del paciente no deben ampliar el acceso de otras rutas `/portal/*`.
- No registres tokens, secretos, contraseñas ni contenido clínico/PII en logs, mensajes de error, fixtures compartidos o documentación. Usa configuración de entorno para secretos; nunca los incluyas en Git ni en el bundle público del frontend.
- Conserva el cifrado existente de los campos personales protegidos y no cambies claves o formatos criptográficos sin un plan de migración, backup y validación específico.
- Las notas clínicas deben conservar su trazabilidad e integridad: las correcciones se representan mediante el flujo de rectificación existente, no sobrescribiendo o borrando silenciosamente el registro original.
- Valida y limita las entradas y salidas según el propósito de cada endpoint. Trata HTML, archivos, URLs de retorno, IDs de tenant y errores de proveedores como datos no confiables.
- Registra las acciones sensibles mediante los mecanismos de auditoría existentes, preservando el actor real y el contexto de acceso de soporte cuando corresponda.

## Contratos de API y persistencia

- Define y valida los contratos HTTP con los esquemas Pydantic existentes. Conserva códigos de estado y formatos de respuesta usados por los clientes; al cambiar un contrato, actualiza ambos lados y añade regresiones.
- Las llamadas frontend deben usar `frontend/lib/api.ts` (`api()`, `getApiBase()` y los helpers pertinentes) para mantener autenticación, renovación de sesión, `X-Workstation-ID`, manejo de errores y prefijo común.
- FastAPI está configurado con `redirect_slashes=False`. No dependas de redirecciones para compatibilidad de barras; usa `withSlash()` en el cliente y, cuando una ruta deba aceptar ambas formas, registra ambas variantes y prueba las dos. Las rutas públicas deben declarar ambas formas en el middleware si aplica.
- Persiste cambios de esquema mediante Alembic y considera compatibilidad con bases desplegadas que puedan tener historial de migraciones incompleto. Las rutas de compatibilidad de arranque deben ser idempotentes y aditivas; no reemplazan el diseño de una migración normal.
- Las migraciones deben poder ejecutarse en el orden soportado y preservar datos. No hagas cambios destructivos o irreversibles sin una estrategia explícita de transición, backup y recuperación.
- Las fechas de agenda se almacenan como `DateTime` sin zona representando UTC. Normaliza fechas con zona a UTC en el límite de la API antes de compararlas o persistirlas, y serializa la zona explícitamente para el cliente.

## Frontend y experiencia de usuario

- Sigue el diseño y los componentes compartidos de `frontend/components/ui/`; usa Tailwind y los tokens del tema existentes en lugar de introducir estilos o componentes paralelos sin motivo.
- Mantén las vistas adaptables a móvil y escritorio, navegables con teclado, con etiquetas y estados de carga, error y vacío comprensibles. No dependas solo del color para comunicar estados.
- Conserva el tema claro como predeterminado de primera visita y respeta la preferencia guardada del usuario; los cambios visuales no deben eliminar el tema oscuro ni sus preferencias.
- Protege las páginas privadas con el guard de rutas existente y mantén estrecha la lista de rutas públicas. Este guard mejora la navegación, pero nunca sustituye los controles del backend.
- Mantén textos, fechas y moneda coherentes con el idioma y formato del producto (`es-ES`, EUR donde corresponda); no codifiques rutas de backend de LAN ni URLs absolutas cuando existe el proxy común.
- En pantallas clínicas, prioriza la lectura, el contexto del paciente y la prevención de acciones accidentales. Los cambios en notas, agenda o pagos deben dejar claro qué se ha guardado y qué sigue pendiente.

## Pruebas y validación

- Añade pruebas de backend en `backend/tests/` para cambios de API, permisos, aislamiento de tenant, persistencia, integridad o migraciones. Incluye casos permitidos y denegados relevantes.
- Para cambios frontend, ejecuta al menos la comprobación de TypeScript (`cd frontend; npx tsc --noEmit`) y las pruebas Cypress pertinentes; usa `npm run build` cuando el cambio afecte compilación, rutas o renderizado.
- El flujo CI actual ejecuta pytest, TypeScript, Cypress con API simulada y análisis de secretos. Revisa `.github/workflows/ci.yml` para comandos vigentes.
- Cypress debe apuntar solo a `localhost` o a una red privada de pruebas. Usa fixtures de prueba aislados e identificables, elimina únicamente los datos creados por esa ejecución y comprueba que no se alteraron datos preexistentes.
- No hagas llamadas reales a Stripe, correo u otros proveedores desde pruebas E2E; usa `FakeGateway`, stubs o dobles de prueba. Nunca apuntes pruebas automatizadas a producción.
- No desactives, debilites ni elimines pruebas para hacer pasar un cambio. Si una comprobación no puede ejecutarse, indica exactamente cuál y por qué.

## Entrega y documentación

- Trabaja en una rama dedicada con nombre corto y descriptivo; la convención del repositorio para tareas de mantenimiento/documentación es `chore/telemed-<slug>`.
- Valida el cambio, crea un commit descriptivo, publica la rama y abre un PR hacia `main`, salvo que se indique otra base. No mezcles trabajo no relacionado ni integres el PR sin autorización explícita.
- Incluye en el PR un resumen del comportamiento, riesgos relevantes y pruebas ejecutadas. Mantén documentación como `PERMISSIONS.md`, `docs/` y `DEPLOY.md` sincronizada con los cambios que describa.
- No edites código directamente en el servidor ni despliegues una rama sin integrar. El procedimiento, backups, migraciones y verificaciones de producción están en [`DEPLOY.md`](DEPLOY.md); síguelo en lugar de improvisar comandos de despliegue.

## Fuentes relacionadas

- [Matriz de permisos y add-ons](PERMISSIONS.md)
- [Descripción general del sistema](docs/SYSTEM_OVERVIEW.md)
- [Autenticación](docs/AUTHENTICATION.md)
- [Privacidad y RGPD](docs/LEGAL_RGPD.md)
- [Reglas de despliegue](DEPLOY.md)
- [CI](.github/workflows/ci.yml)