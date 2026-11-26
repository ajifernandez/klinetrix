const fs = require('fs');
const path = require('path');

const DEFAULT_QR_TTL_MS = 2 * 60 * 1000;
const DEFAULT_CONNECT_TIMEOUT_MS = 90 * 1000;
const DEFAULT_CONNECT_COOLDOWN_MS = 30 * 1000;

function managerError(message, statusCode = 400) {
  return Object.assign(new Error(message), { statusCode });
}

function clinicIdNormalizado(value) {
  const raw = String(value ?? '');
  if (!/^[1-9]\d{0,8}$/.test(raw)) throw managerError('clinicId debe ser un entero positivo', 400);
  const id = Number(raw);
  if (!Number.isSafeInteger(id)) throw managerError('clinicId no es válido', 400);
  return id;
}

function normalizarTelefono(telefono) {
  const numero = String(telefono ?? '').replace(/\D/g, '');
  const normalizado = /^[6789]\d{8}$/.test(numero) ? '34' + numero : numero;
  if (normalizado.length < 10 || normalizado.length > 15) throw managerError('El teléfono no es válido', 400);
  return normalizado;
}

function createSessionManager({
  motor,
  sessionsDir = path.join(__dirname, 'data', 'clinic-sessions'),
  qrCode,
  maxSessions = 25,
  maxConcurrentStarts = 2,
  qrTtlMs = DEFAULT_QR_TTL_MS,
  connectTimeoutMs = DEFAULT_CONNECT_TIMEOUT_MS,
  connectCooldownMs = DEFAULT_CONNECT_COOLDOWN_MS,
  idleTimeoutMs = Number(process.env.WHATSAPP_SESSION_IDLE_MS) || 10 * 60 * 1000,
  now = Date.now,
  logger = () => {}
}) {
  if (!motor || typeof motor.crear !== 'function') throw new TypeError('Se requiere un motor de WhatsApp');
  if (!qrCode || typeof qrCode.toDataURL !== 'function') throw new TypeError('Se requiere un generador de QR');

  const root = path.resolve(sessionsDir);
  const sesiones = new Map();
  const capacidad = Math.max(1, Number(maxSessions) || 25);
  const limiteArranques = Math.max(1, Number(maxConcurrentStarts) || 2);
  let arranquesActivos = 0;
  const colaArranques = [];

  function rutas(clinicId) {
    const clinicDir = path.join(root, String(clinicId));
    return {
      clinicDir,
      authDir: path.join(clinicDir, motor.nombre || 'whatsapp'),
      cacheDir: path.join(clinicDir, `${motor.nombre || 'whatsapp'}-cache`)
    };
  }

  function estaActiva(entry) {
    return sesiones.get(entry.clinicId) === entry;
  }

  function limpiarTemporizador(entry) {
    if (entry.timeout) clearTimeout(entry.timeout);
    entry.timeout = null;
  }

  function programarTimeout(entry, generation) {
    limpiarTemporizador(entry);
    entry.timeout = setTimeout(() => {
      if (!estaActiva(entry) || entry.generation !== generation || !['connecting', 'authenticating'].includes(entry.state)) return;
      entry.generation++;
      entry.timeout = null;
      entry.state = 'error';
      entry.qr = null;
      entry.qrExpiresAtMs = null;
      entry.error = 'La conexión tardó demasiado. Solicita un QR nuevo para intentarlo otra vez.';
      const timedOutClient = entry.client;
      entry.client = null;
      apagarCliente(timedOutClient).catch(() => {});
    }, connectTimeoutMs);
    if (entry.timeout.unref) entry.timeout.unref();
  }

  function limpiarTemporizadorInactividad(entry) {
    if (entry.idleTimer) clearTimeout(entry.idleTimer);
    entry.idleTimer = null;
  }

  function programarPausa(entry) {
    limpiarTemporizadorInactividad(entry);
    if (!idleTimeoutMs || idleTimeoutMs < 1) return;
    entry.idleTimer = setTimeout(async () => {
      if (!estaActiva(entry) || entry.state !== 'connected' || !entry.client) return;
      const client = entry.client;
      entry.client = null;
      entry.state = 'sleeping';
      entry.qr = null;
      entry.qrExpiresAtMs = null;
      entry.suspending = true;
      await apagarCliente(client);
      entry.suspending = false;
      logger(entry.clinicId, 'info', 'Sesión WhatsApp pausada por inactividad; las credenciales se conservan.');
    }, idleTimeoutMs);
    if (entry.idleTimer.unref) entry.idleTimer.unref();
  }

  function status(entry) {
    let qrExpired = false;
    if (entry.qr && now() >= entry.qrExpiresAtMs) {
      entry.qr = null;
      qrExpired = true;
    } else if (entry.qrExpiresAtMs && now() >= entry.qrExpiresAtMs) {
      qrExpired = true;
    }
    let sender = null;
    try {
      sender = entry.client && typeof entry.client.identidad === 'function' ? entry.client.identidad() : null;
    } catch (_) { /* identity is optional diagnostic metadata */ }
    return {
      clinicId: entry.clinicId,
      state: entry.state,
      qr: entry.qr,
      qrExpiresAt: entry.qrExpiresAtMs ? new Date(entry.qrExpiresAtMs).toISOString() : null,
      qrExpired,
      error: entry.error,
      connectedAt: entry.connectedAt ? new Date(entry.connectedAt).toISOString() : null,
      sessionSaved: entry.state === 'connected' || entry.state === 'sleeping',
      sender
    };
  }

  function estadoSinSesion(clinicId) {
    return { clinicId, state: 'not_linked', qr: null, qrExpiresAt: null, qrExpired: false, error: null, connectedAt: null };
  }

  function crearEntrada(clinicId, state = 'connecting') {
    return {
      clinicId,
      state,
      qr: null,
      qrExpiresAtMs: null,
      error: null,
      connectedAt: null,
      client: null,
      timeout: null,
      idleTimer: null,
      suspending: false,
      lastAttemptAt: null,
      generation: 0
    };
  }

  async function apagarCliente(client, logout = false) {
    if (!client) return;
    if (logout && typeof client.cerrarSesion === 'function') {
      let timeout;
      try {
        await Promise.race([
          Promise.resolve().then(() => client.cerrarSesion()).catch(() => {}),
          new Promise((resolve) => { timeout = setTimeout(resolve, 10000); })
        ]);
      } finally {
        if (timeout) clearTimeout(timeout);
      }
    }
    if (typeof client.apagar === 'function') await Promise.resolve(client.apagar()).catch(() => {});
    else if (typeof client.descartar === 'function') client.descartar();
  }

  function iniciarSiguiente() {
    while (arranquesActivos < limiteArranques && colaArranques.length) {
      const { entry, generation } = colaArranques.shift();
      if (!estaActiva(entry) || entry.generation !== generation) continue;
      arranquesActivos++;
      void iniciarCliente(entry, generation).finally(() => {
        arranquesActivos--;
        iniciarSiguiente();
      });
    }
  }

  async function iniciarCliente(entry, generation) {
    const locations = rutas(entry.clinicId);
    let client = null;
    try {
      programarTimeout(entry, generation);

      await fs.promises.mkdir(locations.clinicDir, { recursive: true, mode: 0o700 });
      await fs.promises.chmod(locations.clinicDir, 0o700).catch(() => {});
      await fs.promises.mkdir(locations.authDir, { recursive: true, mode: 0o700 });
      await fs.promises.chmod(locations.authDir, 0o700).catch(() => {});

      if (typeof motor.prepararArranque === 'function') {
        const huerfanos = await motor.prepararArranque(
          (tipo, texto) => logger(entry.clinicId, tipo, texto),
          locations
        );
        if (huerfanos) logger(entry.clinicId, 'aviso', `Se cerraron ${huerfanos} procesos de Chromium huérfanos.`);
      }
      if (!estaActiva(entry) || entry.generation !== generation) return;

      client = motor.crear({
        ...locations,
        clinicId: entry.clinicId,
        timeoutMs: connectTimeoutMs,
        log: (tipo, texto) => logger(entry.clinicId, tipo, texto)
      });
      entry.client = client;

      client.on('qr', async (value) => {
        if (!estaActiva(entry) || entry.generation !== generation || entry.state !== 'connecting') return;
        try {
          const dataUrl = await qrCode.toDataURL(value, { width: 320, margin: 1 });
          if (!estaActiva(entry) || entry.generation !== generation || entry.state !== 'connecting') return;
          entry.qr = dataUrl;
          entry.qrExpiresAtMs = now() + qrTtlMs;
        } catch (error) {
          entry.error = 'No se pudo generar el código QR';
          logger(entry.clinicId, 'error', entry.error);
        }
      });
      client.on('autenticado', () => {
        if (!estaActiva(entry) || entry.generation !== generation || entry.state !== 'connecting') return;
        entry.state = 'authenticating';
        entry.qr = null;
        entry.qrExpiresAtMs = null;
        entry.error = null;
        programarTimeout(entry, generation);
      });
      client.on('listo', () => {
        if (!estaActiva(entry) || entry.generation !== generation) return;
        limpiarTemporizador(entry);
        entry.state = 'connected';
        entry.qr = null;
        entry.qrExpiresAtMs = null;
        entry.error = null;
        entry.connectedAt = now();
        programarPausa(entry);
      });
      client.on('fallo_auth', (message) => {
        if (!estaActiva(entry) || entry.generation !== generation) return;
        limpiarTemporizador(entry);
        entry.state = 'error';
        entry.qr = null;
        entry.qrExpiresAtMs = null;
        entry.error = String(message || 'Error de autenticación').slice(0, 240);
        entry.client = null;
        logger(entry.clinicId, 'error', 'Falló la autenticación de la sesión de WhatsApp.');
        apagarCliente(client).catch(() => {});
      });
      client.on('desconectado', (reason) => {
        if (!estaActiva(entry) || entry.generation !== generation) return;
        if (entry.suspending) return;
        limpiarTemporizador(entry);
        limpiarTemporizadorInactividad(entry);
        entry.state = 'disconnected';
        entry.qr = null;
        entry.qrExpiresAtMs = null;
        entry.connectedAt = null;
        entry.error = String(reason || 'Sesión desconectada').slice(0, 240);
        entry.client = null;
        apagarCliente(client).catch(() => {});
      });

      await client.iniciar();
    } catch (error) {
      if (!estaActiva(entry) || entry.generation !== generation) return;
      limpiarTemporizador(entry);
      entry.state = 'error';
      entry.qr = null;
      entry.qrExpiresAtMs = null;
      entry.error = String(error && error.message || 'No se pudo iniciar WhatsApp').slice(0, 240);
      entry.client = null;
      logger(entry.clinicId, 'error', 'No se pudo iniciar la sesión de WhatsApp.');
      await apagarCliente(client);
    }
  }

  async function connect(value, { restoring = false } = {}) {
    const clinicId = clinicIdNormalizado(value);
    let entry = sesiones.get(clinicId);
    const qrCaducado = entry?.state === 'connecting' && entry.qrExpiresAtMs && now() >= entry.qrExpiresAtMs;
    if (entry && ['connecting', 'authenticating', 'connected'].includes(entry.state) && !qrCaducado) return status(entry);

    if (qrCaducado) {
      limpiarTemporizador(entry);
      entry.generation++;
      const staleClient = entry.client;
      entry.client = null;
      entry.qr = null;
      entry.qrExpiresAtMs = null;
      entry.lastAttemptAt = null;
      await apagarCliente(staleClient);
    }

    const activas = [...sesiones.values()].filter((item) => item !== entry && ['connecting', 'authenticating', 'connected'].includes(item.state)).length;
    if (activas >= capacidad) throw managerError('Se alcanzó el límite de sesiones WhatsApp activas', 429);

    const time = now();
    if (!restoring && entry && entry.lastAttemptAt !== null && time - entry.lastAttemptAt < connectCooldownMs) {
      throw managerError('Espera antes de solicitar otro código QR', 429);
    }
    entry = entry || crearEntrada(clinicId);
    entry.state = 'connecting';
    entry.qr = null;
    entry.qrExpiresAtMs = null;
    entry.error = null;
    entry.connectedAt = null;
    entry.lastAttemptAt = time;
    entry.generation++;
    const generation = entry.generation;
    sesiones.set(clinicId, entry);
    colaArranques.push({ entry, generation });
    iniciarSiguiente();
    return status(entry);
  }

  async function getStatus(value) {
    const clinicId = clinicIdNormalizado(value);
    const entry = sesiones.get(clinicId);
    if (entry) return status(entry);
    try {
      if (typeof motor.sesionGuardada !== 'function') return estadoSinSesion(clinicId);
      if (await motor.sesionGuardada(rutas(clinicId).authDir)) {
        return { ...estadoSinSesion(clinicId), state: 'sleeping', sessionSaved: true };
      }
    } catch (_) { /* una sesión ilegible se muestra como no vinculada */ }
    return estadoSinSesion(clinicId);
  }

  async function disconnect(value) {
    const clinicId = clinicIdNormalizado(value);
    const entry = sesiones.get(clinicId);
    if (!entry) return estadoSinSesion(clinicId);

    sesiones.delete(clinicId);
    for (let i = colaArranques.length - 1; i >= 0; i--) {
      if (colaArranques[i].entry === entry) colaArranques.splice(i, 1);
    }
    entry.generation++;
    limpiarTemporizador(entry);
    limpiarTemporizadorInactividad(entry);
    const client = entry.client;
    entry.client = null;
    await apagarCliente(client, true);
    await fs.promises.rm(rutas(clinicId).clinicDir, { recursive: true, force: true });
    return estadoSinSesion(clinicId);
  }

  async function send(value, payload = {}) {
    const clinicId = clinicIdNormalizado(value);
    let entry = sesiones.get(clinicId);
    if (!entry || !['connected', 'connecting', 'authenticating'].includes(entry.state)) {
      let saved = false;
      try { saved = await motor.sesionGuardada(rutas(clinicId).authDir); } catch (_) { /* no saved credentials */ }
      if (!saved) throw managerError('WhatsApp no está vinculado para esta clínica; vincúlalo desde Telemed.', 409);
      await connect(clinicId, { restoring: true });
      entry = sesiones.get(clinicId);
    }
    const deadline = Date.now() + connectTimeoutMs + 5000;
    while (entry && ['connecting', 'authenticating'].includes(entry.state) && Date.now() < deadline) {
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    if (!entry || entry.state !== 'connected' || !entry.client) {
      throw managerError('No se pudo reanudar la sesión de WhatsApp; revisa su estado en Telemed.', 409);
    }
    limpiarTemporizadorInactividad(entry);
    const telefono = normalizarTelefono(payload.telefono);
    const texto = typeof payload.texto === 'string' ? payload.texto.trim() : '';
    if (!texto || texto.length > 4000) throw managerError('Falta el texto del mensaje (máx. 4000 caracteres)', 400);

    try {
      const id = await entry.client.idDe(telefono);
      if (!id) throw managerError('Ese número no tiene WhatsApp', 404);
      await entry.client.enviar(id, texto);
      const sender = typeof entry.client.identidad === 'function' ? entry.client.identidad() : null;
      programarPausa(entry);
      return { ok: true, sender };
    } catch (error) {
      programarPausa(entry);
      if (error.statusCode) throw error;
      throw managerError(error && error.sinRespuesta ? 'WhatsApp no responde' : 'No se pudo enviar el mensaje', 502);
    }
  }

  async function restore() {
    await fs.promises.mkdir(root, { recursive: true, mode: 0o700 });
    await fs.promises.chmod(root, 0o700).catch(() => {});
    const directories = await fs.promises.readdir(root, { withFileTypes: true }).catch(() => []);
    const ids = directories
      .filter((entry) => entry.isDirectory() && /^[1-9]\d{0,8}$/.test(entry.name))
      .map((entry) => Number(entry.name))
      .sort((a, b) => a - b);
    const saved = [];
    for (const clinicId of ids) {
      try {
        if (await motor.sesionGuardada(rutas(clinicId).authDir)) saved.push(clinicId);
      } catch (_) { /* una sesión dañada no bloquea la recuperación de las demás */ }
    }
    if (saved.length > capacidad) logger(null, 'aviso', `Hay ${saved.length} sesiones guardadas; solo se podrán usar hasta ${capacidad} simultáneamente.`);
    return saved.length;
  }

  async function close() {
    const entries = [...sesiones.values()];
    sesiones.clear();
    colaArranques.length = 0;
    await Promise.all(entries.map(async (entry) => {
      entry.generation++;
      limpiarTemporizador(entry);
      limpiarTemporizadorInactividad(entry);
      await apagarCliente(entry.client);
    }));
  }

  return { connect, getStatus, disconnect, send, restore, close };
}

module.exports = { createSessionManager, clinicIdNormalizado, normalizarTelefono };