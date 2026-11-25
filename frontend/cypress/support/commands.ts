/// <reference types="cypress" />

export {}

declare global {
  namespace Cypress {
    interface Chainable {
      apiCall<T = any>(method: string, path: string, body?: unknown): Chainable<Response<T>>
      e2eConfig(): Chainable<Record<string, any>>
      ensureE2EOwner(): Chainable<unknown>
      loginAsE2EOwner(): Chainable<void>
      loginAsE2ERole(role: 'reception' | 'specialist'): Chainable<void>
      loginAsCredentials(email: string, password: string, identity: string): Chainable<void>
      watchBrowserErrors(): Chainable<string[]>
    }
  }
}

Cypress.Commands.add('apiCall', (method: string, path: string, body?: unknown) => {
  return cy.window().then((win) => {
    const token = win.localStorage.getItem('access_token')
    const headers: Record<string, string> = {
      'X-Workstation-ID': win.localStorage.getItem('telemed_workstation_id') || '',
    }
    if (token) headers.Authorization = `Bearer ${token}`
    return cy.request({
      method: method as Cypress.HttpMethod,
      url: `${Cypress.config('baseUrl')}/api/v1${path}`,
      headers,
      body: body as Cypress.RequestBody,
      failOnStatusCode: false,
    })
  })
})

Cypress.Commands.add('e2eConfig', () => cy.env([
  'e2ePrefix',
  'e2eEmail',
  'e2ePassword',
  'e2eRolePassword',
  'workstationId',
  'superadminEmail',
  'superadminPassword',
], { log: false }))

Cypress.Commands.add('ensureE2EOwner', () => cy.task('ensureE2EOwner'))

Cypress.Commands.add('loginAsCredentials', (email: string, password: string, identity: string) => {
  const apiBaseUrl = `${Cypress.config('baseUrl')}/api/v1`
  cy.e2eConfig().then(({ workstationId }) => {
    cy.session(['telemed-e2e', identity, email], () => {
      cy.visit('/login')
      cy.window().then((win) => win.localStorage.setItem('telemed_workstation_id', workstationId))
      cy.intercept('POST', '**/auth/login').as('e2eLogin')
      cy.get('input[type="email"]').type(email)
      cy.get('input[type="password"]').type(password, { log: false })
      cy.contains('button', 'Iniciar sesión').click()
      cy.wait('@e2eLogin').its('response.statusCode').should('eq', 200)
    }, {
      cacheAcrossSpecs: true,
      validate() {
        cy.visit('/login')
        cy.window().then((win) => {
          const token = win.localStorage.getItem('access_token')
          expect(token, 'cached access token').to.be.a('string').and.not.be.empty
          cy.request({
            url: `${apiBaseUrl}/auth/me`,
            headers: { Authorization: `Bearer ${token}` },
            failOnStatusCode: false,
          }).its('status').should('eq', 200)
        })
      },
    })
  })
})

Cypress.Commands.add('loginAsE2EOwner', () => {
  cy.ensureE2EOwner().then(() => cy.e2eConfig()).then((config) => {
    cy.loginAsCredentials(config.e2eEmail, config.e2ePassword, 'owner')
    cy.visit('/admin')
  })
})

Cypress.Commands.add('loginAsE2ERole', (role: 'reception' | 'specialist') => {
  cy.task('provisionE2ERoles').then(() => cy.e2eConfig()).then((config) => {
    const email = `${config.e2ePrefix}${role}@example.com`
    cy.loginAsCredentials(email, config.e2eRolePassword, role)
    cy.visit(role === 'specialist' ? '/doctor' : '/admin')
  })
})

Cypress.Commands.add('watchBrowserErrors', () => {
  const errors: string[] = []
  cy.once('window:before:load', (win) => {
    const originalError = win.console.error.bind(win.console)
    win.console.error = (...args: unknown[]) => {
      errors.push(args.map((arg) => String(arg)).join(' '))
      originalError(...args)
    }
  })
  return cy.wrap(errors, { log: false }).as('browserErrors')
})