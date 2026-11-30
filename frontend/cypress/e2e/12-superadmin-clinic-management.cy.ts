/// <reference types="cypress" />

describe('12 · Gestión de clínicas y directorio global de usuarios', () => {
  let clinicId: number
  let specialistId: number
  let ownerId: number
  let superadminEmail: string
  let superadminPassword: string
  let e2ePrefix: string
  let specialistEmail: string

  before(() => {
    cy.ensureE2EOwner()
    cy.task('provisionE2ERoles')
    cy.e2eConfig().then((config) => {
      e2ePrefix = config.e2ePrefix
      superadminEmail = config.superadminEmail
      superadminPassword = config.superadminPassword
      specialistEmail = `${e2ePrefix}specialist@example.com`

      cy.loginAsCredentials(config.e2eEmail, config.e2ePassword, 'owner')
      cy.apiCall('GET', '/auth/me').then(({ body }) => { clinicId = body.clinic.id })
      cy.loginAsCredentials(superadminEmail, superadminPassword, 'superadmin')
      cy.apiCall('GET', `/platform/users?q=${encodeURIComponent(specialistEmail)}`).then(({ body }) => {
        specialistId = body.items[0].id
      })
      cy.apiCall('GET', `/platform/users?q=${encodeURIComponent(config.e2eEmail)}`).then(({ body }) => {
        ownerId = body.items[0].id
      })
    })
  })

  beforeEach(() => {
    cy.loginAsCredentials(superadminEmail, superadminPassword, 'superadmin')
  })

  it('muestra miembros e invitaciones y protege al propietario de cambios de rol', () => {
    cy.visit(`/superadmin/clinics/${clinicId}`)
    cy.get('[data-testid="clinic-context-summary"]')
      .should('be.visible')
      .and('contain.text', `${e2ePrefix} Clínica E2E`)
      .and('contain.text', 'Puestos contratados')
    cy.contains('button[role="tab"]', 'Equipo').click()
    cy.get('[data-testid="clinic-context-summary"]').should('be.visible')
    cy.contains('Equipo registrado').should('be.visible')
    cy.get(`[data-testid="clinic-member-${specialistId}"]`).should('contain.text', specialistEmail)
    cy.get(`[data-testid="clinic-member-${ownerId}"]`).should('contain.text', 'Propietario (protegido)')
    cy.get(`[data-testid="clinic-member-${ownerId}"]`).find('select').should('not.exist')
    cy.contains('Invitaciones').should('be.visible')

    cy.intercept('POST', `**/platform/users/${specialistId}/password-reset`, {
      statusCode: 202,
      body: { message: 'Solicitud aceptada.' },
    }).as('passwordReset')
    cy.get(`[data-testid="clinic-member-${specialistId}"]`).contains('Restablecer contraseña').click()
    cy.get('input[placeholder="Ej. 123"]').type('987')
    cy.contains('button', 'Enviar enlace').click()
    cy.wait('@passwordReset').its('request.body.support_ticket_id').should('eq', 987)
    cy.contains('Se solicitó el envío de un enlace').should('be.visible')
  })

  it('permite localizar un usuario global y ver las clínicas de sus membresías', () => {
    cy.visit('/superadmin/users')
    cy.get('input[placeholder="Nombre, correo o nombre de clínica"]').type(specialistEmail)
    cy.contains('button', 'Buscar').click()
    cy.contains(specialistEmail).should('be.visible')
    cy.contains('a', 'Ver detalle').click()
    cy.contains('Clínicas y permisos').should('be.visible')
    cy.contains('Médico / especialista').should('be.visible')
    cy.contains('a', `${e2ePrefix} Clínica E2E`).should('be.visible')
  })

  it('muestra el detalle de factura y sus reintentos de cobro', () => {
    cy.intercept('GET', `**/billing/clinics/${clinicId}/invoices`, {
      body: [{
        id: 987654,
        clinic_id: clinicId,
        month: '2026-11',
        plan_base_price: 59,
        excess_consultations: 0,
        excess_doctors: 0,
        excess_charges: 0,
        addons_charges: 0,
        lines: [],
        total_amount: 59,
        currency: 'EUR',
        status: 'overdue',
        kind: 'invoice',
        name: 'TM-E2E-2026-11',
        number: 987654,
        net_total: 59,
        vat_total: 0,
        payment_attempts: 1,
        gateway_status: 'card_declined',
        due_date: '2026-12-01T00:00:00',
        paid_at: null,
        created_at: '2026-11-01T00:00:00',
      }],
    }).as('invoices')
    cy.intercept('GET', '**/platform/invoices/987654/attempts', {
      body: [{ id: 1, manual: false, success: false, amount: 59, status: 'card_declined', card_last4: '4242', at: '2026-11-28T10:00:00' }],
    }).as('attempts')

    cy.visit(`/superadmin/clinics/${clinicId}`)
    cy.contains('button[role="tab"]', 'Facturas y cobros').click()
    cy.wait('@invoices')
    cy.get('[data-testid="clinic-context-summary"]').should('be.visible')
    cy.contains('TM-E2E-2026-11').should('be.visible')
    cy.contains('button', '1 intento(s)').click()
    cy.wait('@attempts')
    cy.contains('card_declined').should('be.visible')
    cy.contains('4242').should('be.visible')
  })
})