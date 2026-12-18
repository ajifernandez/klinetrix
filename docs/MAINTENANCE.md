# Guía de Mantenimiento — Klinetrix

**Última actualización:** Noviembre 2026

---

## Backups de Base de Datos

### Backups Automáticos

El servicio `backup` (imagen `prodrigestivill/postgres-backup-local`) hace un `pg_dump` diario de PostgreSQL:

- **Ubicación:** `./backups` del stack (`BACKUP_DIR` para cambiar la ruta).
- **Retención:** 7 diarios, 4 semanales, 6 mensuales.

```bash
# Ver copias
ls -lh /mnt/pool/stacks/klinetrix/backups/daily/

# Restaurar (PARAR el backend antes)
docker compose stop backend
gunzip -c backups/daily/telemed_db-YYYYMMDD.sql.gz | docker exec -i telemed_db psql -U telemed_user -d telemed_db
docker compose start backend
```

### Backup Manual Encriptado

```bash
make backup
```

Crea un backup encriptado en `backups/` con el formato:
```
db_backup_YYYY-MM-DD_HH-MM-SS.sql.gz.enc
```

### Restaurar Backup Encriptado

```bash
# Desencriptar y descomprimir
openssl enc -d -aes-256-cbc -in backups/db_backup_2024-01-15_10-30-00.sql.gz.enc \
  -pass pass:YOUR_SECRET_KEY | gunzip > restore.sql

# Detener la plataforma
make down

# Restaurar
docker exec -i telemed_db psql -U telemed_user telemed_db < restore.sql

# Reiniciar
make deploy
```

> **Importante:** Los datos de pacientes van cifrados dentro de la base de datos. La copia es inútil sin `ENCRYPTION_KEY` — guárdala **aparte** (no dentro de la misma carpeta de backups).

---

## Rotación de Claves

### Rotar Claves de Stripe

1. Acceder a Stripe Dashboard.
2. Generar nuevas claves API.
3. Actualizar `.env`:
   ```bash
   STRIPE_SECRET_KEY=sk_live_NEW_KEY
   STRIPE_WEBHOOK_SECRET=whsec_NEW_SECRET
   ```
4. Reiniciar backend:
   ```bash
   docker compose -f compose.yaml restart backend
   ```

### Rotar Claves de Email

1. Crear nueva API key en Postmark o configurar SMTP nuevo.
2. Actualizar `.env`:
   ```bash
   POSTMARK_TOKEN=new_token
   # o
   SMTP_HOST=...
   SMTP_PASSWORD=...
   ```
3. Reiniciar backend.

### Rotar Clave de Cifrado (CRÍTICO)

> [!CAUTION]
> Rotar la clave de cifrado requiere re-cifrar todos los datos de pacientes. Operación de alto riesgo.

**Procedimiento:**
1. Crear backup: `make backup`
2. Crear script Python para descifrar con la clave vieja y re-cifrar con la nueva.
3. Probar exhaustivamente en entorno staging primero.
4. Programar ventana de mantenimiento.
5. Ejecutar script de migración.
6. Actualizar `.env` con nueva `ENCRYPTION_KEY`.
7. Reiniciar todos los servicios.

---

## Redis

### Configuración

Redis es **opcional** y **`compose.yaml` no incluye ningún servicio Redis**: sin `REDIS_URL` los contadores viven en la memoria de cada proceso (se pierden al reiniciar y no se comparten entre réplicas). Para usarlo, levanta tu propio Redis y apunta `REDIS_URL` a él.

```bash
# En .env
REDIS_URL=redis://localhost:6379/0
```

### Qué usa Redis

- **Rate limiting** de login (contadores con TTL).
- **Tokens de borrado RGPD** (consume-una-vez con expiry).
- **Idempotencia de webhooks Stripe** (sets).
- **Panel de emails pendientes** (listas).

### Fallback

Sin Redis configurado, el sistema cae automáticamente a memoria del proceso — cero breaking changes.

### Verificar Redis

```bash
# Conectar a tu Redis (el contenedor no viene en compose.yaml; ajusta el nombre)
docker exec -it <tu-contenedor-redis> redis-cli

# Ver claves del namespace técnico legado
KEYS telemed:*

# Verificar rate limiting
GET telemed:login_fail:192.168.1.100
```

---

## Actualizar Jitsi Meet

### Self-Hosted Jitsi (Docker)

```bash
# Navegar al directorio de Jitsi
cd docker-jitsi-meet

# Descargar últimas imágenes
docker compose -f compose.yaml pull

# Reiniciar con nuevas imágenes (sin downtime si se hace correctamente)
docker compose -f compose.yaml up -d

# Verificar que todos los contenedores funcionan
docker compose -f compose.yaml ps
```

**Repositorio:** https://github.com/jitsi/docker-jitsi-meet

**Importante:** Siempre hacer backup del `.env` antes de actualizar:
```bash
cp .env .env.backup
```

---

## Verificaciones Trimestrales

### Integridad de la Base de Datos

Ejecutar cada 3 meses:

```bash
# Conectar a la base de datos
docker exec -it telemed_db psql -U telemed_user telemed_db

# Buscar registros huérfanos
SELECT COUNT(*) FROM patients WHERE created_at < NOW() - INTERVAL '2 years';

# Verificar cifrado (debe retornar datos ilegibles)
SELECT phone FROM patients LIMIT 1;
```

### Espacio en Disco

```bash
# Verificar volúmenes de Docker
docker system df

# Limpiar imágenes antiguas
docker system prune -a
```

### Renovación de Certificados SSL

El Nginx incluido (`infra/nginx/conf.d/default.conf`) **solo escucha en el puerto 80 y no gestiona certificados**. TLS se termina en un proxy/balanceador delante (o añadiendo certificados al Nginx); la renovación depende de esa capa, no de este repositorio. Comprueba la caducidad allí.

---

## Status Page

La status page pública (`/status`) muestra el estado de 6 servicios. Base de datos: `SELECT 1` real. Email: según el proveedor seleccionado y sus credenciales. Jitsi: GET real a `JITSI_HEALTH_URL` si está definida (en `compose.yaml` apunta a `http://jitsi-web/`); sin ella solo comprueba que exista `JITSI_DOMAIN`. Stripe: solo que la clave empiece por `sk_`. El uptime de 30 días cuenta únicamente incidencias creadas a mano.

### Gestionar Incidencias

Desde `/superadmin/status`:

1. **Crear incidencia:** Título, descripción, servicio afectado, severidad.
2. **Cambiar estado:** De "investigating" a "identified" a "resolved".
3. **Estado general:** Se calcula automáticamente:
   - Error → `major_outage`
   - Incidencias activas → `degraded`
   - Servicios degradados → `partial_outage`
   - Todo OK → `operational`

### Verificar Servicios

```bash
# Health check del backend (503 si la BD no responde; es el healthcheck de Docker)
curl -i http://localhost:8080/api/health

# Estado detallado por servicio
curl http://localhost:8080/api/v1/monitoring/status

# Frontend
curl -I http://localhost:8080/

# Jitsi (puerto publicado JITSI_WEB_PORT, 8888 por defecto)
curl -I http://localhost:8888/
```

---

## Audit Log

El audit log registra todos los accesos a datos sensibles.

### Panel de Admin

Acceder desde `/admin/audit-logs` con filtros por:
- Acción (view, create, update, delete, export, etc.)
- Recurso (patient, consultation, clinical data, etc.)
- Fecha

### Verificar en Base de Datos

```bash
docker exec -it telemed_db psql -U telemed_user telemed_db

# Últimos 10 accesos
SELECT * FROM audit_log ORDER BY created_at DESC LIMIT 10;

# Accesos por usuario
SELECT user_id, COUNT(*) FROM audit_log GROUP BY user_id;
```

---

## Sistema de Soporte

Los tickets de soporte se gestionan desde:

- **Clínicas:** `/admin/support` — crear y ver tickets.
- **Superadmin:** `/superadmin/support` — gestionar todos con filtros y stats.

### Verificar en Base de Datos

```bash
# Tickets abiertos
SELECT * FROM support_tickets WHERE status = 'open';

# Tickets por prioridad
SELECT priority, COUNT(*) FROM support_tickets GROUP BY priority;
```

---

## Troubleshooting

### Backend No Inicia

1. Verificar logs: `docker logs telemed_backend`
2. Comprobar `.env` con todas las claves requeridas.
3. Verificar conexión DB: `docker exec telemed_db pg_isready`

### Frontend No Compila

1. Limpiar cache de Next.js: `rm -rf frontend/.next`
2. Reconstruir: `docker compose -f compose.yaml up --build frontend`

### Problemas de Conexión a la Base de Datos

1. Verificar que PostgreSQL esté corriendo: `docker ps | grep telemed_db`
2. Comprobar connection string en `.env`.
3. Reiniciar base de datos: `docker compose -f compose.yaml restart db`

### Redis No Responde

1. Redis es opcional y no viene en `compose.yaml`; si lo usas, comprueba tu contenedor: `docker ps | grep redis`
2. Comprobar `REDIS_URL` en `.env`.
3. El sistema cae a memoria automáticamente — no es un fallo crítico.

### Webhook Stripe No Funciona

1. Verificar `STRIPE_WEBHOOK_SECRET` en `.env`.
2. Comprobar que la URL del webhook esté registrada en Stripe Dashboard.
3. Usar "Send test helper" en Stripe Dashboard para probar.
4. Verificar logs del backend: `docker logs telemed_backend | grep stripe`

---

## Runbooks por síntoma

Cada respuesta del backend lleva la cabecera `X-Request-ID` (se respeta la que envíe el cliente/proxy). Los errores 5xx se registran en el log del backend con ese id: pide el valor al usuario (pestaña Red del navegador) y busca con `docker logs telemed_backend | grep <id>`.

### "No puedo iniciar sesión"

- **429 «Demasiados intentos»**: 10 fallos/hora por IP. Espera, o reinicia el backend (sin Redis el contador está en memoria). Si todos los usuarios de una clínica quedan bloqueados a la vez, comprueba que uvicorn recibe la IP real (`--proxy-headers`).
- **409 `WORKSTATION_LIMIT`**: todos los puestos contratados están en uso; cerrar una sesión o esperar a que caduque (lease por inactividad). Los puestos se configuran en la ficha comercial de la clínica.
- **400 «Inactive user»** / membresía inactiva: reactivar al usuario en Personal.
- **Credenciales olvidadas**: «Olvidé mi contraseña». Si no llega el email, ver «No llegan emails».

### "No llegan emails"

1. `curl http://localhost:8080/api/v1/monitoring/status` → servicio Email. `degraded` = `get_email_service()` caería a modo dev.
2. Revisa `EMAIL_PROVIDER` y las credenciales de ese proveedor (`POSTMARK_SERVER_TOKEN`; `SMTP_USER`+`SMTP_PASSWORD`; `SENDGRID_API_KEY`) en la configuración de Dockge **y** que `compose.yaml` las pasa al backend.
3. En modo dev el email no sale: lo ve un superadmin en `/admin/pending-emails`. No usar con datos reales.
4. Un fallo de envío en reservas no impide la cita; la pantalla avisa «no hemos podido enviarte el email».

### "La videollamada no conecta / vídeo en negro"

1. `docker ps`: `telemed_jitsi_web`, `telemed_prosody`, `telemed_jicofo`, `telemed_jvb` en marcha. `docker logs telemed_jicofo | grep -i "health-check"` indica un JVB caído.
2. Si Jitsi muestra «Ha sido desconectado» y el log de `telemed_jitsi_web` indica que no resuelve `xmpp.meet.jitsi`, verifica que `telemed_prosody` tenga ese alias en `telemed_net` en ambos Compose. Comprueba desde el contenedor web con `docker exec telemed_jitsi_web getent hosts xmpp.meet.jitsi`; recrea Jitsi Web y Prosody desde la misma fuente Compose, sin borrar los volúmenes de Prosody.
3. Si la sala conecta pero avisa «The bridge channel has been disconnected», habilita `ENABLE_COLIBRI_WEBSOCKET=1` en `jitsi-web` y `jvb`, configura `JVB_WS_SERVER_ID=jvb`, `JVB_WS_DOMAIN` con el hostname público y `COLIBRI_WEBSOCKET_PORT=9090` en `jitsi-web`. Mantén TCP/9090 interno; NPM debe admitir WebSockets hacia Jitsi Web.
4. UDP **10000** abierto hasta el servidor (el vídeo va por JVB, no por HTTP).
5. Usuarios tras NAT/4G: define `JVB_ADVERTISE_IPS` (IP pública del servidor; ya se pasa al JVB desde `compose.yaml`) y abre el UDP 10000. Sin eso el JVB solo anuncia su IP interna de Docker y el vídeo no llega a usuarios externos. Para redes que bloquean UDP hace falta además un servidor TURN propio (no incluido; por defecto solo STUN público de Jitsi).
6. `JITSI_PUBLIC_URL` (se pasa como `PUBLIC_URL` a `jitsi-web`) y `JITSI_DOMAIN` deben ser el host real accesible por los usuarios (no `localhost`). El navegador carga `https://<JITSI_DOMAIN>/external_api.js`: si falla, la página muestra «No se pudo cargar la videoconsulta».
7. Enlace con `/video-room` sin `?room=`: «Falta el identificador de la sala»; abrir desde la cita.

### "Los pagos no se registran"

1. `STRIPE_SECRET_KEY` y `STRIPE_WEBHOOK_SECRET` presentes en el backend; endpoint del webhook registrado en el Dashboard de Stripe (`/api/v1/payments/webhook` para pagos de pacientes; `/api/v1/webhooks/stripe-saas` para la facturación SaaS).
2. Eventos fallidos en Stripe → Reintentar. La facturación SaaS solo marca un evento como procesado tras tener éxito, así que los reintentos se reprocesan.
3. Cobros automáticos fallidos: la clínica debe volver a guardar la tarjeta (el id guardado debe ser un `pm_…`, no un `seti_…`).

### "WhatsApp no envía / pide QR de nuevo"

1. Modo integrado: estado en `/api/v1/addons/whatsapp/*`; contenedor `whatsapp-reminder` y volúmenes `whatsapp_clinic_sessions` / `whatsapp_data` (la sesión vive ahí; borrar el volumen obliga a re-emparejar).
2. `docker logs` del contenedor `whatsapp-reminder`; `WHATSAPP_API_KEY` debe coincidir entre backend y servicio.
3. La integración usa WhatsApp Web (no oficial): WhatsApp puede cerrar la sesión o bloquear el número. El modo standalone (`docs/WHATSAPP_REMINDER.md`) es distinto y solo debe exponerse en loopback.
4. Los trabajos `failed` de la cola no avisan; revisar el panel de WhatsApp de la clínica.

---

## Logs

```bash
make logs                    # Todos los servicios
docker logs telemed_backend  # Solo backend
docker logs telemed_frontend # Solo frontend
docker logs telemed_db       # Solo base de datos
```

---

## Comandos Útiles

```bash
# Verificar variables de entorno
docker exec telemed_backend env | grep -E "(STRIPE|EMAIL|JITSI|REDIS)"

# Conectar a la base de datos
docker exec -it telemed_db psql -U telemed_user telemed_db

# Verificar conexión a Redis
docker exec -it <tu-contenedor-redis> redis-cli PING

# Limpiar contenedores detenidos
docker container prune

# Limpiar imágenes no usadas
docker image prune -a
```
