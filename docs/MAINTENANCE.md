# Guía de Mantenimiento — Telemed

**Última actualización:** Noviembre 2026

---

## Backups de Base de Datos

### Backups Automáticos

El servicio `backup` (imagen `prodrigestivill/postgres-backup-local`) hace un `pg_dump` diario de PostgreSQL:

- **Ubicación:** `./backups` del stack (`BACKUP_DIR` para cambiar la ruta).
- **Retención:** 7 diarios, 4 semanales, 6 mensuales.

```bash
# Ver copias
ls -lh /mnt/pool/stacks/telemed/backups/daily/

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
   docker-compose -f infra/docker-compose.yml restart backend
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

Redis es **opcional** pero recomendado para producción con múltiples réplicas del backend.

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
# Conectar a Redis
docker exec -it redis redis-cli

# Ver keys de Telemed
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
docker-compose pull

# Reiniciar con nuevas imágenes (sin downtime si se hace correctamente)
docker-compose up -d

# Verificar que todos los contenedores funcionan
docker-compose ps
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

Certbot renueva automáticamente los certificados. Verificar:

```bash
docker exec telemed_nginx certbot renew --dry-run
```

---

## Status Page

La status page pública (`/status`) muestra el estado de 6 servicios en tiempo real.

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
# Health check del backend
curl http://localhost:8080/api/health

# Health check del frontend
curl http://localhost:8080/app

# Estado de Jitsi
curl https://meet.yourdomain.com/http-bind
```

---

## Audit Log

El audit log registra todos los accesos a datos sensibles.

### Panel de Admin

Acceder desde `/admin/audit-logs` con filtros por:
- Acción (view, create, update, delete, export, etc.)
- Recurso (patient, consultation, prescription, etc.)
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
2. Reconstruir: `docker-compose -f infra/docker-compose.yml up --build frontend`

### Problemas de Conexión a la Base de Datos

1. Verificar que PostgreSQL esté corriendo: `docker ps | grep telemed_db`
2. Comprobar connection string en `.env`.
3. Reiniciar base de datos: `docker-compose -f infra/docker-compose.yml restart db`

### Redis No Responde

1. Verificar que Redis esté corriendo: `docker ps | grep redis`
2. Comprobar `REDIS_URL` en `.env`.
3. El sistema cae a memoria automáticamente — no es un fallo crítico.

### Webhook Stripe No Funciona

1. Verificar `STRIPE_WEBHOOK_SECRET` en `.env`.
2. Comprobar que la URL del webhook esté registrada en Stripe Dashboard.
3. Usar "Send test helper" en Stripe Dashboard para probar.
4. Verificar logs del backend: `docker logs telemed_backend | grep stripe`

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
docker exec -it redis redis-cli PING

# Limpiar contenedores detenidos
docker container prune

# Limpiar imágenes no usadas
docker image prune -a
```
