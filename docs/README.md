# Documentación de Klinetrix

Documentación técnica y operativa del proyecto.

## Archivos

| Archivo | Descripción |
|---------|-------------|
| [SYSTEM_OVERVIEW.md](./SYSTEM_OVERVIEW.md) | Descripción general del sistema: arquitectura, rutas, endpoints |
| [WORKFLOWS.md](./WORKFLOWS.md) | Diagramas Mermaid de acceso, atención clínica, notificaciones y cobros de clínica/SaaS |
| [AUTHENTICATION.md](./AUTHENTICATION.md) | Flujo de autenticación: registro, login, roles, JWT |
| [GOOGLE_OAUTH_SETUP.md](./GOOGLE_OAUTH_SETUP.md) | Configuración opcional de Google OAuth, callback, vinculación explícita y pruebas |
| [POSTMARK_WEBHOOKS.md](./POSTMARK_WEBHOOKS.md) | Autenticación y tratamiento de entregas, rebotes y quejas de correo |
| [JITSI_INTEGRATION.md](./JITSI_INTEGRATION.md) | Configuración Jitsi solo para pruebas internas de soporte |
| [VIDEO_LIVEKIT_SELF_HOSTED.md](./VIDEO_LIVEKIT_SELF_HOSTED.md) | Configuración LiveKit solo para pruebas internas, red, privacidad y rollback |
| [LEGAL_RGPD.md](./LEGAL_RGPD.md) | Resumen técnico de cumplimiento RGPD/GDPR |
| [MAINTENANCE.md](./MAINTENANCE.md) | Guía de mantenimiento: backups, rotación de claves, troubleshooting |
| [ONBOARDING.md](./ONBOARDING.md) | Guía de onboarding para clientes (pública, enlazada desde la app) |
| [WHATSAPP_REMINDER.md](./WHATSAPP_REMINDER.md) | Documentación de recordatorios por WhatsApp |
| [ADDONS_CATALOG.md](./ADDONS_CATALOG.md) | Catálogo comercial vigente de add-ons, precios, alcance y restricciones |
| [BETA_PUBLICA_ROLLOUT.md](./BETA_PUBLICA_ROLLOUT.md) | Estado, límites y pendientes del rollout de la beta pública |

## Limpieza

En noviembre de 2026 se eliminaron archivos obsoletos duplicados por `auditoria_producto/`:
- `ARCHITECTURE_SEPARATION.md`, `INTEGRATION.md`, `PROXMOX_SETUP.md`
- `SAAS_MARKET_ANALYSIS.md`, `AXON_GAP_ANALYSIS.md`, `PRD_GAP_ANALYSIS.md`, `LAUNCH_PRIORITIES.md`
- `billing-system.*` (residuos de visual check)

La documentación de auditoría comercial vive en [`auditoria_producto/`](../auditoria_producto/).
