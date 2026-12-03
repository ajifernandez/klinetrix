# Videoconsulta autohospedada con LiveKit

## Alcance y estado

Telemed incluye una integración **opcional y experimental** con LiveKit Server, software de código abierto con licencia Apache-2.0. Los Compose de producción dejan la videoconsulta deshabilitada por defecto. LiveKit solo se activa al configurar explícitamente `VIDEO_PROVIDER=livekit` y el perfil Compose `livekit`; Jitsi se puede elegir explícitamente con `VIDEO_PROVIDER=jitsi`.

Esta integración no certifica ni garantiza cumplimiento RGPD, LOPDGDD, normativa sanitaria, requisitos de conservación o reglas de contratación pública. El alojamiento propio evita enviar el medio a una nube de vídeo gestionada, pero el responsable de la operación sigue teniendo que proteger la infraestructura, definir roles legales, contratos, retención, gestión de incidentes y derechos de los interesados. No se deben tratar datos reales hasta una revisión jurídica y de seguridad independiente.

Durante el piloto: solo datos sintéticos; grabación, transcripción y egress desactivados; sin almacenar audio/vídeo. No incluir nombre, email, paciente, clínica o motivo clínico en los nombres de sala, identidad LiveKit, metadata ni logs.

## Arquitectura

- El backend crea una sala opaca, limitada a dos participantes, y firma JWT temporales con permisos mínimos. La clave API/secret solo vive en backend y LiveKit; el navegador recibe el JWT de participante y una URL `wss://`.
- El médico debe estar autenticado, pertenecer a la clínica de la consulta y ser el profesional asignado. El paciente obtiene un JWT únicamente con el enlace de sala de espera HMAC vigente y cuando la consulta está `in_progress`; la capacidad se guarda temporalmente en `sessionStorage` y se envía en el cuerpo POST, no como query de la URL LiveKit.
- El token de LiveKit expira entre 5 y 60 minutos (5 por defecto). La capacidad del enlace del paciente no se copia al token ni se devuelve en consultas/API.
- LiveKit self-hosted no ofrece revocación individual del JWT ya emitido. Al terminar la consulta se elimina la sala y se deja de emitir tokens, pero un token copiado podría intentar volver a unirse hasta su expiración; el TTL corto reduce esa ventana, no la elimina de inmediato. Por eso esta integración solo se probará con datos sintéticos.
- `VIDEO_PROVIDER=jitsi` conserva el flujo existente; `disabled` impide iniciar vídeo. LiveKit no cambia por sí solo las citas existentes ni elimina los contenedores Jitsi.
- No se configura grabación, chat persistente, analítica de contenido ni bots.

## Preparación (sin activar el proveedor)

1. Crear un API key y secret aleatorios solo para la instancia self-hosted (por ejemplo, `openssl rand -hex 8` para el key y `openssl rand -hex 32` para el secret). Usar el formato hexadecimal para que la interpolación YAML no se rompa; no reutilizar claves de aplicación ni añadirlos a Git, capturas, tickets o URLs.
2. Mantener el host `meet.familia-jimenez.es` en Cloudflare y cambiar su Proxy Host de NPM **solo durante la ventana de activación**: destino `http://192.168.1.136:7880`, WebSockets activados y certificado/Force SSL. El puerto `7880` no se publica desde el router; el acceso al origen queda limitado a NPM/LAN.
3. En variables privadas de Dockge: `COMPOSE_PROFILES=livekit`, `VIDEO_PROVIDER=livekit`, `LIVEKIT_PUBLIC_URL=wss://meet.familia-jimenez.es`, `LIVEKIT_INTERNAL_URL=http://livekit:7880`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET`, `LIVEKIT_TOKEN_TTL_MINUTES=5`.
4. Configurar `DOCKER_HOST_LAN_IP` con la IP LAN fija/reservada del host Docker y revisar los puertos mapeados en el Compose usado por Dockge. `rtc.use_external_ip` detecta la IP pública al iniciar mediante DNS/STUN de salida desde el servidor; esa consulta no transporta medios de pacientes, pero revela la dirección pública de red al servicio STUN configurado. Si el ISP la cambia, recrea LiveKit y verifica que anuncia la nueva dirección. El perfil no arranca por defecto; no uses `docker compose down -v`.

## Red necesaria para el piloto

`7880/TCP` es señalización HTTP/WebSocket entre NPM y LiveKit; solo NPM/LAN deben alcanzar el puerto del host. Los medios WebRTC no atraviesan el proxy HTTP: la configuración piloto reserva `50000–50100/UDP` para RTC y `50101–50200/UDP` para relays TURN; TURN escucha también en UDP `3478`. `7881/TCP` se habilita como ruta ICE/TCP opcional. Para pruebas externas, el router debe reenviar UDP `3478` y `50000–50200`, más TCP `7881`, a la IP LAN fijada en `DOCKER_HOST_LAN_IP`; Proxmox/host deben permitir esos mismos destinos. El dominio principal `meet` puede seguir proxied para WSS; no se necesita publicar `7880` desde el router. El rango UDP limitado es para piloto de bajo volumen, no una afirmación de capacidad de producción. No abras la base de datos, Redis, API keys ni el panel Dockge.

TURN/UDP no resuelve redes que bloquean UDP. Esta configuración **no incluye TURN/TLS en 443**: NPM ya ocupa 443 para HTTPS y no puede hacer proxy HTTP/WebSocket de TURN/TLS. En consecuencia, algunas redes corporativas aún pueden fallar; no afirmar cobertura universal. Si se requiere relay TLS por 443, hace falta una arquitectura L4/IP adicional, un segundo endpoint público o un proveedor TURN aprobado, con revisión de seguridad propia.

## Pruebas y activación

Antes de ofrecerlo:

- Probar en una clínica aislada con datos sintéticos; comprobar token expirado/inválido, rol equivocado, consulta de otro tenant, addon deshabilitado y sala terminada.
- Probar Chrome/Firefox/Safari móvil desde dos redes externas distintas: audio, vídeo, permiso denegado, reconexión y cierre; revisar `candidate-pair` y errores sin guardar SDP/credenciales ICE.
- Confirmar que no hay grabaciones/egress; comprobar qué metadatos de conexión (incluidas IPs) registran LiveKit, Nginx y el host, limitar acceso/retención y verificar que no se escriben JWT, SDP, PII ni payloads multimedia en logs. Rotar keys si se exponen.
- Verificar restauración y borrado de la clínica de prueba; revisar el estado operativo y consumo de CPU/red bajo una llamada.
- Conseguir revisión jurídica/documental de RGPD y normativa aplicable antes de cualquier dato real; autoalojamiento y licencia abierta no equivalen a cumplimiento.

Si una prueba falla, volver a `VIDEO_PROVIDER=jitsi` o `disabled`, quitar `COMPOSE_PROFILES=livekit` y restaurar el Proxy Host anterior. No borrar salas/volúmenes de otros servicios como parte del rollback.

## Fuentes

- [LiveKit self-hosted deployment](https://docs.livekit.io/transport/self-hosting/deployment) — configuración, puertos, autodetección de IP externa y TURN.
- [LiveKit self-hosted deployments](https://docs.livekit.io/deploy/custom/deployments) — responsabilidades operativas de quien autoalberga.
- [LiveKit Server (licencia y releases)](https://github.com/livekit/livekit).

## Estado de entrega — 2026-12-03

- Implementación en la rama `chore/telemed-self-hosted-livekit`, PR [#94](https://github.com/ajifernandez/telemed/pull/94). No está fusionada ni desplegada; no se ha cambiado el firewall, NPM ni la configuración de Dockge.
- Los tres Compose dejan `VIDEO_PROVIDER=disabled` por defecto. Jitsi sigue sin considerarse funcional desde redes externas; LiveKit permanece opt-in y no se probó una llamada real de audio/vídeo desde Internet.
- Migración pendiente para cualquier despliegue: `add_livekit_video_rooms` añade `video_provider` y `video_room_name` a `consultations`.
- En el CI del head anterior, frontend Cypress stubbed y typecheck pasaron; backend pytest reportó 21 fallos y Gitleaks detectó una cadena de prueba ficticia. La rama se consolida al guardar este estado para eliminarla del historial; los cambios de `requirements.txt` y `ENV` destinados a corregir fallos conocidos aún no se han validado con un CI nuevo.
- La suite backend local completa se agotó por timeout en el 74%, sin fallos reportados antes del corte. La validación no está completa: no fusionar ni desplegar basándose solo en estos resultados.
- Próximo paso al retomar: revisar el nuevo CI de la PR, resolver cualquier fallo backend restante y no fusionar hasta tener los checks requeridos en verde. Después validar migración, puertos/proxy y una llamada sintética externa antes de decidir si se habilita.
- La videoconsulta autohospedada no constituye cumplimiento legal. Mantener el proveedor deshabilitado y usar solo datos sintéticos hasta revisión jurídica/seguridad y validación técnica completa.