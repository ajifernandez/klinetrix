/// <reference types="cypress" />

// Self-contained: every backend/Jitsi call is stubbed with cy.intercept, no stack or tenant needed.
const FAKE_JITSI = `
  window.JitsiMeetExternalAPI = function (domain, options) {
    var l = {};
    window.__jitsi = { domain: domain, options: options, emit: function (e) { (l[e] || []).forEach(function (f) { f() }) } };
    this.addListener = function (e, f) { (l[e] = l[e] || []).push(f) };
  };`

// The internal video room is available only in a superadmin support-access session.
const stubSession = (internal = true) => cy.intercept('GET', '**/auth/me', {
  body: { id: 1, email: 'qa@example.com', is_superuser: false, support_access: internal },
})
const visitRoom = (qs: string, internal = true) => {
  stubSession(internal)
  return cy.visit(`/video-room${qs}`, { onBeforeLoad: (w) => { w.localStorage.clear(); w.localStorage.setItem('access_token', 't') } })
}

describe('09 · Sala de vídeo', () => {
  it('avisa si falta el identificador de sala', () => {
    visitRoom('')
    cy.contains('Falta el identificador de la sala').should('be.visible')
  })

  it('muestra error (no pantalla negra) si falla la carga de Jitsi', () => {
    cy.intercept('GET', 'https://meet.example/external_api.js', { forceNetworkError: true })
    visitRoom('?room=abc&domain=meet.example')
    cy.get('[role=alert]').should('contain', 'No se pudo cargar la sala')
    cy.contains('Sin conexión').should('be.visible')
  })

  it('pasa de Conectando a Conectado y a Finalizada, con pre-join activo', () => {
    cy.intercept('GET', 'https://meet.example/external_api.js', {
      headers: { 'content-type': 'application/javascript' }, body: FAKE_JITSI,
    })
    visitRoom('?room=abc&domain=meet.example')
    cy.contains('Conectando').should('be.visible')
    cy.window().its('__jitsi').should('exist').then((j: any) => {
      expect(j.options.roomName).to.eq('abc')
      expect(j.options.configOverwrite.prejoinPageEnabled).to.eq(true)
    })
    cy.window().then((w: any) => w.__jitsi.emit('videoConferenceJoined'))
    cy.contains('Conectado').should('be.visible')
    cy.window().then((w: any) => w.__jitsi.emit('readyToClose'))
    cy.contains('Has salido de la videoconsulta').should('be.visible')
    cy.contains('a', 'Volver al inicio').should('have.attr', 'href', '/')
  })

  it('no permite a una sesión de clínica abrir la sala interna', () => {
    visitRoom('?room=abc&domain=meet.example', false)
    cy.contains('Acceso reservado al equipo interno').should('be.visible')
    cy.get('script[src="https://meet.example/external_api.js"]').should('not.exist')
  })
})

describe('09 · Sala de espera del paciente', () => {
  const visitWaiting = () => {
    // patients have no account: the link token (?t=) is the only credential, no localStorage session
    return cy.visit('/waiting-room?id=5&t=tok', { onBeforeLoad: (w) => w.localStorage.clear() })
  }
  const patientApi = (reply: any) => cy.intercept('GET', '**/waiting-room/public/5?t=tok', reply).as('status')

  it('enlace inválido (404) muestra error y botón de volver', () => {
    patientApi({ statusCode: 404, body: {} })
    visitWaiting()
    cy.contains('Este enlace no es válido').should('be.visible')
    cy.contains('button', 'Volver al Inicio').should('be.visible')
  })

  it('consulta finalizada (410): enlace caducado, sin reintentos', () => {
    // own URL: the browser may cache a 410 (heuristically cacheable) and leak it into later tests on the same URL
    cy.intercept('GET', '**/waiting-room/public/6?t=gone', { statusCode: 410, body: {} })
    cy.visit('/waiting-room?id=6&t=gone', { onBeforeLoad: (w) => w.localStorage.clear() })
    cy.contains('el enlace ha caducado').should('be.visible')
    cy.contains('button', 'Volver al Inicio').should('be.visible')
  })

  it('un 500 informa del fallo transitorio y sigue reintentando (sin error definitivo)', () => {
    patientApi({ statusCode: 500, body: {} })
    visitWaiting()
    cy.contains('El servidor no responde por ahora').should('be.visible')
    cy.contains('No se pudo cargar la sala').should('not.exist')
  })

  it('en cola muestra la posición', () => {
    patientApi({ body: { status: 'waiting', position_in_queue: 2, waited_seconds: 65, estimated_wait_minutes: 4 } })
    visitWaiting()
    cy.contains('#2').should('be.visible')
    cy.contains('1:05').should('be.visible')
  })

  it('al ser aceptado, el paciente ve el estado sin botón para unirse a video', () => {
    patientApi({ body: { status: 'in_progress', video_provider: 'livekit' } })
    visitWaiting()
    cy.contains('Tu consulta está en curso.').should('be.visible')
    cy.contains('button', 'Entrar a la Videoconsulta').should('not.exist')
    cy.location('pathname').should('eq', '/waiting-room')
  })

  it('salir abre un diálogo accesible: Escape/Cancelar conservan el turno, Confirmar sale', () => {
    patientApi({ body: { status: 'waiting', position_in_queue: 1, waited_seconds: 0, estimated_wait_minutes: 1 } })
    cy.intercept('POST', '**/waiting-room/public/5/leave?t=tok', { body: {} }).as('leave')
    visitWaiting()
    cy.contains('button', 'Salir de la Sala de Espera').click()
    cy.get('[role=dialog]').should('be.visible').and('have.attr', 'aria-labelledby')
    cy.focused().should('exist').closest('[role=dialog]').should('exist')  // focus moved into the dialog
    cy.get('body').type('{esc}')
    cy.get('[role=dialog]').should('not.exist')
    cy.contains('button', 'Salir de la Sala de Espera').click()
    cy.contains('[role=dialog] button', 'Cancelar').click()
    cy.get('@leave.all').should('have.length', 0)
    cy.contains('button', 'Salir de la Sala de Espera').click()
    cy.contains('[role=dialog] button', 'Confirmar').click()
    cy.wait('@leave')
    cy.location('pathname').should('eq', '/')
  })

  it('sin token en el enlace avisa y no llama a la API', () => {
    cy.intercept('**/waiting-room/**', cy.spy().as('api'))
    cy.visit('/waiting-room?id=5', { onBeforeLoad: (w) => w.localStorage.clear() })
    cy.contains('No hemos podido identificarte').should('be.visible')
    cy.get('@api').should('not.have.been.called')
  })

  it('cita confirmada: el paciente entra en la cola solo al pulsar el botón', () => {
    patientApi({ body: { status: 'confirmed', message: 'x' } })
    cy.intercept('POST', '**/waiting-room/public/5/join?t=tok', { body: { status: 'waiting' } }).as('join')
    visitWaiting()
    cy.get('@join.all').should('have.length', 0)
    cy.contains('button', 'Estoy listo').click()
    cy.wait('@join')
  })
})
