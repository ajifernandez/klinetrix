# Reglas de despliegue — Klinetrix

Proceso que sigue el agente de desarrollo para desplegar cambios en producción (`192.168.1.136:8080`).

## Configuración de la beta pública

Antes de abrir el registro en `https://klinetrix.es`, configura los valores del stack en Dockge o en su archivo `.env` local (nunca los guardes en Git):

- `ENV=production`, `SELF_SIGNUP=1`, `SEED_DEMO_DATA=0` y `AUTO_CREATE_TABLES=1` para el despliegue actual. El arranque conserva el esquema idempotente existente, pero ya no inserta datos demo globales en clínicas.
- `APP_BRAND_NAME=Klinetrix`, `APP_PUBLIC_DOMAIN=https://klinetrix.es`, `FRONTEND_BASE_URL=https://klinetrix.es` y `PUBLIC_APP_URL=https://klinetrix.es` configuran la identidad pública.
- `APP_LEGAL_NAME`, `APP_LEGAL_TAX_ID`, `APP_LEGAL_ADDRESS`, `APP_LEGAL_POSTAL_CODE`, `APP_LEGAL_CITY` y `APP_LEGAL_EMAIL` son los datos del emisor fiscal. El frontend consume sus equivalentes `NEXT_PUBLIC_APP_LEGAL_*` durante la compilación.
- `EMAIL_PROVIDER=postmark` y `POSTMARK_SERVER_TOKEN`. `PLATFORM_INFO_EMAIL=noreply@klinetrix.es` es el remitente de invitaciones, recuperación y comunicaciones generales; `PLATFORM_BILLING_EMAIL=facturacion@klinetrix.es` es el remitente de facturas y avisos de cobro. Verifica ambos remitentes en Postmark. El correo corporativo de facturación se configura en `/admin/subscription`; si no se indica, se usa el email del owner de la clínica. `SENDGRID_FROM_EMAIL` queda como compatibilidad heredada y fallback para el remitente de facturación. En producción, el backend no arranca con `DevEmailService` ni con un proveedor implícito. El plan Free/sandbox puede limitar destinatarios; valida los flujos con cuentas autorizadas.
- `TURNSTILE_REQUIRED=1`, `TURNSTILE_SITE_KEY` y `TURNSTILE_SECRET_KEY` de la misma integración. La site key se inyecta en el build del frontend; la secret key solo llega al backend. Con alta pública habilitada, la aplicación no arranca si falta cualquiera de las dos.
- `PAYMENTS_ENABLED=0` para simular los cobros sin contactar con Stripe. Si se habilita el gateway durante esta beta, utiliza exclusivamente una clave `sk_test_`; la configuración de producción rechaza claves live.
- Redis se ejecuta como servicio privado del stack. `REDIS_URL=redis://redis:6379/0` conecta el backend al contenedor interno; no publiques el puerto `6379`. Los datos se conservan en el volumen Docker `redis_data`.
- RabbitMQ se ejecuta en una red interna separada, sin publicar el puerto `5672`. Configura `RABBITMQ_USER=telemed` y una `RABBITMQ_PASSWORD` generada con `openssl rand -hex 32` en el almacén privado de variables de Dockge o en `.env`; el formato hexadecimal evita problemas de escape en la URL AMQP. No pegues la contraseña en logs, Git ni conversaciones. Los datos se conservan en `rabbitmq_data`.
- `outbox-relay`, `notifications-worker`, `notification-outcome-consumer`, `clinical-reminder-scheduler`, `backoffice-scheduler` y `whatsapp-legacy-drainer` comparten la imagen/código del backend modular, pero corren como procesos dedicados. El relay publica a RabbitMQ con confirmación desde el Outbox; Notificaciones ACKea tras persistir el estado cifrado y el consumidor de resultados aplica los cambios clínicos/backoffice en sus transacciones. Redis permanece para estado auxiliar y el futuro canal de interfaz, no para eventos durables entre dominios.
- `FRONTEND_BASE_URL=https://klinetrix.es` y `CORS_ORIGINS=https://klinetrix.es`.

`compose.yaml` y `docker-compose.dockge.yml` declaran valores beta seguros por defecto, pero Dockge puede conservar variables anteriores. Revisa los valores efectivos del servicio antes de recrearlo y no compartas ni imprimas tokens para comprobarlos.

El Nginx interno reenvía `X-Forwarded-Proto` y `CF-Connecting-IP` al backend para conservar HTTPS y la IP que Cloudflare asigna al cliente. Esos encabezados solo son confiables si el puerto `8080` del host está limitado a NPM y a la red LAN.

En el firewall de Proxmox/host, permite TCP `8080` desde `192.168.1.0/24` (incluye NPM `192.168.1.119`) y bloquea el resto de orígenes; elimina cualquier port-forward WAN directo a `8080`. El panel de administración de NPM (`192.168.1.119:81`) tampoco debe publicarse en Internet. El público entra por Cloudflare → NPM → `192.168.1.136:8080`.

## Flujo estándar

El paso 1 se ejecuta en el equipo donde está el clon local. Los pasos 2–6 se ejecutan en la **Shell de TrueNAS** (no en Proxmox). No es necesario instalar ni invocar `zsh`: los comandos y `scripts/compose-versioned.sh` usan sintaxis POSIX y `sh`. Si una conexión SSH devuelve `zsh: not found`, usa la Shell de TrueNAS desde su interfaz o corrige la shell de inicio de la cuenta SSH para que apunte a una shell instalada; no ejecutes los bloques remotos desde Proxmox.

### 1. Commit y push local

```sh
# Ejecuta desde la raíz del clon local del repositorio.
git add -A
git commit -m "descripción del cambio" --trailer "Co-authored-by: Junie <junie@jetbrains.com>"
git push
```

### 2. Preparar un checkout limpio sin tocar la fuente de Dockge

En la Shell de TrueNAS, define las rutas actuales y comprueba el checkout que usa Dockge:

```sh
SOURCE=/mnt/pool/stacks/klinetrix
DEPLOY_DIR=/mnt/pool/stacks/klinetrix-deploy-YYYYMMDD
ENV_FILE="$SOURCE/.env"
git -C "$SOURCE" status --short --branch
```

Dockge puede reescribir y dejar modificado `compose.yaml`. **No ejecutes `git reset --hard` si el checkout tiene cambios locales.** Conserva `/mnt/pool/stacks/klinetrix` como fuente de Dockge y usa un worktree separado y limpio para cada despliegue, tanto si el checkout original está limpio como si tiene cambios. Sustituye `YYYYMMDD` por la fecha actual. Si `DEPLOY_DIR` aún no existe, créalo así:

```sh
git -C "$SOURCE" fetch origin
git -C "$SOURCE" worktree add --detach "$DEPLOY_DIR" origin/main
```

Si `DEPLOY_DIR` ya existe, **no vuelvas a ejecutar `worktree add`**. Comprueba que esté limpio antes de moverlo a `origin/main`; no sobrescribas cambios sin revisarlos. Solo si el estado está limpio, ejecuta:

```sh
git -C "$SOURCE" fetch origin
git -C "$DEPLOY_DIR" status --short --branch
# Si el estado anterior está limpio:
git -C "$DEPLOY_DIR" checkout --detach origin/main
```

El `.env` privado permanece en `/mnt/pool/stacks/klinetrix/.env`, en el checkout de Dockge; no se copia al worktree ni se versiona. Mantén la misma sesión de Shell para conservar `SOURCE`, `DEPLOY_DIR` y `ENV_FILE` en los pasos siguientes; si abres otra, vuelve a definirlos.

### 3. Validar Compose y guardar un backup

Renderiza Compose sin mostrar valores de secretos. Antes de validar por primera vez, añade `RABBITMQ_USER` y `RABBITMQ_PASSWORD` al entorno privado de Dockge; el archivo Compose falla cerrado si falta la contraseña:

```sh
cd "$DEPLOY_DIR"
docker compose --env-file "$ENV_FILE" -p telemed -f compose.yaml config --quiet
```

Antes de una migración de esquema, guarda y verifica un backup de PostgreSQL:

```sh
mkdir -p "$SOURCE/backups"
BACKUP_FILE="$SOURCE/backups/pre-deploy-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker exec telemed_db pg_dump -U telemed_user -Fc telemed_db > "$BACKUP_FILE"
test -s "$BACKUP_FILE" && sha256sum "$BACKUP_FILE"
```

Usa un nombre nuevo para cada backup; nunca borres el volumen de PostgreSQL ni ejecutes `docker compose down -v` para desplegar.

### Baseline de esquema

`backend/alembic/versions/schema_v1_initial_schema.py` crea el esquema completo en una base vacía. La cadena histórica anterior ya no está en el repositorio: no ejecutes `alembic upgrade head` sobre una base existente cuyo `alembic_version` apunte a una revisión antigua. Para una instalación privada/desechable que se haya autorizado reiniciar, guarda primero un backup verificado, detén los procesos de la aplicación, recrea únicamente la base de datos (no el volumen) y aplica `alembic upgrade head`; conserva el baseline y crea migraciones incrementales para cambios posteriores. No uses este procedimiento para borrar datos de producción.

### 4. Construir y aplicar migraciones

Construye solo los servicios que cambiaron. Los procesos backend, scheduler y worker usan la misma imagen y deben actualizarse juntos; añade `frontend` al comando si también cambió. El build normal usa caché; añade `--no-cache` únicamente si cambió el manifiesto de dependencias (`backend/requirements.txt` o `frontend/package.json`):

```sh
cd "$DEPLOY_DIR"
sh scripts/compose-versioned.sh --env-file "$ENV_FILE" -p telemed -f compose.yaml build backend outbox-relay notifications-worker notification-outcome-consumer clinical-reminder-scheduler backoffice-scheduler whatsapp-legacy-drainer
```

Si la versión incluye una migración, ejecútala **antes de recrear la aplicación**, con una instancia temporal de la imagen nueva. Usa `compose-versioned.sh` también para este `run`, de modo que Compose resuelva la misma imagen versionada que se acaba de construir; no ejecutes `docker compose run` directamente, porque podría intentar usar `latest`. Sustituye el nombre del contenedor de migración por uno único si ya existe:

```sh
cd "$DEPLOY_DIR"
sh scripts/compose-versioned.sh --env-file "$ENV_FILE" -p telemed -f compose.yaml run --rm --no-deps --name telemed_migration backend alembic upgrade head
```

Las tablas de `Outbox` y de entregas de Notificaciones son aditivas. No ejecutes `alembic downgrade` como rollback de aplicación: los registros pendientes del Outbox y el estado de entrega deben conservarse al volver temporalmente a una imagen anterior.

Esto usa la base de datos existente sin iniciar dependencias adicionales ni detener el backend que está atendiendo tráfico. Si no hay migración, omite este comando.

### 5. Recrear los servicios y reiniciar Nginx

```sh
cd "$DEPLOY_DIR"
sh scripts/compose-versioned.sh --env-file "$ENV_FILE" -p telemed -f compose.yaml up -d backend frontend outbox-relay notifications-worker notification-outcome-consumer clinical-reminder-scheduler backoffice-scheduler whatsapp-legacy-drainer rabbitmq
docker restart telemed_nginx
```

Reiniciar Nginx es necesario después de recrear frontend/backend: Docker puede asignarles nuevas IPs internas mientras Nginx conserva las antiguas y devuelve `502`.

El wrapper toma el tag exacto de Git si el checkout está limpio y etiquetado; de lo contrario, inyecta `dev-<commit-corto>` (y `-dirty` si hay cambios locales), el hash y la fecha UTC.

Para un cambio de configuración de Redis, valida Compose, descarga la imagen y recrea solo Redis y backend; no publiques el puerto Redis ni borres volúmenes:

```sh
cd "$DEPLOY_DIR"
docker compose --env-file "$ENV_FILE" -p telemed -f compose.yaml pull redis
docker compose --env-file "$ENV_FILE" -p telemed -f compose.yaml up -d redis backend
docker restart telemed_nginx
```

Para un cambio exclusivo del frontend, construye y recrea solo `frontend`. Si cambia el backend, actualiza conjuntamente todos los procesos de aplicación indicados arriba; Compose recreará RabbitMQ solo cuando cambie su configuración/imagen. No reconstruyas DB, Jitsi ni WhatsApp salvo que el cambio los requiera.

Verifica la migración después del despliegue con:

```sh
cd "$DEPLOY_DIR"
docker compose --env-file "$ENV_FILE" -p telemed -f compose.yaml exec backend alembic current
```

### 6. Verificar rutas

```bash
curl -sS -o /dev/null -w "http=%{http_code}\n" http://klinetrix.es/
curl -sS -o /dev/null -w "https=%{http_code}\n" https://klinetrix.es/login
curl -fsS https://klinetrix.es/api/health
curl -fsS https://klinetrix.es/api/v1/version/
```

La primera petición debe redirigir a HTTPS y las rutas HTTPS deben responder `200`. `/api/v1/version/` devuelve el tag (si se construyó desde un tag) o `dev-<commit>`, junto con el commit y la fecha UTC; también se muestra en el pie de `/status`. `/api/health` permanece sin cambios para Docker y CI.

## Reglas clave

1. **Nunca editar el código directamente en el servidor.** Los cambios se hacen localmente, se commitean y se pushan. El worktree remoto solo es para checkout/build.
2. **No descartar cambios de Dockge.** Inspecciona el checkout antes de actualizarlo; usa un worktree limpio si está modificado.
3. **Usar caché por defecto.** Docker reutiliza las capas sin cambios. Solo usar `--no-cache` cuando cambie `backend/requirements.txt` o `frontend/package.json`.
4. **Backup antes de migrar.** Verifica que el dump exista y no esté vacío; conserva PostgreSQL y sus volúmenes.
5. **Aplicar migraciones antes de recrear la app.** Construye la imagen nueva, ejecuta `alembic upgrade head` en un contenedor temporal y luego actualiza los servicios.
6. **Hard refresh del navegador.** El usuario debe hacer `Ctrl+Shift+R` para cargar la nueva versión del frontend.
7. **Contenedor DB no se reconstruye** salvo que cambie la imagen base o la configuración de PostgreSQL.
8. **Contenedores Jitsi/WhatsApp no se reconstruyen** salvo que cambie su código o configuración.
9. **Nginx no se reconstruye** salvo que cambie `nginx.conf`; reinícialo después de recrear backend/frontend para refrescar las IPs internas.

## Optimizaciones de build

El `.dockerignore` de la raíz conserva únicamente `backend/` y `packages/event-schemas/` para el build del backend, excluyendo tests, entornos virtuales y otros artefactos; `frontend/.dockerignore` sigue excluyendo `node_modules/`, `.next/` y similares.

Los Dockerfile usan capas ordenadas para maximizar el cache:
- **Backend:** `backend/requirements.txt` → `pip install` → código (cache de deps funciona si no cambian las dependencias).
- **Frontend:** Multi-stage build con `npm ci` en el stage `builder` y solo el artefacto compilado en el stage `runner`.

## Targets locales del Makefile

Para desarrollo local con Docker (no aplican al despliegue ejecutado en la Shell de TrueNAS):

| Target | Qué hace | Cuándo usarlo |
|--------|----------|---------------|
| `make deploy` | Rebuild completo de todos los servicios | Deploy inicial o cambios en múltiples servicios |
| `make deploy-backend` | Rebuild de backend, relay y RabbitMQ | Cambios en `backend/` o el transporte de eventos |
| `make deploy-frontend` | Rebuild y deploy solo frontend | Cambios solo en `frontend/` |
| `make deploy-fast` | Deploy sin rebuild (usa imágenes cached) | Probar cambios en config o env vars |
| `make multidebug` | Dev server con hot reload (sin Docker rebuild) | Desarrollo activo diario |

## Estructura de contenedores

| Contenedor | Imagen | Reconstruir en cambios de |
|------------|--------|--------------------------|
| `telemed_frontend` | `telemed-frontend` | Cualquier archivo de `frontend/` |
| Backend, Outbox, Notifications, result consumer y schedulers | `telemed-backend` | Cualquier archivo de `backend/` o `packages/event-schemas/` |
| `telemed_db` | `postgres:15` | Solo si cambia la imagen base |
| `telemed_redis` | `redis:7.4-alpine` | Cambio de configuración/imagen de Redis; estado en `redis_data` |
| `telemed_rabbitmq` | `rabbitmq:4.1-alpine` | Cambio de configuración/imagen de RabbitMQ; eventos y colas en `rabbitmq_data` |
| `telemed_nginx` | `nginx` | Solo si cambia `nginx.conf` |
| `telemed_jvb` | Jitsi JVB | Solo si cambia la config de Jitsi |
| `telemed_jicofo` | Jitsi Jicofo | Solo si cambia la config de Jitsi |
| `telemed_jitsi_web` | Jitsi Web | Solo si cambia la config de Jitsi |
| `telemed_prosody` | Jitsi Prosody | Solo si cambia la config de Jitsi |

## Acceso a la base de datos

```sh
docker exec telemed_db psql -U telemed_user -d telemed_db -c 'QUERY'
```

- Usuario: `telemed_user`
- Base de datos: `telemed_db`
- Contraseña: definida en `POSTGRES_PASSWORD` del contenedor

## Paths importantes

- Repositorio en servidor y fuente de Dockge: `/mnt/pool/stacks/klinetrix` (`SOURCE`)
- `.env` privado: `/mnt/pool/stacks/klinetrix/.env` (`ENV_FILE`)
- Worktree limpio de despliegue: `/mnt/pool/stacks/klinetrix-deploy-YYYYMMDD` (`DEPLOY_DIR`)
- Docker Compose de despliegue: `$DEPLOY_DIR/compose.yaml`
- Logs: `docker compose logs -f <servicio>`
