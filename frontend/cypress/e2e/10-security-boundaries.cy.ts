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
    cy.intercept('GET', '**/api/v1/monitoring/status/whatsapp', (request) => {
      expect(new URL(request.url).origin).to.equal(new URL(Cypress.config('baseUrl')!).origin)
      expect(request.headers.authorization).to.equal('Bearer superadmin-status-test-token')
      request.reply({
        body: {
          service: { status: 'operational', detail: 'Servicio disponible.' },
          worker: { enabled: true, active: true, state: 'active', last_heartbeat_at: '2026-12-01T10:00:00' },
          queue: { queued: 2, processing: 1, failed_last_24h: 1, sent_last_24h: 12 },
          last_success_at: '2026-12-01T09:59:00',
          last_failure_at: '2026-12-01T09:50:00',
          checked_at: '2026-12-01T10:00:00',
        },
      })
    }).as('whatsappStatus')

    cy.visit('/superadmin/status', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-status-test-token')
      },
    })

    cy.wait('@status')
    cy.wait('@whatsappStatus')
    cy.contains('WhatsApp').should('be.visible')
    cy.contains('Servicio disponible').should('be.visible')
    cy.contains('Worker activo').should('be.visible')
    cy.contains('2 en cola').should('be.visible')
    cy.contains('Fallos en últimas 24 h: 1').should('be.visible')
    cy.contains('12 enviados en 24 h').should('be.visible')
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