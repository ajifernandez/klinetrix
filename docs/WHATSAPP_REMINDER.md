# WhatsApp en Klinetrix y aplicación independiente

## Integración de Klinetrix (uso recomendado)

En Klinetrix, la sesión de WhatsApp se ejecuta en el servidor Docker. La clínica **no configura una IP ni una URL**, no instala software en recepción y no necesita dejar un ordenador encendido.

1. En Klinetrix, abre **Recordatorios por WhatsApp → Vincular WhatsApp**.
2. Escanea el QR desde el teléfono que tiene la cuenta remitente: **WhatsApp → Ajustes → Dispositivos vinculados → Vincular un dispositivo**. Se puede hacer desde cualquier equipo con sesión en Klinetrix.
3. La vinculación queda guardada en el volumen privado del servidor. El nombre y número remitente se guardan cifrados en la base de datos; la interfaz solo muestra el número enmascarado.
4. Los envíos manuales, por turno y automáticos se guardan cifrados en PostgreSQL y los procesa el worker del servidor. Se pueden consultar en **Últimos envíos**; los recordatorios automáticos se marcan como enviados solo tras una respuesta de éxito.
5. Tras 10 minutos sin trabajo, Chromium se cierra, pero no se cierra la sesión de WhatsApp ni se borran sus credenciales. El próximo envío reanuda el navegador automáticamente.

Los envíos fallidos recuperables se reintentan hasta cinco intentos con pausas crecientes. Los fallos finales se conservan para revisión. Como cualquier integración con WhatsApp Web, un corte del proceso justo después de que WhatsApp acepte un mensaje y antes de guardar la confirmación puede provocar un reintento duplicado; no se promete entrega exactamente una vez.

**Despliegue:** `WHATSAPP_REMINDER_URL` es una dirección interna de Docker, no un dato que deba pedir la clínica. No publiques el puerto 3000. Conserva el volumen `whatsapp_data` y la misma `ENCRYPTION_KEY` para que sobrevivan las sesiones y se puedan descifrar trabajos pendientes. Revisa `infra/whatsapp-reminder/README.md` para los detalles operativos del servicio interno.

## Aplicación independiente (no es el modo integrado de Klinetrix)

Las instrucciones locales y VPS que siguen corresponden a la aplicación independiente `whatsapp-reminder`. No las uses para configurar el add-on de Klinetrix ni solicites a una clínica la IP del PC de recepción.

---

## 1. Opción A — Instalación local (ordenador de recepción)

### 1.1. Requisitos

- **Node.js 18+** (versión LTS desde <https://nodejs.org>).
- Un teléfono con WhatsApp encendido y con internet.

### 1.2. Instalación

```bash
# Clonar o copiar la carpeta whatsapp-reminder al ordenador
cd whatsapp-reminder
npm install    # solo la primera vez
npm start      # abre http://localhost:3000
```

O, más sencillo: doble clic en `Iniciar.bat` (Windows) o `Iniciar.sh` (Linux/macOS).

### 1.3. Primera conexión con WhatsApp

1. Abre `http://localhost:3000`.
2. Pulsa **Conectar WhatsApp**.
3. Escanea el QR con el móvil: **WhatsApp → Ajustes → Dispositivos vinculados → Vincular dispositivo**.
4. El estado pasará a **Conectado**. La sesión se guarda; no hace falta escanear de nuevo.

### 1.4. Personalizar el mensaje

En la sección **Mensaje a enviar** edita la plantilla. Variables disponibles:

| Variable | Descripción |
|---|---|
| `{nombre}` | Nombre del paciente |
| `{telefono}` | Teléfono |
| `{fecha}` | Fecha de la cita |
| `{hora}` | Hora de la cita |
| `{especialidad}` | Tipo de consulta |

**Mensaje por defecto:**

```
Hola {nombre}, te recordamos tu cita de {especialidad} el día {fecha} a las {hora}. Si no puedes asistir, avísame. ¡Gracias!
```

### 1.5. Branding de la clínica

En la configuración (`data/config.json`) se puede personalizar la apariencia:

```json
{
  "clinica": {
    "nombre": "Clínica Ejemplo",
    "logo": "URL_DEL_LOGO",
    "colorPrimario": "#2563eb"
  }
}
```

También es posible definir **mensajes por especialidad** en lugar de un mensaje global:

```json
{
  "mensajes": {
    "revisión": "Hola {nombre}, recordatorio de revisión el {fecha} a las {hora}.",
    "nutrición": "Hola {nombre}, tu cita de nutrición es el {fecha} a las {hora}.",
    "default": "Hola {nombre}, te recordamos tu cita el {fecha} a las {hora}."
  }
}
```

### 1.6. Añadir citas

- Manualmente: pulsa **+ Añadir fila** y rellena nombre, teléfono, fecha, hora y especialidad.
- Importando: **Importar citas** acepta Excel, CSV, PDF o imagen (OCR).

El teléfono debe ir en formato internacional **sin `+`** (ejemplo España: `34612345678`).

### 1.7. Enviar recordatorios

1. Verifica que el estado sea **Conectado**.
2. Pulsa **Enviar recordatorios**.
3. Observa el progreso y el registro de envíos.

La aplicación hace pausas automáticas entre envíos para simular uso humano y evitar bloqueos.

### 1.8. Dónde se guardan los datos

| Archivo | Contenido |
|---|---|
| `data/citas.json` | Citas guardadas |
| `data/config.json` | Plantilla del mensaje, branding, motor |
| `.wwebjs_auth/` | Sesión de WhatsApp (no borrar) |

### 1.9. Cerrar la aplicación

Usa el botón **⏻ Apagar** de la cabecera. No cierres la ventana de terminal a la fuerza, ya que puede dejar procesos colgados.

---

## 2. Opción B — Despliegue en VPS con Docker

Ideal para no depender de un PC encendido en la clínica. La aplicación corre en un servidor remoto y se accede desde el navegador.

### 2.1. Requisitos

- Servidor Linux con **Docker** y **Docker Compose**.
- Puerto `3000` accesible (recomendable poner un reverse proxy con HTTPS).

### 2.2. Arrancar el servicio

```bash
cd whatsapp-reminder
docker compose up -d
docker compose logs -f
```

### 2.3. Primera conexión

Abre `http://TU_SERVIDOR:3000` en el navegador y vincula WhatsApp escaneando el QR. Los datos y la sesión persisten en volúmenes Docker.

### 2.4. Variables de entorno

| Variable | Descripción |
|---|---|
| `PORT` | Puerto de la app (por defecto `3000`) |
| `LATIDO_URL` | URL del servidor de soporte (dejar vacía para desactivar) |
| `DIAG_URL` | URL para recibir informes de diagnóstico |

### 2.5. Reverse proxy con HTTPS

Recomendable usar **Nginx Proxy Manager** o similar para exponer la app con HTTPS:

```
https://whatsapp.tuclinica.com → http://localhost:3000
```

---

## 3. Servidor de soporte remoto (monitorización)

Opcional. Permite ver el estado de conexión de todas las clínicas desde una web centralizada.

### 3.1. Despliegue con Dockge

En Dockge, crea un nuevo stack con este `compose.yaml`:

```yaml
services:
  soporte:
    build: https://github.com/ajifernandez/whatsapp-reminder.git#main:soporte-server
    pull_policy: build
    restart: unless-stopped
    ports:
      - "3100:3000"
    environment:
      DATA_DIR: /data
      ADMIN_USER: admin
      ADMIN_PASS: tu-contraseña-segura
    volumes:
      - soporte-data:/data

volumes:
  soporte-data:
```

### 3.2. Configurar las clínicas

En cada instalación de whatsapp-reminder, la casilla **Avisar a soporte del estado de la conexión** debe estar activada (por defecto lo está). La URL del servidor de soporte se configura en la variable `DIAG_URL` de `server.js`.

### 3.3. Acceder al panel

Abre `http://TU_SERVIDOR:3100/clinicas` con las credenciales de administración. La web muestra:

- Estado de cada clínica (OK, Con problemas, Desconectado, Sin señal, Apagada).
- Disponibilidad de los últimos 14 días.
- Historial de transiciones de estado.
- Botón para pedir diagnóstico remoto.

---

## 4. Actualizaciones automáticas

La aplicación se actualiza sola desde GitHub al iniciar. Para publicar una nueva versión:

1. Sube el número de `version` en `package.json`.
2. Haz `git push` con los tags: `git tag vX.Y.Z && git push --tags`.

Las instalaciones se actualizarán al reiniciar. El freno de versión mayor evita que una `3.0` se instale sin confirmación explícita.

### Canales de actualización

- **Estable** (por defecto): solo actualiza dentro de la misma versión mayor (2.x → 2.x).
- **Beta**: `node update.js canal v3` para seguir una rama beta sin freno de versión.
- **Volver a estable**: `node update.js canal main`.

### Downgrade

```bash
node update.js 2.1.11    # vuelve a una versión concreta
node update.js latest    # vuelve a seguir la última
```

---

## 5. Solución de problemas

### No aparece el QR

- Espera unos segundos y recarga la página.
- Verifica que el equipo tenga conexión a internet.
- Revisa que haya RAM disponible (Chromium necesita ~500 MB libres).

### WhatsApp se desconecta

- Comprueba que el móvil esté encendido y con internet.
- Pulsa **Conectar WhatsApp** de nuevo.
- Si aparece "Error de autenticación", el teléfono desvinculó la sesión: hay que escanear el QR de nuevo.

### Un número no recibe el mensaje

- El teléfono debe tener prefijo internacional sin `+`, espacios ni guiones.
- Verifica que el número tenga WhatsApp activo.
- Revisa que la cita tenga fecha y hora rellenas.

### Conexión lenta o cuelgue

Abre `http://localhost:3000/api/diagnostico` para ver el informe de diagnóstico. Campos clave:

- `ramLibreMB`: si es < 500, Chromium se arrastra.
- `redWhatsApp`: si Node llega a `web.whatsapp.com` pero Chromium no, puede ser un antivirus o cortafuegos.
- `lockYaExistiaAlArrancar`: indica que hubo un cierre brusco la vez anterior.

### Último recurso

Borrar `.wwebjs_auth/` pierde la sesión de WhatsApp y obliga a volver a vincular. Úsalo solo si nada más funciona.

---

## 6. Resumen rápido

| Paso | Acción |
|---|---|
| 1 | Instala Node.js 18+ |
| 2 | `npm install` + `npm start` (o doble clic en el lanzador) |
| 3 | Abre `http://localhost:3000` |
| 4 | Conecta WhatsApp escaneando el QR |
| 5 | Personaliza el mensaje y el branding de la clínica |
| 6 | Añade o importa citas |
| 7 | Envía recordatorios |
