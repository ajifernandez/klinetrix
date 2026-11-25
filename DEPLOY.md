# Reglas de despliegue — Telemed

Proceso que sigue el agente de desarrollo para desplegar cambios en producción (`192.168.1.136:8080`).

## Flujo estándar

### 1. Commit y push local

```bash
cd /home/user/personal_projects/telemed
git add -A
git commit -m "descripción del cambio" --trailer "Co-authored-by: Junie <junie@jetbrains.com>"
git push
```

### 2. Sincronizar repositorio en el servidor

```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && git fetch origin && git reset --hard origin/main"
```

**Importante:** No usar `git pull` solo. Usar `git fetch + git reset --hard origin/main` para garantizar que el servidor esté en el mismo commit que `origin/main`. `git pull` puede no detectar cambios si el estado del repositorio está en un estado intermedio.

### 3. Reconstruir contenedores

**Opción A — Deploy normal (recomendado, usa cache):**

```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && sh scripts/compose-versioned.sh build frontend backend && sh scripts/compose-versioned.sh up -d frontend backend"
```

Sin `--no-cache`, Docker reutiliza las capas que no cambiaron. Si solo modificaste código Python o TypeScript, las capas de `pip install` / `npm ci` se reutilizan y el build es mucho más rápido.
El wrapper toma el tag exacto de Git si el checkout está limpio y etiquetado; de lo contrario, inyecta `dev-<commit-corto>` (y `-dirty` si hay cambios locales), el hash y la fecha UTC.

**Opción B — Solo cuando cambian dependencias:**

Usa `--no-cache` **únicamente** cuando hayas modificado `pyproject.toml` (backend) o `package.json` (frontend):

```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && sh scripts/compose-versioned.sh build --no-cache frontend backend && sh scripts/compose-versioned.sh up -d frontend backend"
```

**Opción C — Deploy granular (solo el servicio cambiado):**

```bash
# Solo backend
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && sh scripts/compose-versioned.sh build backend && sh scripts/compose-versioned.sh up -d backend"

# Solo frontend
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && sh scripts/compose-versioned.sh build frontend && sh scripts/compose-versioned.sh up -d frontend"
```

### 3.5. Reiniciar nginx (obligatorio después de rebuild)

```bash
ssh root@192.168.1.136 "docker restart telemed_nginx"
```

**Importante:** Al recrear los contenedores frontend/backend, Docker les asigna nuevas IPs en la red interna. Nginx mantiene las IPs antiguas en caché y devuelve 502 Bad Gateway hasta que se reinicia. Este paso es obligatorio después de cualquier `docker compose up -d frontend backend`.

### 4. Aplicar migraciones de base de datos (si hay cambios en modelos)

```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && docker compose exec backend alembic upgrade head"
```

Verificar con:
```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && docker compose exec backend alembic current"
```

### 5. Verificar rutas

```bash
curl -s -o /dev/null -w "%{http_code}" http://192.168.1.136:8080/login
curl -s -o /dev/null -w "%{http_code}" http://192.168.1.136:8080/api/v1/monitoring/health
curl -s http://192.168.1.136:8080/api/v1/version
```

Las rutas nuevas o modificadas deben responder HTTP 200. `/api/v1/version` devuelve el tag (si se construyó desde un tag) o `dev-<commit>`, junto con el commit y la fecha UTC; también se muestra en el pie de `/status`. `/api/health` permanece sin cambios para Docker y CI.

## Reglas clave

1. **Nunca modificar archivos directamente en el servidor.** Todos los cambios se hacen localmente, se commitean y se pushan.
2. **Usar cache por defecto.** Docker reutiliza las capas sin cambios. Solo usar `--no-cache` cuando cambien `pyproject.toml` o `package.json`.
3. **Hard refresh del navegador.** El usuario debe hacer `Ctrl+Shift+R` para cargar la nueva versión del frontend.
4. **Migraciones Alembic después de cambios en modelos.** Si se añaden/modifican modelos SQLAlchemy, hay que crear y aplicar la migración.
5. **Contenedor DB no se reconstruye** salvo que cambie la imagen base o la configuración de PostgreSQL.
6. **Contenedores Jitsi no se reconstruyen** salvo que cambie la configuración de video.
7. **Nginx no se reconstruye** salvo que cambie `nginx.conf`.
8. **Reiniciar nginx después de rebuild.** Al recrear frontend/backend, Docker asigna nuevas IPs internas. Nginx mantiene las IPs antiguas en caché y devuelve 502 hasta que se reinicia.

## Optimizaciones de build

Los archivos `.dockerignore` en `backend/` y `frontend/` excluyen directorios innecesarios (`.venv/`, `node_modules/`, `.next/`, etc.) reduciendo el contexto de build de ~1 GB a ~100 MB.

Los Dockerfile usan capas ordenadas para maximizar el cache:
- **Backend:** `pyproject.toml` → `pip install` → código (cache de deps funciona si no cambian las dependencias).
- **Frontend:** Multi-stage build con `npm ci` en el stage `builder` y solo el artefacto compilado en el stage `runner`.

## Targets locales del Makefile

Para desarrollo local con Docker (no aplican al deploy remoto por SSH):

| Target | Qué hace | Cuándo usarlo |
|--------|----------|---------------|
| `make deploy` | Rebuild completo de todos los servicios | Deploy inicial o cambios en múltiples servicios |
| `make deploy-backend` | Rebuild y deploy solo backend | Cambios solo en `backend/` |
| `make deploy-frontend` | Rebuild y deploy solo frontend | Cambios solo en `frontend/` |
| `make deploy-fast` | Deploy sin rebuild (usa imágenes cached) | Probar cambios en config o env vars |
| `make multidebug` | Dev server con hot reload (sin Docker rebuild) | Desarrollo activo diario |

## Estructura de contenedores

| Contenedor | Imagen | Reconstruir en cambios de |
|------------|--------|--------------------------|
| `telemed_frontend` | `telemed-frontend` | Cualquier archivo de `frontend/` |
| `telemed_backend` | `telemed-backend` | Cualquier archivo de `backend/` |
| `telemed_db` | `postgres:15` | Solo si cambia la imagen base |
| `telemed_nginx` | `nginx` | Solo si cambia `nginx.conf` |
| `telemed_jvb` | Jitsi JVB | Solo si cambia la config de Jitsi |
| `telemed_jicofo` | Jitsi Jicofo | Solo si cambia la config de Jitsi |
| `telemed_jitsi_web` | Jitsi Web | Solo si cambia la config de Jitsi |
| `telemed_prosody` | Jitsi Prosody | Solo si cambia la config de Jitsi |

## Acceso a la base de datos

```bash
ssh root@192.168.1.136 "docker exec telemed_db psql -U telemed_user -d telemed_db -c 'QUERY'"
```

- Usuario: `telemed_user`
- Base de datos: `telemed_db`
- Contraseña: definida en `POSTGRES_PASSWORD` del contenedor

## Paths importantes

- Repositorio en servidor: `/mnt/pool/stacks/telemed`
- Docker Compose: `/mnt/pool/stacks/telemed/docker-compose.yml`
- Logs: `docker compose logs -f <servicio>`
