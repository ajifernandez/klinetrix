/// <reference types="cypress" />

const clinicSession = {
  id: 21,
  email: 'owner@example.test',
  full_name: 'Clinic Owner',
  role: 'owner',
  is_superuser: false,
  is_medical_professional: false,
  preferred_language: 'es',
  permissions: ['support.ticket'],
  addons: [],
  home: '/admin',
  billing: null,
  clinic: { id: 7, name: 'Demo Clinic', status: 'active', enabled_modules: [] },
  membership_id: 7,
  memberships: [],
  support_access: false,
}

describe('Preferencia de idioma', () => {
  it('traduce y recuerda el idioma en una página pública', () => {
    cy.visit('/login', {
      onBeforeLoad(win) {
        win.localStorage.setItem('cookies_ack', '1')
      },
    })

    cy.get('select[aria-label="Idioma"]').select('en')
    cy.contains('h1', 'Sign in').should('be.visible')
    cy.get('html').should('have.attr', 'lang', 'en')
    cy.reload()
    cy.get('select[aria-label="Language"]').should('have.value', 'en')
    cy.contains('h1', 'Sign in').should('be.visible')
  })

  it('guarda el idioma elegido para la cuenta clínica', () => {
    cy.intercept('GET', '**/auth/me*', { body: clinicSession }).as('authMe')
    cy.intercept('GET', '**/public/clinic-profiles', { body: { profiles: [], module_catalog: {} } })
    cy.intercept('GET', '**/support/tickets*', { body: [] }).as('tickets')
    cy.intercept('PATCH', '**/auth/me/preferences', {
      statusCode: 200,
      body: { preferred_language: 'en' },
    }).as('saveLanguage')

    cy.visit('/admin/support', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'clinic-language-test-token')
        win.localStorage.setItem('cookies_ack', '1')
      },
    })
    cy.wait('@authMe')
    cy.wait('@tickets')
    cy.get('select[aria-label="Idioma"]').select('en')

    cy.wait('@saveLanguage').its('request.body.preferred_language').should('eq', 'en')
    cy.contains('h1', 'Support').should('be.visible')
    cy.get('html').should('have.attr', 'lang', 'en')
  })
})