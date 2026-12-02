/// <reference types="cypress" />

describe('09 · Datos fiscales del personal de la clínica', () => {
  it('guarda y vuelve a mostrar el número de colegiado', () => {
    const initialLicenseNumber = 'COL-OLD-123'
    let licenseNumber = initialLicenseNumber
    const staffMember = {
      id: 42,
      email: 'doctor@example.test',
      full_name: 'Dra. E2E',
      role: 'specialist',
      specialty: 'Medicina de familia',
      license_number: licenseNumber,
      is_active: true,
      is_medical_professional: true,
      commission_pct: 0,
      tax_id: '12345678A',
      address: 'Calle de prueba 1',
      irpf_pct: 15,
      last_login: null,
      is_demo: false,
    }

    cy.intercept('GET', '**/api/v1/auth/me*', {
      body: {
        id: 1,
        email: 'owner@example.test',
        full_name: 'Owner E2E',
        role: 'owner',
        is_superuser: false,
        is_medical_professional: false,
        permissions: ['staff.manage'],
        addons: [],
        home: '/admin',
        billing: null,
        clinic: { id: 7, name: 'Clínica Demo E2E', status: 'active' },
        membership_id: 70,
        memberships: [],
      },
    }).as('authMe')
    cy.intercept('POST', '**/api/v1/auth/workstations/heartbeat*', { body: { ok: true } })
    cy.intercept('GET', '**/api/v1/clinic/staff*', (request) => {
      request.alias = licenseNumber === initialLicenseNumber
        ? 'initialStaffList'
        : 'updatedStaffList'
      request.reply({ body: [{ ...staffMember, license_number: licenseNumber }] })
    })
    cy.intercept('GET', '**/api/v1/clinic/memberships*', {
      body: { members: [], invitations: [] },
    })
    cy.intercept('PATCH', '**/api/v1/clinic/staff/42', (request) => {
      licenseNumber = request.body.license_number
      request.reply({ body: { ...staffMember, license_number: licenseNumber } })
    }).as('saveStaffFiscalDetails')

    cy.visit('/admin/personal', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'staff-fiscal-test-token')
        window.localStorage.setItem('cookies_ack', '1')
      },
    })
    cy.wait('@authMe')
    cy.wait('@initialStaffList')
    cy.contains('Dra. E2E').should('be.visible')
    cy.contains('button', 'Datos fiscales').click()

    cy.contains('label', 'Nº colegiado').invoke('attr', 'for').then((id) => {
      expect(id).to.be.a('string').and.not.be.empty
      cy.get(`[id="${id}"]`).clear().type('COL-NEW-456')
    })
    cy.contains('button', 'Guardar').click()

    cy.wait('@saveStaffFiscalDetails')
      .its('request.body.license_number')
      .should('eq', 'COL-NEW-456')
    cy.wait('@updatedStaffList')
    cy.contains('button', 'Datos fiscales').click()
    cy.contains('label', 'Nº colegiado').invoke('attr', 'for').then((id) => {
      cy.get(`[id="${id}"]`).should('have.value', 'COL-NEW-456')
    })
  })
})