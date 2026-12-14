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
  it('oculta emulación del menú y activa soporte desde la ficha de clínica', () => {
    authenticateSuperadmin()
    cy.intercept('GET', '**/api/v1/platform/overview', {
      body: { month: '2026-11', mrr: 0, active_clinics: 0, clinics: 0, seats: 0, addons_mrr: 0, unpaid: 0, rows: [], addon_revenue: [] },
    })
    cy.intercept('GET', '**/api/v1/billing/plans', { body: [] })
    cy.intercept('GET', '**/api/v1/platform/dev-reset', { body: { enabled: false, phrase: 'BORRAR TODO' } })
    cy.intercept('GET', '**/api/v1/platform/demo-requests', { body: [] })
    cy.intercept('GET', '**/api/v1/billing/clinics/1', { body: clinic })
    cy.intercept('POST', '**/api/v1/impersonation/impersonate-clinic', {
      statusCode: 200,
      body: {
        access_token: 'impersonation-test-token',
        token_type: 'bearer',
        mode: 'support_access',
        impersonator_email: superadmin.email,
        target_user_id: superadmin.id,
        target_user_email: superadmin.email,
        target_user_role: 'owner',
        target_clinic_id: clinic.clinic_id,
        clinic_name: clinic.name,
        expires_at: '2026-11-30T18:00:00',
        session_id: 1,
        started_at: '2026-11-30T10:00:00',
      },
    }).as('impersonateClinic')

    cy.visit('/superadmin', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-test-token')
        win.localStorage.setItem('telemed_workstation_id', workstationId)
      },
    })
    cy.get('aside').should('contain.text', superadmin.email)
    cy.contains('a', 'Emulación').should('not.exist')
    cy.get('a[href="/superadmin/impersonate"]').should('not.exist')

    cy.visit('/superadmin/clinics/1', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-test-token')
        win.localStorage.setItem('telemed_workstation_id', workstationId)
      },
    })

    cy.contains('button', 'Entrar como admin (soporte)').click()
    cy.wait('@impersonateClinic').then(({ request }) => {
      expect(request.headers['x-workstation-id']).to.equal(workstationId)
    })
    cy.contains(`Acceso de soporte activado para ${clinic.name}.`).should('be.visible')
    cy.contains('Los cambios se registrarán con tu identidad.').should('be.visible')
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

    cy.contains('button', 'Entrar como admin (soporte)').click()
    cy.wait('@impersonateClinicError').then(({ request }) => {
      expect(request.headers['x-workstation-id']).to.equal(workstationId)
    })
    cy.contains('No se pudo identificar este navegador. Recarga la página e inicia sesión de nuevo.').should('be.visible')
    cy.get('[data-testid="clinic-context-summary"]').should('contain.text', clinic.name)
  })

  it('muestra el acceso de soporte y lo revoca desde monitorización', () => {
    const supportUser = {
      id: superadmin.id,
      email: superadmin.email,
      role: 'owner',
      is_superuser: false,
      is_medical_professional: false,
      permissions: ['audit.view', 'settings.manage', 'billing.manage'],
      addons: [],
      home: '/admin',
      billing: null,
      clinic: { id: clinic.clinic_id, name: clinic.name, status: 'active', access_mode: 'full' },
      membership_id: null,
      memberships: [],
      support_access: true,
    }
    cy.intercept('GET', '**/api/v1/auth/me', (request) => {
      request.reply({ body: request.headers.authorization?.includes('support-token') ? supportUser : superadmin })
    })
    cy.intercept('GET', '**/api/v1/monitoring/metrics', {
      body: {
        timestamp: '2026-11-30T10:00:00',
        consultations: { today: 0, completed_today: 0, this_week: 0, avg_duration_minutes: 0 },
        users: { doctors: 1, patients: 1 },
        clinics: { total: 1, active: 1 },
      },
    })
    cy.intercept('GET', '**/api/v1/monitoring/usage/summary?days=30', {
      body: { period_days: 30, since: '2026-10-31', status_breakdown: {}, specialty_breakdown: {} },
    })
    cy.intercept('POST', '**/api/v1/auth/workstations/heartbeat', { body: { active: true } })
    cy.intercept('POST', '**/api/v1/impersonation/stop-impersonation', {
      statusCode: 200,
      body: { message: 'Support access stopped', mode: 'support_access' },
    }).as('stopSupportAccess')

    cy.visit('/admin/monitoring', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-token')
        win.localStorage.setItem('impersonation_token', 'support-token')
        win.localStorage.setItem('refresh_token', 'superadmin-refresh-token')
        win.localStorage.setItem('auth_email', superadmin.email)
        win.localStorage.setItem('telemed_workstation_id', workstationId)
        win.localStorage.setItem('impersonation_info', JSON.stringify({
          mode: 'support_access',
          impersonator_email: superadmin.email,
          target_user_email: superadmin.email,
          target_clinic_id: clinic.clinic_id,
          clinic_name: clinic.name,
          expires_at: '2026-11-30T18:00:00',
        }))
      },
    })

    cy.contains('Acceso de soporte activo').should('be.visible')
    cy.contains(clinic.name).should('be.visible')
    cy.get('button[aria-label="Finalizar acceso de soporte"]').click()
    cy.wait('@stopSupportAccess').then(({ request }) => {
      expect(request.headers.authorization).to.equal('Bearer support-token')
      expect(request.headers['x-workstation-id']).to.equal(workstationId)
    })
  })

  it('identifica al superadmin y la sesión en el registro de auditoría', () => {
    const supportUser = {
      id: superadmin.id,
      email: superadmin.email,
      role: 'owner',
      is_superuser: false,
      is_medical_professional: false,
      permissions: ['audit.view', 'settings.manage'],
      addons: [],
      home: '/admin',
      billing: null,
      clinic: { id: clinic.clinic_id, name: clinic.name, status: 'active', access_mode: 'full' },
      membership_id: null,
      memberships: [],
      support_access: true,
    }
    cy.intercept('GET', '**/api/v1/auth/me', { body: supportUser })
    cy.intercept('GET', '**/api/v1/rgpd/audit/logs*', {
      body: {
        items: [{
          id: 17,
          user_id: superadmin.id,
          user_email: superadmin.email,
          action: 'SUPPORT_ACCESS_CHANGE',
          resource_type: 'Clinic',
          resource_id: clinic.clinic_id,
          patient_id: null,
          clinic_id: clinic.clinic_id,
          support_access_session_id: 17,
          ip_address: '192.0.2.1',
          created_at: '2026-11-30T10:00:00',
          details: 'PATCH /api/v1/clinic/settings completed successfully',
        }],
        total: 1,
        limit: 50,
        offset: 0,
      },
    })

    cy.visit('/admin/audit-logs', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'superadmin-token')
        win.localStorage.setItem('impersonation_token', 'support-token')
        win.localStorage.setItem('telemed_workstation_id', workstationId)
        win.localStorage.setItem('impersonation_info', JSON.stringify({
          mode: 'support_access',
          impersonator_email: superadmin.email,
          target_user_email: superadmin.email,
          target_clinic_id: clinic.clinic_id,
          clinic_name: clinic.name,
          expires_at: '2026-11-30T18:00:00',
        }))
      },
    })

    cy.contains(superadmin.email).should('be.visible')
    cy.contains('Acceso de soporte · sesión #17').should('be.visible')
    cy.contains('PATCH /api/v1/clinic/settings completed successfully').should('be.visible')
  })
})