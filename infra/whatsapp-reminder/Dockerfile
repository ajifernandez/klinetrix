# WhatsApp Reminder para Telemed
# Copia específica de whatsapp-reminder para las sesiones multi-clínica de Telemed.
# Solo el backend interno puede gestionar sesiones y enviar mensajes con API key.

FROM node:20-bookworm-slim

# Chromium y dependencias para whatsapp-web.js
RUN apt-get update && apt-get install -y --no-install-recommends \
    chromium \
    && rm -rf /var/lib/apt/lists/*

# Variables para puppeteer
ENV PUPPETEER_SKIP_CHROMIUM_DOWNLOAD=true
ENV PUPPETEER_EXECUTABLE_PATH=/usr/bin/chromium

WORKDIR /app

# Copiar dependencias primero (mejor caché de Docker)
COPY package.json package-lock.json* ./
RUN npm install --production

# Copiar el resto del código
COPY . .

# Puerto de la aplicación
EXPOSE 3000

# Desactivar auto-actualización desde GitHub en Docker (la imagen ya es la versión)
ENV WR_SIN_ACTUALIZAR=1

# Desactivar latido a soporte externo (no aplica en telemed)
ENV LATIDO_URL=
ENV DIAG_URL=

# API key para autenticación (debe configurarse en docker-compose)
# ENV WHATSAPP_API_KEY=<generar-contra-segura>

CMD ["node", "server.js"]
