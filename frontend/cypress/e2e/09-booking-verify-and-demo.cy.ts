/// <reference types="cypress" />

// Stubbed API: backend behaviour is covered by pytest (tests/test_p19_booking_and_leads.py).
describe('09 · Confirmación de la reserva por email', () => {
  const open = (qs: string) => cy.visit(`/booking/confirm${qs}`, { onBeforeLoad: (w) => w.localStorage.clear() })

  it('confirma con POST al abrir el enlace y ofrece la sala de espera', () => {
    cy.intercept('POST', '**/consultations/public/confirm', { body: { status: 'confirmed', waiting_room_url: 'http://x.test/waiting-room?id=7&t=abc' } }).as('confirm')
    open('?id=7&t=abc')
    cy.wait('@confirm').its('request.body').should('deep.equal', { id: 7, t: 'abc' })
    cy.contains('¡Cita confirmada!').should('be.visible')
    cy.contains('a', 'Ir a la sala de espera').should('have.attr', 'href').and('contain', '/waiting-room?id=7')
  })

  it('410: reserva caducada y enlace para reservar de nuevo', () => {
    cy.intercept('POST', '**/consultations/public/confirm', { statusCode: 410, body: { detail: 'x' } })
    open('?id=7&t=abc')
    cy.contains('La reserva ha caducado').should('be.visible')
    cy.contains('a', 'Reservar de nuevo').should('have.attr', 'href', '/booking')
  })

  it('sin token no llama a la API', () => {
    cy.intercept('POST', '**/consultations/public/confirm', cy.spy().as('api'))
    open('?id=7')
    cy.contains('Enlace no válido').should('be.visible')
    cy.get('@api').should('not.have.been.called')
  })
})

describe('09 · Formulario de demo', () => {
  beforeEach(() => cy.visit('/contact', { onBeforeLoad: (w) => w.localStorage.clear() }))

  it('exige consentimiento y envía los datos', () => {
    cy.intercept('POST', '**/public/demo-request', { statusCode: 201, body: { ok: true } }).as('lead')
    cy.contains('button', 'Solicitar demo').should('be.disabled')
    cy.get('input[autocomplete=name]').type('Dra. Pérez')
    cy.get('input[autocomplete=email]').type('perez@sol.es')
    cy.get('input[type=checkbox]').check()
    cy.contains('button', 'Solicitar demo').should('not.be.disabled').click()
    cy.wait('@lead').its('request.body').should((b) => {
      expect(b).to.include({ name: 'Dra. Pérez', email: 'perez@sol.es', contact_consent: true })
      expect(b.website).to.eq('')  // honeypot stays empty for people
    })
    cy.contains('¡Solicitud recibida!').should('be.visible')
  })

  it('muestra el error del servidor (p. ej. límite de solicitudes)', () => {
    cy.intercept('POST', '**/public/demo-request', { statusCode: 429, body: { detail: 'Demasiadas solicitudes. Inténtalo más tarde.' } })
    cy.get('input[autocomplete=name]').type('Ana')
    cy.get('input[autocomplete=email]').type('a@b.es')
    cy.get('input[type=checkbox]').check()
    cy.contains('button', 'Solicitar demo').click()
    cy.get('[role=alert]').should('contain', 'Demasiadas solicitudes')
  })
})
