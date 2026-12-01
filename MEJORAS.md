# Propuestas de Mejora — Telemed

> ⚠️ **Documento histórico (19/11/2026).** Varias propuestas ya están implementadas (multi-tenencia por clínica, RGPD/borrado/exportación, portal, WhatsApp, planes y add-ons) y la descripción de "mono-tenante" ya no es cierta. Para el estado actual ver `docs/SYSTEM_OVERVIEW.md` y `docs/LEGAL_RGPD.md`.

> Fecha: 2026-11-19
> Stack: FastAPI + Next.js 14 + PostgreSQL + Jitsi Meet + Stripe + SendGrid
> Estado: Plataforma completa con ~3000 LOC backend + 25 páginas frontend
> Potencial comercial: **Alto** — es el proyecto más maduro y completo

---

## Resumen ejecutivo

Telemed es una plataforma de telemedicina completa con videoconsultas, historial clínico, pagos y gestión de citas. Es el proyecto con mayor potencial para comercializar rápidamente a clínicas SMB, pero necesita mejoras en UX, multi-tenencia y cumplimiento legal antes de vender.

---

## 1. Multi-tenencia y branding por clínica (Prioridad: Alta)

**Problema**: La plataforma es mono-tenante. Cada clínica necesitaría su propio despliegue completo.

### 1.1 Modo multi-tenant

Añadir soporte para múltiples clínicas en un mismo despliegue:

- Tabla `Clinic` con configuración por clínica (nombre, logo, colores, dominio)
- Middleware que detecta la clínica por subdominio (`clinicaX.telemed.app`) o ruta
- Aislamiento de datos entre clínicas a nivel de consulta (tenant_id en todos los modelos)
- Panel de administración global para el operador (ti)

### 1.2 Branding personalizable

Cada clínica configura:

```json
{
  "nombre": "Clínica San José",
  "logo": "/uploads/clinica-san-jose/logo.png",
  "colorPrimario": "#2b6cb0",
  "colorSecundario": "#e2e8f0",
  "dominioPersonalizado": "www.clinicasanjose.es"
}
```

El frontend lee estas variables y personaliza landing page, login, y emails.

### 1.3 Dominios personalizados

Soporte para que cada clínica use su propio dominio con TLS automático vía Nginx + Certbot.

---

## 2. Cumplimiento legal y RGPD (Prioridad: Alta)

**Problema**: Hay cifrado de campos de paciente, pero faltan varias obligaciones RGPD para vender en España/EU.

### 2.1 Registro de auditoría completo

- Quién accede a qué historial clínico y cuándo
- Exportación de logs de acceso por paciente (derecho de información)
- Retención configurable de logs

### 2.2 Consentimiento explícito del paciente

- Checkbox de consentimiento RGPD antes de la primera consulta
- Almacenamiento del consentimiento con timestamp y versión del texto
- Capacidad de revocar consentimiento

### 2.3 Derecho al olvido y portabilidad

- Endpoint para eliminar todos los datos de un paciente
- Exportación de datos en formato estándar (FHIR si es posible)

### 2.4 Política de privacidad y términos visibles

- Páginas de privacidad y términos en el frontend
- Banner de cookies en la landing page

### 2.5 Cifrado en tránsito obligatorio

- Forzar HTTPS en todas las rutas
- Certificados TLS automáticos

---

## 3. Experiencia de paciente (Prioridad: Alta)

**Problema**: El flujo de reserva y consulta del paciente necesita ser más intuitivo para no asustar a usuarios no técnicos.

### 3.1 Landing page configurable

Cada clínica personaliza la página de inicio con sus servicios, horarios y equipo médico.

### 3.2 Flujo de reserva simplificado

- Reducir pasos de reserva a máximo 3: elegir doctor → elegir hora → confirmar
- Confirmación por email con enlace directo a la sala de video
- Estado de la reserva visible (confirmada, en espera, completada)

### 3.3 Sala de espera virtual

- El paciente entra a una sala de espera antes de que el doctor acepte
- Notificación al doctor cuando hay pacientes en espera
- Estimación de tiempo de espera

### 3.4 Recordatorios automáticos

- Email 24h antes de la consulta
- SMS/WhatsApp el día de la consulta (integrar con whatsapp-reminder)
- Opción de reprogramar desde el recordatorio

---

## 4. Funcionalidades clínicas (Prioridad: Media-Alta)

**Problema**: El historial clínico es funcional pero limitado para uso diario real.

### 4.1 Prescripciones

- Generar recetas electrónicas desde la consulta
- Plantillas de medicamentos frecuentes
- Exportar receta en PDF con firma del doctor

### 4.2 Partes y certificados

- Generar partes de baja, certificados de asistencia, informes médicos
- Plantillas configurables por clínica
- Firma digital del profesional

### 4.3 Integración con laboratorios

- Pedir analíticas desde la plataforma
- Recibir resultados por webhook o importación
- Visualizar tendencias de parámetros (glucosa, colesterol, etc.)

### 4.4 Agenda compartida

- Secretaría puede gestionar la agenda de varios doctores
- Bloqueo de franjas horarias (comidas, guardias, etc.)
- Colores por tipo de consulta (nueva, seguimiento, urgente)

### 4.5 Historial de medicación

- Lista de medicamentos actuales del paciente
- Alertas de interacciones medicamentosas básicas
- Historial de cambios de medicación

---

## 5. Pagos y facturación (Prioridad: Media)

**Problema**: Stripe está integrado pero la facturación es básica.

### 5.1 Facturación automática

- Generar factura PDF tras el pago
- Envío automático de factura por email
- Registro de facturas en el panel admin

### 5.2 Múltiples métodos de pago

- Tarjeta (Stripe) ✓
- Bizum (vía Redsys o similar)
- Pago en consulta para clínicas que prefieren efectivo

### 5.3 Tarifas por especialidad

- Configurar precios diferentes por tipo de consulta
- Descuentos por paquete de consultas
- Primera consulta gratuita como opción

### 5.4 Seguros y copagos

- Registrar seguro del paciente
- Calcular copago vs. cobertura
- Generar parte para presentación a mutuas

---

## 6. Infraestructura y despliegue (Prioridad: Media)

**Problema**: El despliegue actual requiere conocimientos técnicos.

### 6.1 Despliegue SaaS

- Ofrecer versión en la nube gestionada
- Onboarding automático: el doctor se registra, configura su clínica y empieza
- Sin necesidad de Docker ni servidor propio

### 6.2 Backup automático

- Backup diario de la base de datos
- Retención configurable (7, 30, 90 días)
- Restauración con un clic

### 6.3 Monitorización

- Alertas de caídas (UptimeRobot, Healthchecks.io)
- Métricas de uso (consultas/día, tiempo medio de video, etc.)
- Logs centralizados

### 6.4 Escalabilidad

- Separar Jitsi en infraestructura dedicada
- Auto-scaling del backend según carga
- CDN para el frontend

---

## 7. Integraciones (Prioridad: Media)

### 7.1 WhatsApp Reminder

Integrar el recordatorio de citas de whatsapp-reminder como módulo dentro de Telemed.

### 7.2 Calendarios externos — funcionalidades futuras

- Sincronización bidireccional con Google Calendar (no implementada)
- Feed iCal privado y unidireccional para agenda profesional (implementado como add-on)

### 7.3 Firmas electrónicas

- Integración con Firmas.es o similar para documentos con validez legal

### 7.4 Interoperabilidad sanitaria

- Exportar datos en formato FHIR para interoperabilidad
- Conectar con sistemas de historia clínica regional (HCS)

---

## 8. Roadmap sugerido para comercialización

| Fase | Entregable | Tiempo estimado | Estado |
|------|-----------|-----------------|--------|
| **Fase 1** | Plataforma base (video, historial, pagos, citas) | ✓ | Completado |
| **Fase 2** | Arquitectura SaaS (multi-tenencia, planes, billing) | ✓ | Completado (Nov 2026) |
| **Fase 3** | RGPD + sala de espera + prescripciones + recordatorios + seguros + monitorización | ✓ | Completado (Nov 2026) |
| **Fase 4** | Roles y permisos por rol, aislamiento por clínica, UI unificada, facturación de la clínica (facturas, aseguradoras, tarifas, liquidaciones), add-ons y facturación de plataforma, recordatorios automáticos | ✓ | Completado (Nov 2026) |
| **Fase 5** | Agenda semanal, facturación SaaS tipo Plytix, autofacturas, documentos clínicos, portal del paciente, laboratorios, imagen, FHIR, iCal, backup, cadena de hash de facturas | ✓ | Completado (Nov 2026) |
| **Fase 6** | Plan gratuito + alta autoservicio, ofertas por clínica (líneas descuento/cargo), bonos, primera visita gratis, factura por email, página pública de la clínica | ✓ | Completado (Nov 2026) |
| **Pendiente** | Envío VeriFactu a la AEAT, firma electrónica cualificada (en desarrollo), pasarela de aseguradoras (no ofrecer hasta cartera importante y decisión explícita), escalabilidad (separar servicios) | Pendiente | |

### Fase 3 — Detalles implementados

**RGPD (Sección 2):**
- ✓ Registro de auditoría completo (AuditLog model + service + API)
- ✓ Consentimiento explícito del paciente (PatientConsent model + API)
- ✓ Derecho al olvido y portabilidad (anonymization + data export endpoints)

**Sala de espera virtual (Sección 3.3):**
- ✓ Estado WAITING en ConsultationStatus
- ✓ API de gestión de cola (join, accept, leave, queue status)
- ✓ Página frontend con posición en cola y tiempo estimado

**Prescripciones (Sección 4.1):**
- ✓ Modelo Prescription + PrescriptionItem
- ✓ API para crear, listar y cancelar recetas
- ✓ Vinculación a consultas y pacientes

**Recordatorios automáticos (Sección 3.4):**
- ✓ Servicio de recordatorio por email 24h antes
- ✓ Integración con WhatsApp (opcional, vía whatsapp-reminder)
- ✓ Recordatorio 1h antes con urgencia

**Seguros y copagos (Sección 5.4):**
- ✓ Modelo Insurance con cobertura y copago
- ✓ Cálculo de copago vs cobertura

**Monitorización (Sección 6.3):**
- ✓ Health check endpoint público
- ✓ Métricas de uso (consultas/día, duración media, etc.)
- ✓ Resumen de uso por período

---

## Estimación de esfuerzo total

- **Fase 1-3 completadas**: Plataforma funcional con RGPD, prescripciones, recordatorios
- **Producto competitivo (V1.5)**: ~4 semanas más (agenda compartida, facturación PDF, backup)
- **Producto maduro (V2.0)**: ~8 semanas más (laboratorios, FHIR, escalabilidad)
