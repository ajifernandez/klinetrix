# Arquitectura y resiliencia

Este documento separa el despliegue actual de una arquitectura objetivo: los componentes del segundo diagrama son recomendaciones, no capacidades ya desplegadas. El estado actual se ha trazado a partir de `compose.yaml` y `DEPLOY.md`; actualiza los diagramas cuando cambien los servicios o las reglas de red. Los diagramas están escritos en Mermaid.

## Despliegue actual

El stack descrito es de un solo host Docker Compose. Cloudflare y NPM están fuera de Compose; NPM reenvía tráfico al puerto `8080` del host, que publica Nginx. PostgreSQL, la aplicación, los servicios de integración y el backup local comparten el host. Redis tiene una red interna separada a la que también se conecta el backend.

```mermaid
flowchart LR
    U[Usuarios web] --> CF[Cloudflare]
    CF --> NPM[NPM en la LAN]

    subgraph HOST[Host único Docker]
        PORT[Puerto host TCP 8080]
        subgraph COMPOSE[Docker Compose: compose.yaml]
            NG[Nginx]
            FE[Frontend Next.js]
            API[Backend FastAPI]
            DB[(PostgreSQL<br/>volumen postgres_data)]
            BK[Servicio de backup<br/>pg_dump diario]
            BKV[(Directorio local ./backups)]
            WA[WhatsApp Reminder]
            subgraph APPNET[Red telemed_net]
                FE
                API
                DB
                BK
                WA
                JW[Jitsi Web :8888]
                PR[Prosody]
                JC[Jicofo]
                JV[Jitsi Videobridge]
            end
            subgraph REDISNET[Red interna telemed_redis_net]
                RD[(Redis<br/>volumen redis_data)]
            end
            TURN[coturn<br/>red del host]
            LK[LiveKit<br/>perfil opcional]
        end
    end

    NPM --> PORT --> NG
    NG --> FE
    NG --> API
    API --> DB
    API --> RD
    API --> WA
    BK --> DB
    BK --> BKV
    API --> MAIL[Proveedor de email]
    API --> STRIPE[Stripe, si se habilita]
    FE -->|carga de sala| JW
    U -.->|señalización; puerto publicado según firewall| JW
    U -.->|medios UDP 10000| JV
    U -.->|relay TURN; puertos configurados en host| TURN
    JW --- PR
    JC --- PR
    JV --- PR
    API -.->|si se activa el perfil| LK
```

**Límites y advertencias del estado actual:**

- No hay redundancia de host, frontend, backend ni PostgreSQL; un fallo del host interrumpe el servicio.
- `restart: unless-stopped` reinicia procesos/contenedores que terminan, pero no proporciona failover. Un healthcheck fallido marca el contenedor como `unhealthy`; por sí solo no crea otra instancia ni garantiza su reinicio.
- Los backups automáticos descritos en Compose se guardan en `./backups` del mismo host. Esto ayuda ante ciertos errores lógicos, pero no cubre por sí solo la pérdida del host; hay que sacar una copia protegida a otro dominio de fallo y probar la restauración.
- El backend es el único servicio conectado a la red Redis interna. No tratar Redis como almacenamiento duradero de negocio; los flujos críticos deben poder recuperarse ante su indisponibilidad.
- Compose publica Jitsi Web en `8888` y JVB en UDP `10000`; coturn usa la red del host, aunque la exposición efectiva depende del firewall y del router. Estos servicios deben limitarse a pruebas internas con datos sintéticos: Jitsi permite invitados y no habilita autenticación, por lo que hay que cerrar esos puertos o proteger el acceso antes de ofrecerlo públicamente; nunca lo expongas directamente a clínicas o pacientes.
- `livekit` solo se inicia con el perfil `livekit`; no forma parte del recorrido habitual si ese perfil no está activo.

## Flujo de despliegue documentado

El procedimiento operativo de `DEPLOY.md` usa un worktree de despliegue limpio, valida Compose, toma un backup antes de migrar, construye las imágenes, aplica la migración si corresponde, recrea la aplicación y comprueba las rutas públicas. No presupone un pipeline CI/CD automatizado.

```mermaid
flowchart LR
    DEV[Desarrollo local] --> GIT[Push al repositorio]
    GIT --> WT[Checkout/worktree limpio en el host]
    WT --> VALID[Validar configuración Compose]
    VALID --> BK[Crear y verificar backup PostgreSQL]
    BK --> BUILD[Construir imágenes versionadas]
    BUILD --> MIG{¿Hay migración?}
    MIG -->|Sí| ALEMBIC[Ejecutar Alembic antes del rollout]
    MIG -->|No| ROLL
    ALEMBIC --> ROLL[Recrear backend y frontend]
    ROLL --> NGINX[Reiniciar Nginx para refrescar destinos]
    NGINX --> CHECK[Smoke tests HTTPS y health/version]
```

Buenas prácticas para mantener este flujo seguro y recuperable:

1. No desplegar desde un checkout modificado ni editar código directamente en el host; conservar `.env` y secretos fuera de Git.
2. Verificar el backup antes de la migración y hacer periódicamente restauraciones de prueba en un entorno aislado. Una copia que nunca se ha restaurado no demuestra recuperabilidad.
3. Diseñar migraciones compatibles con la versión anterior (expand/contract) cuando sea posible; documentar un procedimiento de rollback y no depender de revertir una migración destructiva.
4. Publicar artefactos inmutables identificados por commit/tag; añadir CI con pruebas, análisis de dependencias e imágenes, y despliegue gradual cuando el entorno lo permita.
5. Comprobar salud de dependencias y rutas críticas tras el despliegue, y alertar ante errores, falta de espacio, expiración TLS o backups atrasados.

## Arquitectura objetivo: crecimiento con resiliencia

La propuesta evita introducir Kubernetes por defecto: puede implementarse con servicios gestionados y un balanceador, manteniendo API y workers sin estado. El despliegue multi-zona, las réplicas y los servicios gestionados deben elegirse según el presupuesto y los objetivos de recuperación acordados.

```mermaid
flowchart LR
    CLIENTES[Usuarios] --> EDGE[DNS / WAF / TLS]
    EDGE --> LB[Balanceador de carga]

    subgraph ZONEA[Zona de disponibilidad A]
        FE1[Frontend sin estado]
        API1[API sin estado]
        W1[Worker]
    end
    subgraph ZONEB[Zona de disponibilidad B]
        FE2[Frontend sin estado]
        API2[API sin estado]
        W2[Worker]
    end

    LB --> FE1
    LB --> FE2
    LB --> API1
    LB --> API2
    API1 --> PG[(PostgreSQL gestionado<br/>HA y recuperación a un punto en el tiempo)]
    API2 --> PG
    API1 --> CACHE[(Redis gestionado<br/>cache / rate limits)]
    API2 --> CACHE
    API1 --> Q[Cola durable]
    API2 --> Q
    Q --> W1
    Q --> W2
    W1 --> EXT[Email / pagos / WhatsApp]
    W2 --> EXT
    API1 --> OBJ[(Object storage cifrado)]
    API2 --> OBJ
    PG --> BK[Backups cifrados<br/>fuera del dominio de fallo]
    OBJ --> BK

    subgraph OBS[Observabilidad y operación]
        MON[Métricas, logs, trazas y alertas]
        RUN[Runbooks y pruebas de recuperación]
    end
    FE1 -.-> MON
    FE2 -.-> MON
    API1 -.-> MON
    API2 -.-> MON
    W1 -.-> MON
    W2 -.-> MON
    PG -.-> MON
    Q -.-> MON
    MON --> RUN
```

### Decisiones y objetivos que deben validarse

| Área | Recomendación | Cómo demostrarla |
|---|---|---|
| Aplicación | Ejecutar dos o más réplicas sin estado detrás del balanceador; separar workers de las peticiones HTTP. | Detener una réplica y verificar que las peticiones siguen atendidas; comprobar que no se duplican tareas. |
| Tareas asíncronas | Usar una cola durable, consumidores idempotentes, reintentos limitados y cola de mensajes fallidos. | Inyectar indisponibilidad temporal del proveedor y verificar reintentos, deduplicación y recuperación. |
| Persistencia | PostgreSQL gestionado con alta disponibilidad, backups/PITR y alertas; almacenamiento de objetos cifrado si se guardan archivos. | Restauración periódica y medición de RPO/RTO; documentar el resultado alcanzado, no solo el objetivo. |
| Cache | Redis para cache o coordinación de vida corta; no convertirlo en la única copia de trabajos o datos críticos. | Simular pérdida de Redis y verificar degradación controlada y recuperación. |
| Seguridad de red | Mantener DB, Redis y cola en subredes privadas; permitir solo los flujos necesarios desde API/workers. | Revisar reglas de entrada/salida y verificar que los servicios de datos no tienen endpoint público. |
| Operación | Centralizar logs/métricas, alertar sobre errores y capacidad, y mantener runbooks de incidentes y restauración. | Ejecutar ejercicios de fallo y registrar duración, impacto y acciones correctivas. |
| Objetivos | Acordar RPO/RTO y disponibilidad según el nivel de servicio requerido antes de elegir costes/servicios. | Medirlos en pruebas de recuperación; no afirmar HA ni RPO/RTO sin evidencia. |

La arquitectura objetivo reduce puntos únicos de fallo, pero no elimina los fallos de proveedor, zona, configuración o despliegue. La resiliencia debe verificarse con ejercicios y restauraciones periódicas; un diagrama o una réplica adicional no constituyen por sí solos una garantía de disponibilidad.