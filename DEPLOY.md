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

```bash
ssh root@192.168.1.136 "cd /mnt/pool/stacks/telemed && docker compose build --no-cache frontend backend && docker compose up -d frontend backend"
```

**Siempre usar `--no-cache`** para frontend y backend. Sin esta bandera, Docker puede reutilizar capas cacheadas y no incluir los cambios recientes.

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
```

Las rutas nuevas o modificadas deben responder HTTP 200.

## Reglas clave

1. **Nunca modificar archivos directamente en el servidor.** Todos los cambios se hacen localmente, se commitean y se pushan.
2. **Siempre `--no-cache` en frontend.** Next.js genera chunks con hashes y el navegador puede cachear versiones antiguas.
3. **Siempre `--no-cache` en backend.** Python puede cachear bytecode (`.pyc`) y las dependencias pueden cambiar.
4. **Migraciones Alembic después de cambios en modelos.** Si se añaden/modifican modelos SQLAlchemy, hay que crear y aplicar la migración.
5. **Hard refresh del navegador.** El usuario debe hacer `Ctrl+Shift+R` para cargar la nueva versión del frontend.
6. **Contenedor DB no se reconstruye** salvo que cambie la imagen base o la configuración de PostgreSQL.
7. **Contenedores Jitsi no se reconstruyen** salvo que cambie la configuración de video.
8. **Nginx no se reconstruye** salvo que cambie `nginx.conf`.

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
