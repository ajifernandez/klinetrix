/// <reference types="cypress" />

describe('09 · Diagnóstico de estado del sistema', () => {
  it('explica el fallback de Redis y distingue pagos desactivados de una avería', () => {
    cy.intercept('GET', '**/monitoring/status*', {
      body: {
        overall_status: 'partial_outage',
        timestamp: '2026-11-30T12:00:00Z',
        services: [
          {
            name: 'Redis',
            status: 'degraded',
            detail: 'Redis no está configurado; la aplicación usa memoria local.',
            recommendation: 'Configura REDIS_URL para compartir límites y estado entre instancias.',
          },
          {
            name: 'Pagos (Stripe)',
            status: 'disabled',
            detail: 'Los pagos están desactivados intencionadamente en esta beta; Stripe no procesa cargos.',
            recommendation: 'Para probar pagos, habilita PAYMENTS_ENABLED con una clave de Stripe de prueba.',
          },
        ],
        active_incidents: [],
        uptime_30d: 100,
      },
    }).as('systemStatus')
    cy.intercept('GET', '**/monitoring/status/incidents*', { body: [] })
    cy.intercept('GET', '**/version', {
      body: { version: 'test', commit: 'abc123', built_at: null },
    })

    cy.visit('/status')
    cy.wait('@systemStatus')

    cy.get('[data-testid="status-service-redis"]')
      .should('contain.text', 'Degradado')
      .and('contain.text', 'memoria local')
      .and('contain.text', 'Configura REDIS_URL')
    cy.get('[data-testid="status-service-pagos-stripe"]')
      .should('contain.text', 'Desactivado')
      .and('contain.text', 'no procesa cargos')
      .and('contain.text', 'clave de Stripe de prueba')
  })
})