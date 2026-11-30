/// <reference types="cypress" />

const superadmin = {
  id: 1,
  email: 'superadmin@example.test',
  role: 'it_admin',
  is_superuser: true,
  home: '/superadmin',
  permissions: ['platform.manage'],
}

const clinic = {
  clinic_id: 1,
  name: 'Clínica de prueba',
  domain: null,
  status: 'active',
  plan_name: 'Starter',
  plan_id: 1,
  billable_workstations: 1,
  trial_ends_at: null,
  suspended_at: null,
  suspension_reason: null,
  billing_access_mode: 'full',
  read_only_until: null,
  payment_failures: 0,
  legal_name: null,
  tax_id: null,
  address: null,
  phone: null,
  email: null,
  invoice_prefix: 'TEST',
  has_card: false,
  card_last4: null,
  email_configured: false,
  email_invoices_enabled: false,
  active_addons: [],
  consultations_used: 0,
  consultations_limit: 10,
  doctors_used: 1,
  doctors_limit: 2,
  rooms_used: 0,
  rooms_limit: 1,
  video_minutes: 0,
  storage_mb: 0,
  warning_level: 'green',
  monthly_revenue: 0,
  invoices: [],
  overrides: [],
}

const workstationId = 'qa-impersonation-workstation-0001'

function authenticateSuperadmin() {
  cy.intercept('GET', '**/api/v1/auth/me', { body: superadmin })
}

describe('11 · Emulación de clínicas', () => {
  it('envía el identificador de puesto al emular desde el listado', () => {
    authenticateSuperadmin()
    cy.intercept('GET', '**/api/v1/impersonation/clinics*', {
      body: [{
        id: clinic.clinic_id,
        name: clinic.name,
        status: clinic.status,
        plan_name: clinic.plan_name,
        admin_user: {
          id: 2,
          email: 'owner@example.test',
          full_name: 'Owner Demo',
          role: 'owner',
        },
        user_count: 1,
      }],
    })
    cy.intercept('POST', '**/api/v1/impersonation/impersonate-clinic', {
      statusCode: 200,
      body: {
        access_token: 'impersonation-test-token',
        token_type: 'bearer',
        impersonator_email: superadmin.email,
        target_user_id: 2,
        target_user_email: 'owner@example.test',
        target_user_role: 'owner',
        target_clinic_id: clinic.clinic_id,
        session_id: 1,
        started_at: '2026-11-30T10:00:00',
      },
    }).as('impersonateClinic')

    cy.visit('/superadmin/impersonate', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-test-token')
        win.localStorage.setItem('telemed_workstation_id', workstationId)
      },
    })

    cy.contains('button', 'Emular como admin').click()
    cy.wait('@impersonateClinic').then(({ request }) => {
      expect(request.headers['x-workstation-id']).to.equal(workstationId)
    })
    cy.contains('Ahora emulas a owner@example.test').should('be.visible')
  })

  it('muestra errores estructurados de la API sin bloquear la página', () => {
    authenticateSuperadmin()
    cy.intercept('GET', '**/api/v1/billing/clinics/1', { body: clinic })
    cy.intercept('POST', '**/api/v1/impersonation/impersonate-clinic', (request) => {
      request.reply({
        statusCode: 400,
        body: {
          detail: {
            code: 'WORKSTATION_ID_REQUIRED',
            message: 'No se pudo identificar este navegador. Recarga la página e inicia sesión de nuevo.',
          },
        },
      })
    }).as('impersonateClinicError')

    cy.visit('/superadmin/clinics/1', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-test-token')
        win.localStorage.setItem('telemed_workstation_id', workstationId)
      },
    })

    cy.contains('button', 'Emular como admin').click()
    cy.wait('@impersonateClinicError').then(({ request }) => {
      expect(request.headers['x-workstation-id']).to.equal(workstationId)
    })
    cy.contains('No se pudo identificar este navegador. Recarga la página e inicia sesión de nuevo.').should('be.visible')
    cy.contains('h1', clinic.name).should('be.visible')
  })
})