/// <reference types="cypress" />

const clinicTickets = [
  { id: 1, subject: 'Consulta nueva', category: 'general', status: 'open', priority: 'low', created_at: '2026-12-01T10:00:00Z', updated_at: '2026-12-01T10:00:00Z' },
  { id: 2, subject: 'Respuesta pendiente', category: 'technical', status: 'waiting_customer', priority: 'medium', created_at: '2026-12-02T10:00:00Z', updated_at: '2026-12-02T10:00:00Z' },
  { id: 3, subject: 'En revisión', category: 'billing', status: 'in_progress', priority: 'high', created_at: '2026-12-03T10:00:00Z', updated_at: '2026-12-03T10:00:00Z' },
  { id: 4, subject: 'Caso resuelto', category: 'technical', status: 'resolved', priority: 'medium', created_at: '2026-12-04T10:00:00Z', updated_at: '2026-12-04T10:00:00Z' },
  { id: 5, subject: 'Caso cerrado', category: 'general', status: 'closed', priority: 'low', created_at: '2026-12-05T10:00:00Z', updated_at: '2026-12-05T10:00:00Z' },
]

describe('Estados de soporte para la clínica', () => {
  beforeEach(() => {
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 10,
        email: 'owner@example.test',
        role: 'owner',
        is_superuser: false,
        home: '/admin',
        permissions: [],
        clinic: { id: 1, name: 'Clínica de prueba', status: 'active', enabled_modules: [] },
      },
    }).as('authMe')
    cy.intercept('GET', '**/support/tickets', { body: clinicTickets }).as('clinicTickets')
    cy.intercept('GET', '**/support/tickets/2', {
      body: {
        ...clinicTickets[1],
        clinic_id: 1,
        user_id: 10,
        body: 'Estamos esperando respuesta del equipo de soporte.',
        assigned_to: null,
        resolved_at: null,
        closed_at: null,
        messages: [],
      },
    }).as('clinicTicketDetail')

    cy.visit('/admin/support', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'clinic-support-test-token')
      },
    })
    cy.wait('@authMe')
    cy.wait('@clinicTickets')
  })

  it('solo muestra Abierto, En progreso o Cerrado en la lista y el detalle', () => {
    cy.contains('button', 'Consulta nueva').should('contain', 'Abierto')
    cy.contains('button', 'Respuesta pendiente').should('contain', 'Abierto')
    cy.contains('button', 'En revisión').should('contain', 'En progreso')
    cy.contains('button', 'Caso resuelto').should('contain', 'Cerrado')
    cy.contains('button', 'Caso cerrado').should('contain', 'Cerrado')
    cy.contains('Esperando cliente').should('not.exist')
    cy.contains('Resuelto').should('not.exist')
    cy.contains('waiting_customer').should('not.exist')

    cy.contains('button', 'Respuesta pendiente').click()
    cy.wait('@clinicTicketDetail')
    cy.get('h2').should('contain', 'Respuesta pendiente')
    cy.contains('span', 'Abierto').should('be.visible')
    cy.contains('Esperando cliente').should('not.exist')
    cy.contains('waiting_customer').should('not.exist')
  })
})