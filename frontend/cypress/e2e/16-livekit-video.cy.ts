/// <reference types="cypress" />

describe('15 · Acceso seguro a LiveKit', () => {
  it('permite al soporte interno finalizar la consulta desde Telemed', () => {
    cy.intercept('GET', '**/auth/me', { body: { id: 1, email: 'admin@example.test', is_superuser: true } })
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/consultations/123/start-video' }, {
      body: { provider: 'livekit', url: 'wss://video.example.test', token: 'test-token' },
    }).as('internalStartVideo')
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/consultations/123/end-video' }, {
      body: { message: 'Consultation ended successfully', billed_minutes: 0 },
    }).as('finishConsultation')

    cy.visit('/video-room?consultation_id=123', {
      onBeforeLoad(window) { window.localStorage.setItem('access_token', 'internal-test-token') },
    })
    cy.wait('@internalStartVideo')
    cy.contains('button', 'Finalizar consulta').click()
    cy.wait('@finishConsultation')
    cy.contains('button', 'Finalizar consulta').should('not.exist')
    cy.contains('Finalizada').should('be.visible')
  })

  it('no ofrece la llamada de video a pacientes en la sala de espera', () => {
    cy.intercept({ method: 'GET', pathname: '/api/v1/waiting-room/public/123', query: { t: 'patient-capability' } }, {
      body: { consultation_id: 123, status: 'in_progress', video_provider: 'livekit' },
    }).as('patientStatus')

    cy.visit('/waiting-room?id=123&t=patient-capability')
    cy.wait('@patientStatus')
    cy.contains('Tu consulta está en curso.').should('be.visible')
    cy.contains('Entrar a la Videoconsulta').should('not.exist')
    cy.location('pathname').should('equal', '/waiting-room')
  })

  it('permite al soporte simular al paciente en una pestaña independiente', () => {
    cy.intercept('GET', '**/auth/me', { body: { id: 1, email: 'admin@example.test', is_superuser: true } })
    cy.intercept({
      method: 'POST',
      pathname: '/api/v1/video/consultations/123/start-video',
      query: { participant: 'patient' },
    }, { body: { provider: 'livekit', url: 'wss://video.example.test', token: 'patient-token' } }).as('simulatedPatientStart')

    cy.visit('/video-room?consultation_id=123&participant=patient', {
      onBeforeLoad(window) { window.localStorage.setItem('access_token', 'internal-test-token') },
    })

    cy.wait('@simulatedPatientStart')
    cy.contains('Sala interna · Paciente simulado').should('be.visible')
    cy.contains('button', 'Finalizar consulta').should('not.exist')
  })

  it('no permite a una sesión de clínica emitir credenciales LiveKit', () => {
    cy.intercept('GET', '**/auth/me', { body: { id: 2, email: 'clinic@example.test', is_superuser: false, support_access: false } })
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/consultations/123/start-video' }, {
      statusCode: 404,
      body: { detail: 'Not found' },
    }).as('startVideo')

    cy.visit('/video-room?consultation_id=123', {
      onBeforeLoad(window) { window.localStorage.setItem('access_token', 'clinic-test-token') },
    })
    cy.contains('Acceso reservado al equipo interno').should('be.visible')
    cy.get('@startVideo.all').should('have.length', 0)
    cy.get('video').should('not.exist')
  })
})