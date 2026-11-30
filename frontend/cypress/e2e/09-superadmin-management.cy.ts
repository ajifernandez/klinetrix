/// <reference types="cypress" />

const clinicDetail = {
  clinic_id: 7,
  name: 'Clínica Demo E2E',
  domain: null,
  owner_name: 'Owner E2E',
  owner_email: 'owner@example.test',
  created_at: '2026-11-01T10:00:00',
  updated_at: '2026-11-28T15:00:00',
  status: 'active',
  plan_name: 'Starter',
  plan_id: 1,
  billable_workstations: 2,
  trial_ends_at: null,
  suspended_at: null,
  suspension_reason: null,
  billing_access_mode: 'active',
  read_only_until: null,
  payment_failures: 0,
  legal_name: null,
  tax_id: null,
  address: null,
  phone: null,
  email: null,
  invoice_prefix: 'TM',
  has_card: true,
  card_last4: '4242',
  email_configured: true,
  email_invoices_enabled: false,
  active_addons: [],
  consultations_used: 0,
  consultations_limit: 100,
  doctors_used: 2,
  doctors_limit: 2,
  rooms_used: 1,
  rooms_limit: 2,
  video_minutes: 0,
  storage_mb: 0,
  warning_level: 'green',
  monthly_revenue: 29,
  invoices: [],
  overrides: [],
}

const user = {
  id: 42,
  email: 'doctor@example.test',
  full_name: 'Dra. E2E',
  is_active: true,
  is_superuser: false,
  is_first_login: false,
  created_at: '2026-11-01T10:00:00',
  last_login: '2026-11-29T10:00:00',
  memberships: [{
    membership_id: 92,
    clinic_id: 7,
    clinic_name: 'Clínica Demo E2E',
    clinic_status: 'active',
    role: 'specialist',
    status: 'active',
    is_medical_professional: true,
  }],
}

const enterAsSuperadmin = (path: string) => {
  cy.intercept('GET', '**/auth/me', { body: { id: 1, email: 'support@example.test', is_superuser: true, role: 'superuser' } })
  cy.visit(path, { onBeforeLoad: (window) => {
    window.localStorage.setItem('access_token', 'mock-superadmin-token')
    window.localStorage.setItem('cookies_ack', '1')
  } })
}

describe('09 · Backoffice Superadmin: equipo, usuarios y facturación', () => {
  it('busca una cuenta global y muestra sus membresías en el detalle', () => {
    cy.intercept('GET', '**/billing/clinics', { body: [{ clinic_id: 7, name: 'Clínica Demo E2E' }] })
    cy.intercept('GET', '**/platform/users?*', { body: { items: [user], total: 1, limit: 50, offset: 0 } })
    cy.intercept('GET', '**/platform/users/42', { body: user })

    enterAsSuperadmin('/superadmin/users')
    cy.get('input[placeholder="Nombre, correo o nombre de clínica"]').type('doctor@example.test')
    cy.contains('button', 'Buscar').click()
    cy.contains('doctor@example.test').should('be.visible')
    cy.contains('a', 'Ver detalle').click()
    cy.contains('Clínicas y permisos').should('be.visible')
    cy.contains('Dra. E2E').should('be.visible')
    cy.contains('Clínica Demo E2E').should('be.visible')
    cy.contains('Médico / especialista').should('be.visible')
  })

  it('organiza ficha, equipo y facturas en tabs; reset de contraseña requiere ticket', () => {
    cy.intercept('GET', '**/billing/clinics/7', { body: clinicDetail })
    cy.intercept('GET', '**/platform/clinics/7/members', {
      body: {
        members: [
          { ...user, membership_id: 91, membership_role: 'owner', membership_status: 'active', is_medical_professional: false, email: 'owner@example.test', full_name: 'Owner E2E', id: 10 },
          { ...user, membership_id: 92, membership_role: 'specialist', membership_status: 'active' },
        ],
        invitations: [],
      },
    })
    cy.intercept('GET', '**/billing/clinics/7/invoices', {
      body: [{
        id: 987654,
        clinic_id: 7,
        month: '2026-11',
        plan_base_price: 29,
        excess_consultations: 0,
        excess_doctors: 0,
        excess_users: 0,
        excess_charges: 0,
        addons_charges: 0,
        lines: [],
        total_amount: 29,
        currency: 'EUR',
        status: 'overdue',
        kind: 'invoice',
        name: 'TM-E2E-2026-11',
        number: 987654,
        net_total: 29,
        vat_rate: 21,
        vat_total: 6.09,
        payment_attempts: 1,
        refunded: 0,
        discount_total: 0,
        gateway_status: 'card_declined',
        refund_of_id: null,
        due_date: '2026-12-01T00:00:00',
        paid_at: null,
        pdf_url: null,
        created_at: '2026-11-01T10:00:00',
      }],
    })
    cy.intercept('GET', '**/platform/invoices/987654/attempts', {
      body: [{ id: 5, manual: false, success: false, amount: 29, status: 'card_declined', card_last4: '4242', at: '2026-11-28T10:00:00' }],
    })
    cy.intercept('POST', '**/platform/users/42/password-reset', { statusCode: 202, body: { message: 'accepted' } }).as('passwordReset')

    enterAsSuperadmin('/superadmin/clinics/7')
    cy.get('[data-testid="clinic-context-summary"]')
      .should('be.visible')
      .and('contain.text', 'Clínica Demo E2E')
      .and('contain.text', 'owner@example.test')
      .and('contain.text', 'Última modificación')
      .and('contain.text', 'Puestos contratados')
    cy.contains('button[role="tab"]', 'Resumen').should('have.attr', 'aria-selected', 'true')
    cy.contains('button[role="tab"]', 'Equipo').click()
    cy.get('[data-testid="clinic-context-summary"]').should('be.visible')
    cy.contains('Equipo registrado').should('be.visible')
    cy.contains('Propietario (protegido)').should('be.visible')
    cy.get('[data-testid="clinic-member-10"]').find('select').should('not.exist')
    cy.get('[data-testid="clinic-member-42"]').contains('Restablecer contraseña').click()
    cy.get('input[placeholder="Ej. 123"]').type('987')
    cy.contains('button', 'Enviar enlace').click()
    cy.wait('@passwordReset').its('request.body.support_ticket_id').should('eq', 987)

    cy.contains('button[role="tab"]', 'Facturas y cobros').click()
    cy.get('[data-testid="clinic-context-summary"]').should('be.visible')
    cy.contains('TM-E2E-2026-11').should('be.visible')
    cy.get('main').last().scrollTo('bottom')
    cy.contains('button', '1 intento(s)').click()
    cy.contains('card_declined').should('be.visible')
    cy.contains('4242').should('be.visible')
  })
})