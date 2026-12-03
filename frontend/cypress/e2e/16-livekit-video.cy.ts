/// <reference types="cypress" />

describe('15 · Acceso seguro a LiveKit', () => {
  it('permite al médico finalizar la consulta desde Telemed', () => {
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/consultations/123/join-token' }, {
      body: { provider: 'livekit', url: 'wss://video.example.test', token: 'test-token' },
    }).as('doctorJoinToken')
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/consultations/123/end-video' }, {
      body: { message: 'Consultation ended successfully', billed_minutes: 1 },
    }).as('finishConsultation')

    cy.visit('/video-room?consultation_id=123')
    cy.wait('@doctorJoinToken')
    cy.contains('button', 'Finalizar consulta').click()
    cy.wait('@finishConsultation')
    cy.contains('button', 'Finalizar consulta').should('not.exist')
    cy.contains('Finalizada').should('be.visible')
  })

  it('traslada la capacidad HMAC de la sala de espera sin añadirla a la URL de vídeo', () => {
    cy.intercept({ method: 'GET', pathname: '/api/v1/waiting-room/public/123', query: { t: 'patient-capability' } }, {
      body: { consultation_id: 123, status: 'in_progress', video_provider: 'livekit' },
    }).as('patientStatus')
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/public/consultations/123/join-token' }, (request) => {
      expect(request.body).to.deep.equal({ capability_token: 'patient-capability' })
      request.reply({ statusCode: 404, body: { detail: 'No encontrado' } })
    }).as('patientJoinToken')

    cy.visit('/waiting-room?id=123&t=patient-capability')
    cy.wait('@patientStatus')
    cy.contains('Entrar a la Videoconsulta').click()
    cy.wait('@patientJoinToken')

    cy.location('pathname').should('equal', '/video-room')
    cy.location('search').should('include', 'consultation_id=123')
    cy.location('search').should('not.contain', 'patient-capability')
  })

  it('rechaza un enlace público inválido antes de conectar al servidor de medios', () => {
    cy.intercept({ method: 'POST', pathname: '/api/v1/video/public/consultations/123/join-token' }, (request) => {
      expect(request.body).to.deep.equal({ capability_token: 'invalid-test-capability' })
      request.reply({ statusCode: 404, body: { detail: 'No encontrado' } })
    }).as('patientJoinToken')

    cy.visit('/video-room?consultation_id=123&participant=patient', {
      onBeforeLoad(window) {
        window.sessionStorage.setItem('telemed_video_capability:123', 'invalid-test-capability')
      },
    })
    cy.wait('@patientJoinToken')
    cy.location('search').should('not.contain', 'invalid-test-capability')

    cy.contains('El enlace de videoconsulta no es válido o ha caducado.').should('be.visible')
    cy.get('video').should('not.exist')
  })
})