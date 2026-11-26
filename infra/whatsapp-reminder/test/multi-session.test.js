const EventEmitter = require('events');
const fs = require('fs');
const os = require('os');
const path = require('path');
const assert = require('assert');
const { createSessionManager } = require('../multi-session-manager');

const pausa = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function crearMotorFalso(readyOnStart = false) {
  const clients = [];
  return {
    clients,
    nombre: 'falso',
    sesionGuardada: (authDir) => fs.existsSync(path.join(authDir, 'linked')),
    prepararArranque: async () => 0,
    crear(options) {
      const client = new EventEmitter();
      client.options = options;
      client.enviados = [];
      client.iniciar = async () => { if (readyOnStart) setImmediate(() => client.emit('listo')); };
      client.idDe = async (numero) => `${numero}@s.whatsapp.net`;
      client.enviar = async (id, texto) => client.enviados.push({ id, texto });
      client.identidad = () => ({ phone: '34612345678', id: '34612345678@c.us', name: 'Clínica Demo' });
      client.cerrarSesion = async () => { client.cerrado = true; };
      client.descartar = () => { client.descartado = true; };
      client.apagar = async () => {};
      clients.push(client);
      return client;
    }
  };
}

async function esperar(condicion) {
  for (let i = 0; i < 50; i++) {
    if (await condicion()) return;
    await pausa(5);
  }
  throw new Error('No se cumplió la condición de espera');
}

const ok = (mensaje) => console.log('OK  ' + mensaje);

(async () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'telemed-whatsapp-sessions-'));
  let ahora = 1000;
  const motor = crearMotorFalso();
  const manager = createSessionManager({
    motor,
    sessionsDir: root,
    qrCode: { toDataURL: async (qr) => `data:image/png;base64,${Buffer.from(qr).toString('base64')}` },
    maxSessions: 3,
    qrTtlMs: 100,
    connectCooldownMs: 0,
    now: () => ahora,
    logger: () => {}
  });
  const timedMotor = crearMotorFalso();
  const timedManager = createSessionManager({
    motor: timedMotor,
    sessionsDir: path.join(root, 'auth-timeout'),
    qrCode: { toDataURL: async (qr) => `data:image/png;base64,${Buffer.from(qr).toString('base64')}` },
    connectTimeoutMs: 600,
    qrTtlMs: 2000,
    connectCooldownMs: 0,
    idleTimeoutMs: 0,
    logger: () => {}
  });

  try {
    await manager.connect('11');
    await manager.connect('22');
    await esperar(() => motor.clients.length === 2);
    const clinicA = motor.clients.find((client) => client.options.clinicId === 11);
    const clinicB = motor.clients.find((client) => client.options.clinicId === 22);
    clinicA.emit('qr', 'QR-CLINIC-A');
    clinicB.emit('qr', 'QR-CLINIC-B');
    await esperar(async () => (await manager.getStatus('11')).qr);
    const statusA = await manager.getStatus('11');
    const statusB = await manager.getStatus('22');
    assert.match(statusA.qr, /UVItQ0xJTklDLUE=/);
    assert.match(statusB.qr, /UVItQ0xJTklDLUI=/);
    assert.notEqual(statusA.qr, statusB.qr, 'el QR de una clínica no debe sustituir al de otra');
    ok('dos clínicas mantienen QR distintos y aislados');

    clinicA.emit('listo');
    clinicB.emit('listo');
    assert.equal((await manager.getStatus('11')).state, 'connected');
    assert.equal((await manager.getStatus('22')).state, 'connected');
    await manager.send('11', { telefono: '612345678', texto: 'prueba A' });
    assert.deepEqual(clinicA.enviados, [{ id: '34612345678@s.whatsapp.net', texto: 'prueba A' }]);
    assert.deepEqual(clinicB.enviados, [], 'el envío de A no debe usar el cliente B');
    ok('estado y envío quedan asociados al cliente de su clínica');

    await manager.disconnect('11');
    assert.equal((await manager.getStatus('11')).state, 'not_linked');
    assert.equal((await manager.getStatus('22')).state, 'connected');
    assert.equal(clinicA.cerrado, true);
    assert.equal(fs.existsSync(path.join(root, '11')), false);
    assert.equal(fs.existsSync(path.join(root, '22')), true);
    ok('desconectar A elimina solo su sesión y conserva B');

    await manager.connect('33');
    await esperar(() => motor.clients.length === 3);
    const clinicC = motor.clients.find((client) => client.options.clinicId === 33);
    clinicC.emit('qr', 'QR-EXPIRED');
    await pausa(5);
    ahora += 101;
    const expired = await manager.getStatus('33');
    assert.equal(expired.qr, null);
    assert.equal(expired.qrExpired, true);
    ok('el QR temporal desaparece tras expirar');

    await manager.connect('33');
    await esperar(() => motor.clients.length === 4);
    const refreshedClinic = motor.clients.find((client) => client.options.clinicId === 33 && client !== clinicC);
    refreshedClinic.emit('qr', 'QR-REFRESHED');
    await esperar(async () => (await manager.getStatus('33')).qr);
    const refreshedStatus = await manager.getStatus('33');
    assert.match(refreshedStatus.qr, /UVItUkVGUkVTSEVE/);
    assert.equal(refreshedStatus.qrExpired, false);
    ok('solicitar otro QR reinicia solo la sesión con código expirado');

    await assert.rejects(manager.connect('../22'), /clinicId/i, 'no acepta IDs que puedan escapar del directorio');
    await assert.rejects(manager.send('22', { telefono: '612345678', texto: '' }), /texto/i);
    ok('valida clinic_id y contenido del mensaje');

    let preparacionesActivas = 0;
    let maxPreparacionesActivas = 0;
    let preparaciones = 0;
    let liberarPrimera;
    const motorLimitado = crearMotorFalso();
    motorLimitado.prepararArranque = async () => {
      preparaciones++;
      preparacionesActivas++;
      maxPreparacionesActivas = Math.max(maxPreparacionesActivas, preparacionesActivas);
      if (preparaciones === 1) await new Promise((resolve) => { liberarPrimera = resolve; });
      preparacionesActivas--;
      return 0;
    };
    const limitado = createSessionManager({
      motor: motorLimitado,
      sessionsDir: path.join(root, 'limited'),
      qrCode: { toDataURL: async (qr) => `data:image/png;base64,${Buffer.from(qr).toString('base64')}` },
      maxSessions: 3,
      maxConcurrentStarts: 1,
      connectCooldownMs: 0,
      logger: () => {}
    });
    await limitado.connect('44');
    await limitado.connect('55');
    await esperar(() => Boolean(liberarPrimera));
    await pausa(10);
    assert.equal(preparaciones, 1, 'la segunda clínica espera a que se libere el arranque');
    liberarPrimera();
    await esperar(() => motorLimitado.clients.length === 2);
    assert.equal(maxPreparacionesActivas, 1);
    motorLimitado.clients.forEach((client) => client.emit('listo'));
    await limitado.close();
    ok('los arranques simultáneos se limitan según la capacidad configurada');

    fs.mkdirSync(path.join(root, '22', 'falso'), { recursive: true });
    fs.writeFileSync(path.join(root, '22', 'falso', 'linked'), '1');
    fs.mkdirSync(path.join(root, '66', 'falso'), { recursive: true });
    fs.writeFileSync(path.join(root, '66', 'falso', 'linked'), '1');
    const motorRestaurado = crearMotorFalso(true);
    const restaurado = createSessionManager({
      motor: motorRestaurado,
      sessionsDir: root,
      qrCode: { toDataURL: async (qr) => `data:image/png;base64,${Buffer.from(qr).toString('base64')}` },
      maxSessions: 1,
      connectCooldownMs: 0,
      idleTimeoutMs: 300,
      logger: () => {}
    });
    assert.equal(await restaurado.restore(), 2);
    assert.equal(motorRestaurado.clients.length, 0, 'las sesiones guardadas no arrancan al iniciar el servicio');
    assert.equal((await restaurado.getStatus('22')).state, 'sleeping');
    await restaurado.send('22', { telefono: '612345678', texto: 'reanudar y enviar' });
    assert.equal(motorRestaurado.clients.length, 1);
    assert.equal(motorRestaurado.clients[0].options.authDir, path.join(root, '22', 'falso'));
    assert.deepEqual(motorRestaurado.clients[0].enviados, [{ id: '34612345678@s.whatsapp.net', texto: 'reanudar y enviar' }]);
    assert.equal((await restaurado.getStatus('22')).sender.name, 'Clínica Demo');
    ok('la sesión persistida se reanuda automáticamente al procesar un envío');

    await pausa(400);
    assert.equal((await restaurado.getStatus('22')).state, 'sleeping');
    assert.equal(fs.existsSync(path.join(root, '22', 'falso', 'linked')), true, 'pausar el navegador no elimina credenciales');
    ok('la sesión se duerme tras inactividad y conserva credenciales');

    const pendienteDeCapacidad = await restaurado.getStatus('66');
    assert.equal(pendienteDeCapacidad.state, 'sleeping');
    assert.equal(pendienteDeCapacidad.sessionSaved, true);
    await restaurado.close();
    await limitado.close();
    ok('las credenciales persistidas que exceden la capacidad no se muestran como no vinculadas');

    await timedManager.connect('77');
    await esperar(() => timedMotor.clients.length === 1);
    const timedClient = timedMotor.clients[0];
    timedClient.emit('qr', 'QR-LINKED');
    await esperar(async () => (await timedManager.getStatus('77')).qr);
    await pausa(350);
    timedClient.emit('autenticado');
    const authenticating = await timedManager.getStatus('77');
    assert.equal(authenticating.state, 'authenticating');
    assert.equal(authenticating.qr, null, 'el QR se oculta en cuanto WhatsApp acepta el vínculo');
    await pausa(350);
    assert.equal((await timedManager.getStatus('77')).state, 'authenticating', 'el timeout de inicio se reinicia al aceptar el vínculo');
    await pausa(300);
    const timedOut = await timedManager.getStatus('77');
    assert.equal(timedOut.state, 'error', 'el timeout debe seguir activo hasta que el cliente esté listo');
    assert.match(timedOut.error, /La conexión tardó demasiado/);
    ok('el QR desaparece tras autenticarse y se conserva el timeout hasta ready');
  } finally {
    await manager.close();
    await timedManager.close();
    fs.rmSync(root, { recursive: true, force: true });
  }

  console.log('\nTODAS LAS PRUEBAS MULTI-SESIÓN PASAN');
})().catch((err) => { console.error('FALLO:', err); process.exit(1); });