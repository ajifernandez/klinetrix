# Auditoría de producto Klinetrix

**Revisión documental:** 15 de diciembre de 2026.

Estos documentos resumen el producto y la oferta a partir del código y de la documentación del repositorio. No constituyen una auditoría de seguridad externa, una revisión jurídica ni una validación de mercado. Los informes detallados contienen material histórico; consulta la fecha y las advertencias de cada uno antes de reutilizarlo.

## Informes

| Documento | Alcance |
|---|---|
| [Resumen ejecutivo y viabilidad](./00_RESUMEN_EJECUTIVO_Y_VIABILIDAD.md) | Estado actual, límites de la evaluación y riesgos comerciales. |
| [Roles, permisos y QA](./01_AUDITORIA_ROLES_PERMISOS_Y_QA.md) | Matriz RBAC y hallazgos de seguridad pendientes o resueltos. |
| [Facturación y add-ons](./02_FACTURACION_Y_SISTEMA_ADDONS.md) | Modelo de facturación y catálogo técnico/comercial. |
| [Pricing y ventas](./03_ESTRATEGIA_PRICING_Y_VENTAS.md) | Tarifas, posicionamiento y condiciones para ventas. |
| [Landing page](./04_MEJORAS_LANDING_PAGE.md) | Revisión de conversión; las propuestas de copy antiguas no son texto aprobado. |
| [Plan de acción](./05_PLAN_DE_ACCION_EJECUTABLE.md) | Registro histórico de tareas, no roadmap vigente. |
| [Revisión visual Unslop](./06_REVISION_VISUAL_UNSLOP.md) | Auditoría estática de UX y hallazgos priorizados; no es un rediseño implementado. |

## Fuentes de referencia vigentes

- El catálogo público y los productos que se pueden ofrecer se documentan en [`docs/ADDONS_CATALOG.md`](../docs/ADDONS_CATALOG.md). A 12 de diciembre de 2026 enumera cuatro add-ons publicados; prevalece sobre tablas anteriores en estos informes.
- Los límites técnicos y el estado de la modularización se describen en [`docs/FEATURE_BOUNDARIES.md`](../docs/FEATURE_BOUNDARIES.md).
- Para presentaciones visuales, consulta el [dossier de producto](../docs/dossier-cliente/README.md); las capturas usan datos sintéticos y no demuestran integraciones externas en producción.

## Estado confirmado en esta revisión

- El límite de puestos simultáneos se aplica en backend mediante sesiones de navegador con lease renovable de cinco minutos. No es un contador de ordenadores físicos; los puestos facturables se configuran para cada clínica.
- La videoconsulta no figura en el catálogo comercial y no debe venderse ni anunciarse como add-on disponible.
- La emisión y gestión de recetas se retiró. El export RGPD puede conservar registros antiguos; eso no habilita la creación de recetas nuevas.
- El backend controla los pagos externos con `PAYMENTS_ENABLED` (predeterminado en código: `1`); confirmar que el entorno beta lo establece a `0` antes de ofrecer cobros.

Los precios, disponibilidad y claims comerciales pueden cambiar: verificar el catálogo del backend y las condiciones contractuales antes de publicar una oferta.