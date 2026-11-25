/// <reference types="cypress" />

describe('07 · Redirección de rutas privadas', () => {
  it('redirige al login al abrir rutas protegidas sin sesión', () => {
    ['/change-password', '/admin/settings', '/superadmin'].forEach((route) => {
      cy.visit(route, {
        onBeforeLoad(win) {
          win.localStorage.clear()
          win.sessionStorage.clear()
        },
      })

      cy.location('pathname', { timeout: 10_000 }).should('eq', '/login')
    })

    cy.contains('h1', 'Iniciar sesión').should('be.visible')
  })

  it('mantiene accesibles el registro y las reservas públicas sin sesión', () => {
    cy.visit('/signup', {
      onBeforeLoad(win) {
        win.localStorage.clear()
        win.sessionStorage.clear()
      },
    })
    cy.location('pathname').should('eq', '/signup')

    cy.visit('/booking', {
      onBeforeLoad(win) {
        win.localStorage.clear()
        win.sessionStorage.clear()
      },
    })
    cy.location('pathname').should('eq', '/booking')
  })

  it('permite plegar secciones de la barra lateral en ventanas de poca altura', () => {
    const session = {
      id: 1,
      email: 'qa@example.com',
      full_name: 'QA Automation',
      role: 'owner',
      is_superuser: false,
      is_medical_professional: false,
      permissions: [
        'clinical.read', 'consultations.manage', 'templates.manage', 'billing.view',
        'insurance.manage', 'services.manage', 'settlements.view', 'earnings.own',
        'staff.manage', 'settings.manage', 'subscription.view', 'audit.view', 'monitoring.view',
      ],
      addons: ['whatsapp_reminders'],
      home: '/admin',
      billing: {
        has_card: true,
        card_last4: '4242',
        status: 'active',
        trial_ends_at: null,
        access_mode: 'full',
        read_only_until: null,
        gateway_live: false,
        is_free: false,
        suspension_reason: null,
      },
      clinic: { id: 1, name: 'Clínica QA', status: 'active', access_mode: 'full' },
    }

    cy.viewport(1280, 768)
    cy.intercept('GET', '**/api/v1/**', (request) => {
      if (request.url.endsWith('/auth/me')) {
        request.alias = 'getSession'
        request.reply({ statusCode: 200, body: session })
      }
      else if (request.url.includes('/clinic/onboarding')) request.reply({ statusCode: 200, body: { complete: true, steps: [] } })
      else if (request.url.includes('/clinic/billing/summary')) request.reply({ statusCode: 200, body: { pending: 0, collected: 0 } })
      else if (request.url.includes('/billing/my-plan')) request.reply({ statusCode: 200, body: { plan_name: 'Professional' } })
      else request.reply({ statusCode: 200, body: [] })
    })
    cy.intercept('POST', '**/api/v1/auth/workstations/heartbeat', { statusCode: 200, body: { ok: true } })
    cy.visit('/admin', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'cypress-session-token')
      },
    })

    cy.wait('@getSession')
    cy.wait('@getSession')
    cy.contains('button[aria-controls]', 'Clínica').should('have.attr', 'aria-expanded', 'false')
    cy.contains('button[aria-controls]', 'Clínica').click()
    cy.contains('button[aria-controls]', 'Clínica').should('have.attr', 'aria-expanded', 'true')
    cy.contains('a[href="/admin/settings"]', 'Datos de la clínica').should('be.visible')

    cy.contains('button[aria-controls]', 'Datos y herramientas').should('have.attr', 'aria-expanded', 'false')
    cy.contains('button[aria-controls]', 'Datos y herramientas').click()
    cy.contains('button[aria-controls]', 'Clínica').should('have.attr', 'aria-expanded', 'false')
    cy.contains('a[href="/admin/import"]', 'Importar datos (CSV)').should('be.visible')
    cy.get('aside nav').should(($nav) => {
      expect($nav[0].scrollHeight).to.be.at.most($nav[0].clientHeight)
    })
  })
})