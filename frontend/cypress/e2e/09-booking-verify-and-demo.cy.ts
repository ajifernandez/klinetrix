/// <reference types="cypress" />

// Stubbed API: backend behaviour is covered by pytest (tests/test_p19_booking_and_leads.py).
describe('09 · Confirmación de la reserva por email', () => {
  const open = (qs: string) => cy.visit(`/booking/confirm${qs}`, { onBeforeLoad: (w) => w.localStorage.clear() })

  it('confirma con POST y no ofrece una sala de espera retirada', () => {
    cy.intercept('POST', '**/consultations/public/confirm', { body: { status: 'confirmed', waiting_room_url: null } }).as('confirm')
    open('?id=7&t=abc&clinic=clinica-a')
    cy.wait('@confirm').its('request.body').should('deep.equal', { id: 7, t: 'abc' })
    cy.contains('¡Cita confirmada!').should('be.visible')
    cy.contains('a', 'Ir a la sala de espera').should('not.exist')
  })

  it('410: reserva caducada y enlace para reservar de nuevo', () => {
    cy.intercept('POST', '**/consultations/public/confirm', { statusCode: 410, body: { detail: 'x' } })
    open('?id=7&t=abc&clinic=clinica-a')
    cy.contains('La reserva ha caducado').should('be.visible')
    cy.contains('a', 'Reservar de nuevo').should('have.attr', 'href', '/booking?clinic=clinica-a')
  })

  it('sin token no llama a la API', () => {
    cy.intercept('POST', '**/consultations/public/confirm', cy.spy().as('api'))
    open('?id=7')
    cy.contains('Enlace no válido').should('be.visible')
    cy.get('@api').should('not.have.been.called')
  })
})

describe('09 · Formulario de demo', () => {
  beforeEach(() => {
    cy.intercept('GET', '**/public/clinic-profiles', {
      body: {
        profiles: [{
          code: 'dental',
          label: 'Odontología',
          short_label: 'Odontología',
          description: 'Atención odontológica',
          specialties: ['Odontología'],
          availability: 'available',
          default_modules: [],
          terminology: { practitioner: 'Dentista', appointment: 'Cita', workspace: 'Clínica' },
        }],
        module_catalog: {},
      },
    }).as('clinicProfiles')
    cy.visit('/contact', { onBeforeLoad: (w) => w.localStorage.clear() })
    cy.get('[aria-label="Aviso de cookies"]').should('be.visible')
    cy.wait('@clinicProfiles')
  })

  it('exige consentimiento y envía los datos', () => {
    cy.intercept('POST', '**/public/demo-request', { statusCode: 201, body: { ok: true } }).as('lead')
    cy.contains('button', 'Solicitar demo').should('be.disabled')
    cy.get('input[name="demo-clinic-specialties"][value="dental"]').check().should('be.checked')
    cy.contains('Acepto que').parent().find('input[type=checkbox]').check()
    cy.get('input[autocomplete=name]').type('Dra. Pérez').should('have.value', 'Dra. Pérez')
    cy.get('input[autocomplete=email]').type('perez@sol.es').should('have.value', 'perez@sol.es')
    cy.get('form').should(($form) => {
      expect(($form[0] as HTMLFormElement).checkValidity()).to.be.true
    })
    cy.contains('button', 'Solicitar demo').should('not.be.disabled').click()
    cy.wait('@lead').its('request.body').should((b) => {
      expect(b).to.include({ name: 'Dra. Pérez', email: 'perez@sol.es', clinic_type: 'dental', contact_consent: true })
      expect(b.clinic_specialties).to.deep.equal(['dental'])
      expect(b.website).to.eq('')  // honeypot stays empty for people
    })
    cy.contains('¡Solicitud recibida!').should('be.visible')
  })

  it('muestra el error del servidor (p. ej. límite de solicitudes)', () => {
    cy.intercept('POST', '**/public/demo-request', { statusCode: 429, body: { detail: 'Demasiadas solicitudes. Inténtalo más tarde.' } })
    cy.get('input[name="demo-clinic-specialties"][value="dental"]').check().should('be.checked')
    cy.contains('Acepto que').parent().find('input[type=checkbox]').check()
    cy.get('input[autocomplete=name]').type('Ana').should('have.value', 'Ana')
    cy.get('input[autocomplete=email]').type('a@b.es').should('have.value', 'a@b.es')
    cy.get('form').should(($form) => {
      expect(($form[0] as HTMLFormElement).checkValidity()).to.be.true
    })
    cy.contains('button', 'Solicitar demo').should('not.be.disabled')
    cy.contains('button', 'Solicitar demo').click()
    cy.get('[role=alert]').should('contain', 'Demasiadas solicitudes')
  })
})
