# RGPD/GDPR Compliance — Resumen Técnico

**Última actualización:** Noviembre 2026 (41 tareas documentadas)

---

## Overview

Este documento resume controles técnicos y funcionalidades relacionadas con privacidad; no constituye una certificación ni una conclusión de cumplimiento legal. La clínica debe revisar su rol, configuración, contratos y obligaciones con asesoría especializada.

---

## 1. Cifrado de Datos (Artículo 32)

### Cifrado en reposo

- **Algoritmo:** Fernet; no anunciar AES-256 como claim comercial sin validar la configuración criptográfica concreta.
- **Campos cifrados:**
  - Nombre completo del paciente
  - Email del paciente
  - Teléfono del paciente
- **Gestión de claves:** Clave de cifrado en variables de entorno, nunca en el repositorio.
- **Implementación:** Custom SQLAlchemy `TypeDecorator` para cifrado/descifrado automático.

```sql
-- Consulta directa a la BD muestra datos cifrados (ilegibles)
SELECT full_name, email, phone FROM patients LIMIT 1;
-- Retorna: gAAAAABf... (datos cifrados)
```

### Cifrado en tránsito

- **HTTPS/TLS:** Todas las comunicaciones cifradas vía SSL (Let's Encrypt).
- **Nginx:** Reverse proxy con TLS 1.2+ únicamente.
- **Jitsi Meet:** Video cifrado extremo a extremo (DTLS-SRTP).

---

## 2. Control de Acceso (Artículo 32)

- **Autenticación:** JWT con hashing bcrypt para contraseñas.
- **Autorización:** RBAC con 6 roles (superadmin, owner, medical_admin, doctor, recepcionista, paciente).
- **Sesiones:** Tokens JWT con expiración de 30 minutos.
- **Rate limiting:** Máximo 10 intentos fallidos por hora por IP en login.
- **Aislamiento multi-tenant:** Middleware garantiza que cada clínica solo accede a sus propios datos.
- **Audit log:** Registro de acciones implementadas con filtros; la cobertura de todos los accesos sensibles no está acreditada.

---

## 3. Minimización de Datos (Artículo 5)

- Solo se recogen datos esenciales del paciente.
- Sin tracking ni analytics innecesarios.
- Política de retención configurable.

---

## 4. Derecho de Portabilidad (Artículo 20) — Export ZIP

**Endpoint:** `GET /api/v1/rgpd/patient/{patient_id}/export-zip`

Se genera un archivo ZIP descargable con datos disponibles estructurados en 8 secciones:

1. **Paciente** — datos personales en JSON
2. **Consultas** — lista de consultas con PDFs individuales
3. **Historia clínica** — registros clínicos con PDF
4. **Recetas** — recetas electrónicas con PDFs individuales
5. **Facturas** — datos en JSON
6. **Consentimientos** — lista de consentimientos
7. **Seguros** — pólizas asociadas
8. **Pagos** — historial de pagos

**Autorización:** El propio paciente o staff con permiso `clinical.read`.

**Audit log:** Cada exportación se registra con acción `EXPORT_DATA_ZIP`.

**Resiliencia:** Si la generación de algún PDF falla (ej. weasyprint no disponible), el ZIP se genera con el resto de archivos — no falla completamente.

---

## 5. Derecho al Olvido (Artículo 17) — Borrado en Dos Pasos

Para evitar borrados accidentales, el borrado de un paciente requiere **confirmación en dos pasos**:

### Paso 1: Solicitar borrado

**Endpoint:** `POST /api/v1/rgpd/patient/{id}/delete/request`

- Genera un token seguro (`secrets.token_urlsafe(32)`) con expiry de 15 minutos.
- Solo accesible por owner, medical_admin o superuser.
- El token se almacena en RedisStore (o memoria con fallback).

### Paso 2: Confirmar borrado

**Endpoint:** `DELETE /api/v1/rgpd/patient/{id}/delete/confirm`

- Consume el token (uso único, `.pop()`).
- Valida expiry, patient_id match y autorización.
- Ejecuta `_anonymize_patient()`:
  - Anonimiza paciente, consultas, historias clínicas.
  - Revoca consentimientos activos.
  - Rehash de cadena de integridad.

**Atajo directo:** `DELETE /api/v1/rgpd/forget/{patient_id}` preservado con WARNING en docstring.

---

## 6. Consentimiento Explícito (Artículo 9)

**Validación obligatoria:** Antes de crear una historia clínica, la API verifica que el paciente tenga un consentimiento activo. Si no lo tiene, devuelve `403 Forbidden`.

**Endpoint de verificación:** `GET /api/v1/rgpd/patient/{id}/consent-status`

Permite verificar el estado del consentimiento antes de intentar crear un registro clínico.

---

## 7. Registro de Procesamiento de Datos (Artículo 30)

**Modelo:** `DataProcessingRegister` con todos los campos del Art. 30 RGPD.

**Endpoints CRUD:** Solo accesibles por superadmin/it_admin.

**Panel:** `/superadmin/dpo-register` con:
- Estadísticas de registros
- Lista expandible de actividades de procesamiento
- Formulario modal para crear/editar
- Botón de revisión anual

Permite cumplir con el Art. 30 RGPD de forma demostrable ante la AEPD.

---

## 8. Páginas Legales Públicas

### Política de Privacidad (`/privacidad`)

9 secciones RGPD completas:
1. Responsable del tratamiento
2. Datos recogidos
3. Base legal
4. Subresponsables
5. Medidas de seguridad
6. Conservación de datos
7. Derechos del interesado
8. Cookies
9. Modificaciones

### Términos y Condiciones (`/terminos`)

14 secciones:
1. Partes
2. Servicio
3. Registro
4. Trial
5. Pagos
6. Obligaciones
7. Propiedad intelectual
8. Protección de datos
9. SLA
10. Limitación de responsabilidad
11. Modificaciones
12. Resolución
13. Legislación aplicable
14. Contacto

### Banner de Cookies

Con persistencia en `localStorage` — el usuario puede aceptar o rechazar cookies no esenciales.

---

## 9. Notificación de Breaches (Artículo 33)

### Logging y Monitorización

- Se registran acciones implementadas en el audit log; la cobertura de todos los accesos a datos de pacientes no está acreditada.
- Intentos de autenticación fallidos se trackean con rate limiting.
- Alertas automáticas para actividad sospechosa (a partir del intento 8/10).

### Proceso de Respuesta a Incidentes

1. Detectar breach vía monitoring o audit log.
2. Aislar sistemas afectados.
3. Evaluar alcance del breach.
4. Notificar a autoridades en 72 horas (según RGPD).
5. Notificar a pacientes afectados.

---

## 10. Acuerdos de Procesamiento de Datos (Artículo 28)

### Terceros Procesadores

| Proveedor | Uso | Cumplimiento |
|-----------|-----|-------------|
| **Stripe** | Procesamiento de pagos | PCI-DSS compliant |
| **Postmark/SMTP** | Envío de emails | GDPR compliant |
| **Jitsi Meet** | Videoconferencia | Auto-hospedado (opción) |
| **Cloudflare** | Turnstile CAPTCHA | GDPR compliant |

Verificar que existe un DPA firmado y vigente para cada proveedor antes de producción; esta lista no acredita que estén firmados.

---

## 11. Privacy by Design (Artículo 25)

### Medidas Técnicas

- Cifrado activado por defecto.
- Sin PII en logs ni mensajes de error.
- Configuración segura por defecto.
- Auditorías de seguridad regulares.

---

## 12. Retención de Datos

### Política

- Registros de pacientes activos: retenidos indefinidamente (necesidad médica).
- Pacientes inactivos (>2 años): marcados para revisión.
- Pacientes borrados: anonimización inmediata.

---

## 13. Audit Trail

El audit log registra acciones sensibles instrumentadas; no se garantiza que cubra todos los accesos:

```json
{
  "timestamp": "2026-11-23T10:30:00Z",
  "user_id": 1,
  "action": "VIEW_PATIENT",
  "patient_id": 42,
  "ip_address": "192.168.1.100",
  "resource_type": "patient",
  "details": "..."
}
```

**Filtros disponibles:** Por acción, recurso, fecha.

**Panel:** `/admin/audit-logs` con stats y filtros dinámicos.

---

## Checklist de Cumplimiento

- [x] Campos PII seleccionados cifrados con Fernet (revisar gestión de claves antes de producción)
- [x] Datos cifrados en tránsito (TLS 1.2+)
- [x] Control de acceso (JWT + RBAC + multi-tenant)
- [x] Derecho al olvido implementado (borrado en dos pasos)
- [x] Portabilidad de datos implementada (export ZIP completo)
- [x] Registro de acciones instrumentadas con filtros (cobertura parcial; no auditoría exhaustiva)
- [x] Consentimiento explícito antes de tratamiento
- [x] Registro DPO (Art. 30 RGPD)
- [x] Política de privacidad publicada (9 secciones)
- [x] Términos y condiciones publicados (14 secciones)
- [x] Banner de cookies con persistencia
- [x] Rate limiting en login
- [x] Protección anti-bot en signup (Turnstile)
- [x] OpenAPI docs deshabilitadas en producción

---

## Recomendaciones para DPO

1. **Auditorías regulares:** Revisión trimestral de seguridad.
2. **Pentesting:** Evaluación externa anual.
3. **Formación:** Asegurar que todos los usuarios entiendan las obligaciones RGPD.
4. **Actualización de políticas:** Revisar política de privacidad anualmente.
5. **Rotación de claves:** Rotar claves de cifrado anualmente (ver MAINTENANCE.md).
6. **Registro DPO:** Mantener actualizado el registro de procesamiento de datos.

---

## Contacto

Para consultas relacionadas con RGPD:

- **Responsable del tratamiento:** [Nombre de la empresa]
- **DPO Email:** dpo@telemed.es
- **Contacto técnico:** admin@telemed.es

---

**Última actualización:** Noviembre 2026  
**Versión:** 2.0
