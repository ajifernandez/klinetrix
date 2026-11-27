/// <reference types="cypress" />

export {}

// Stubbed API: the real guard is the backend (ENV=development + typed phrase), tested in pytest.
const visit = (enabled: boolean) => {
  cy.intercept('GET', '**/auth/me', { body: { id: 1, email: 'sa@example.com', is_superuser: true, role: 'superadmin' } })
  cy.intercept('GET', '**/platform/overview*', { body: { month: '2026-11', mrr: 0, clinics: 0, active_clinics: 0, trials: 0, past_due: 0, rows: [], addon_revenue: [] } })
  cy.intercept('GET', '**/billing/plans*', { body: [] })
  cy.intercept('GET', '**/platform/dev-reset', { body: { enabled, phrase: 'BORRAR TODO' } })
  cy.visit('/superadmin', { onBeforeLoad: (w) => { w.localStorage.clear(); w.localStorage.setItem('access_token', 't') } })
}

describe('09 · Reset de desarrollo', () => {
  it('no se ofrece fuera de desarrollo', () => {
    visit(false)
    cy.contains('Zona de peligro').should('not.exist')
  })

  it('exige escribir la frase antes de habilitar el borrado', () => {
    cy.intercept('POST', '**/platform/dev-reset', { body: { status: 'ok' } }).as('reset')
    visit(true)
    cy.contains('button', 'Resetear base de datos').click()
    cy.contains('button', 'Borrar todo').should('be.disabled')
    cy.get('input[autocomplete=off]').type('borrar')
    cy.contains('button', 'Borrar todo').should('be.disabled')
    cy.get('input[autocomplete=off]').clear().type('BORRAR TODO')
    cy.contains('button', 'Borrar todo').should('not.be.disabled').click()
    cy.wait('@reset').its('request.body').should('deep.equal', { confirm: 'BORRAR TODO' })
  })
})
