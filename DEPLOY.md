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

El archivo Compose canónico es el `compose.yaml` de la raíz del repositorio. Dockge no clona repositorios: detecta los archivos Compose que ya están dentro de su directorio de stacks. Para este repo privado, TrueNAS usa una deploy key SSH de solo lectura, guardada fuera del clon; no se usa un PAT en la URL, `rsync` ni worktree.

El Nginx interno reenvía `X-Forwarded-Proto` y `CF-Connecting-IP` al backend para conservar HTTPS y la IP que Cloudflare asigna al cliente. Esos encabezados solo son confiables si el puerto `8080` del host está limitado a NPM y a la red LAN.

En el firewall de Proxmox/host, permite TCP `8080` desde `192.168.1.0/24` (incluye NPM `192.168.1.119`) y bloquea el resto de orígenes; elimina cualquier port-forward WAN directo a `8080`. El panel de administración de NPM (`192.168.1.119:81`) tampoco debe publicarse en Internet. El público entra por Cloudflare → NPM → `192.168.1.136:8080`.

## Instalación limpia con Dockge

Ejecuta estos pasos en la **Shell de TrueNAS**. El directorio `klinetrix` debe estar libre; Dockge utiliza su nombre como nombre del stack.

```sh
KEY_DIR=/mnt/pool/stacks/.klinetrix-credentials
KEY_FILE="$KEY_DIR/klinetrix-deploy"
mkdir -p "$KEY_DIR"
chmod 700 "$KEY_DIR"
test ! -e "$KEY_FILE" || { echo 'La clave ya existe; no se sobrescribió.'; exit 1; }
ssh-keygen -t ed25519 -C 'truenas-dockge-klinetrix-readonly' -f "$KEY_FILE" -N ''
chmod 600 "$KEY_FILE"
cat "$KEY_FILE.pub"
```

Añade la clave pública en GitHub: `ajifernandez/klinetrix` → **Settings → Deploy keys → Add deploy key**. Mantén desactivado el permiso de escritura y verifica la huella de `github.com` con la documentación oficial cuando la conexión SSH la solicite por primera vez.

Clona el repositorio una vez autorizada la clave:

```sh
KEY_FILE=/mnt/pool/stacks/.klinetrix-credentials/klinetrix-deploy
STACK_DIR=/mnt/pool/stacks/klinetrix
test ! -e "$STACK_DIR" || { echo 'La carpeta ya existe; inspecciónala antes de continuar.'; exit 1; }
GIT_SSH_COMMAND="ssh -i $KEY_FILE -o IdentitiesOnly=yes" git clone --depth 1 --branch main git@github.com:ajifernandez/klinetrix.git "$STACK_DIR"
cd "$STACK_DIR"
cp .env.dockge.example .env
chmod 600 .env
```

Completa los secretos requeridos en `.env` antes de desplegar. No pegues secretos en la conversación, terminales compartidos o Git. Si se ha borrado el entorno anterior, genera credenciales nuevas y actualiza también el webhook de Postmark para que use el mismo usuario y contraseña Basic Auth.

```sh
openssl rand -hex 32
python3 -c 'import base64, secrets; print(base64.urlsafe_b64encode(secrets.token_bytes(32)).decode())'
```

Usa valores aleatorios adecuados para `POSTGRES_PASSWORD`, `RABBITMQ_PASSWORD`, `SECRET_KEY`, `POSTMARK_WEBHOOK_PASSWORD` y `WHATSAPP_API_KEY`; el segundo comando genera la clave Fernet de `ENCRYPTION_KEY`. En producción también son necesarios `POSTMARK_SERVER_TOKEN` y las claves de Turnstile cuando `SELF_SIGNUP=1`. Conserva `ENCRYPTION_KEY` de forma segura: si se cambia después de guardar datos, los campos clínicos cifrados no podrán descifrarse.

Valida la configuración y construye las imágenes desde el clon nuevo para no reutilizar imágenes antiguas:

```sh
docker compose --env-file .env config --quiet
docker compose --env-file .env build
```

En Dockge, pulsa **Scan Stacks Folder**, abre el stack `klinetrix` y pulsa **Compose Again**. El build inicial puede tardar varios minutos. Dockge administra el Compose clonado; no hace falta copiar directorios desde el equipo de desarrollo.

En esta instalación nueva la base de datos está vacía; con `AUTO_CREATE_TABLES=1` la aplicación crea las tablas al arrancar. No ejecutes una migración manual antes del primer inicio.

## Actualizar el stack

En TrueNAS, desde `/mnt/pool/stacks/klinetrix`, trae solo cambios integrados en `main` y despliega desde Dockge:

```sh
GIT_SSH_COMMAND="ssh -i /mnt/pool/stacks/.klinetrix-credentials/klinetrix-deploy -o IdentitiesOnly=yes" git -C /mnt/pool/stacks/klinetrix pull --ff-only origin main
docker compose --env-file .env config --quiet
docker compose --env-file .env build
```

Luego pulsa **Compose Again** en Dockge. Si el cambio añade migraciones, haz un backup verificado de PostgreSQL, construye la imagen nueva y aplica `alembic upgrade head` antes de recrear la aplicación; no ejecutes `docker compose down -v` para actualizar.

```sh
docker compose --env-file .env build backend
docker compose --env-file .env run --rm --no-deps backend alembic upgrade head
```

Para un backup antes de una migración:

```sh
mkdir -p backups
BACKUP_FILE="backups/pre-deploy-$(date -u +%Y%m%dT%H%M%SZ).dump"
docker exec telemed_db pg_dump -U telemed_user -Fc telemed_db > "$BACKUP_FILE"
test -s "$BACKUP_FILE" && sha256sum "$BACKUP_FILE"
```

### Baseline de esquema

`backend/alembic/versions/schema_v1_initial_schema.py` crea el esquema completo en una base vacía. La cadena histórica anterior ya no está en el repositorio: no ejecutes `alembic upgrade head` sobre una base existente cuyo `alembic_version` apunte a una revisión antigua. Para una instalación privada/desechable que se haya autorizado reiniciar, guarda primero un backup verificado, detén los procesos de la aplicación, recrea únicamente la base de datos (no el volumen) y aplica `alembic upgrade head`; conserva el baseline y crea migraciones incrementales para cambios posteriores. No uses este procedimiento para borrar datos de producción.

### Verificar rutas

```bash
curl -sS -o /dev/null -w "http=%{http_code}\n" http://klinetrix.es/
curl -sS -o /dev/null -w "https=%{http_code}\n" https://klinetrix.es/login
curl -fsS https://klinetrix.es/api/health
curl -fsS https://klinetrix.es/api/v1/version/
```

La primera petición debe redirigir a HTTPS y las rutas HTTPS deben responder `200`. `/api/v1/version/` devuelve el tag (si se construyó desde un tag) o `dev-<commit>`, junto con el commit y la fecha UTC; también se muestra en el pie de `/status`. `/api/health` permanece sin cambios para Docker y CI.

## Reglas clave

1. No edites el Compose clonado desde Dockge; cambia el repositorio y actualiza con `git pull --ff-only`.
2. No guardes `.env` en Git ni compartas secretos.
3. Haz y verifica un backup antes de aplicar migraciones.
4. No uses `docker compose down -v` salvo que quieras eliminar deliberadamente los datos persistentes.
5. Tras cambiar backend/frontend, usa **Compose Again** para recrear los servicios; si aparece un `502`, reinicia el Nginx del stack para que resuelva las nuevas IPs internas.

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

## Rutas y diagnóstico

- Clon de Git y stack que Dockge administra: `/mnt/pool/stacks/klinetrix`
- Archivo privado de configuración: `/mnt/pool/stacks/klinetrix/.env`
- Compose único: `/mnt/pool/stacks/klinetrix/compose.yaml`
- Estado: `docker compose ps`; logs: `docker compose logs -f <servicio>`
