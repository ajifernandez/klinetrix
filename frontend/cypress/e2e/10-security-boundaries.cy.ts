/// <reference types="cypress" />

const superadminUser = {
  id: 1,
  email: 'superadmin@example.test',
  role: 'it_admin',
  is_superuser: true,
  home: '/superadmin',
  permissions: ['platform.manage'],
}

describe('10 · Límites de seguridad del frontend', () => {
  it('un specialist no renderiza rutas de Superadmin', () => {
    cy.intercept('GET', '**/api/v1/auth/me', {
      body: {
        id: 2,
        email: 'doctor@example.test',
        role: 'specialist',
        is_superuser: false,
        home: '/doctor',
        permissions: ['clinical.read'],
      },
    })

    cy.visit('/superadmin/analytics', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'role-guard-test-token')
      },
    })

    cy.location('pathname').should('eq', '/doctor')
  })

  it('el panel de estado usa la API relativa del dominio publicado', () => {
    cy.intercept('GET', '**/api/v1/auth/me', { body: superadminUser })
    cy.intercept('GET', '**/api/v1/monitoring/status', (request) => {
      expect(new URL(request.url).origin).to.equal(new URL(Cypress.config('baseUrl')!).origin)
      request.reply({ body: { overall: 'operational', services: [] } })
    }).as('status')
    cy.intercept('GET', '**/api/v1/monitoring/status/incidents*', (request) => {
      expect(new URL(request.url).origin).to.equal(new URL(Cypress.config('baseUrl')!).origin)
      request.reply({ body: [] })
    })

    cy.visit('/superadmin/status', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-status-test-token')
      },
    })

    cy.wait('@status')
  })

  it('el panel DPO usa la API relativa del dominio publicado', () => {
    cy.intercept('GET', '**/api/v1/auth/me', { body: superadminUser })
    cy.intercept('GET', '**/api/v1/rgpd/dpo/register', (request) => {
      expect(new URL(request.url).origin).to.equal(new URL(Cypress.config('baseUrl')!).origin)
      request.reply({ body: [] })
    }).as('dpoRegister')

    cy.visit('/superadmin/dpo-register', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-dpo-test-token')
      },
    })

    cy.wait('@dpoRegister')
  })

  it('aísla el HTML de emails pendientes dentro de un iframe sandbox', () => {
    cy.intercept('GET', '**/api/v1/auth/me', {
      body: {
        id: 3,
        email: 'owner@example.test',
        role: 'owner',
        is_superuser: false,
        home: '/admin',
        permissions: ['settings.manage', 'subscription.view'],
        addons: [],
      },
    })
    cy.intercept('GET', '**/api/v1/admin/pending-emails', {
      body: {
        emails: [{
          to: 'recipient@example.test',
          subject: 'Untrusted message',
          html: '<img src=x onerror="parent.postMessage(\'email-html-ran\', \'*\')">',
          sent_at: new Date().toISOString(),
        }],
      },
    })

    cy.visit('/admin/pending-emails', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'pending-email-test-token')
      },
    })
    cy.contains('button', 'Untrusted message').click()
    cy.get('iframe').should('have.attr', 'sandbox', '').and('have.attr', 'srcdoc')
  })
})