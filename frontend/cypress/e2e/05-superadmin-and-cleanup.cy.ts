/// <reference types="cypress" />

describe('05 · Super Admin y limpieza aislada', () => {
  beforeEach(() => cy.loginAsE2EOwner())

  it('deniega a la clínica acceso a métricas y operaciones de Super Admin', () => {
    cy.apiCall('GET', '/platform/overview').its('status').should('eq', 403)
    cy.apiCall('GET', '/platform/analytics').its('status').should('eq', 403)
  })

  it('gestiona únicamente el tenant E2E', function () {
    cy.task('provisionE2ERoles')
    cy.e2eConfig().then(({ e2ePrefix, superadminEmail, superadminPassword }) => {
    cy.apiCall('GET', '/auth/me').then(({ body: owner }) => {
      const clinicId = owner.clinic.id
      cy.loginAsCredentials(superadminEmail, superadminPassword, 'superadmin')
      cy.visit('/superadmin')
      cy.contains('Resumen de la plataforma').should('be.visible')
      cy.contains('th', 'Líneas de factura').should('be.visible')
      cy.apiCall('GET', '/platform/overview').then(({ body: overview }) => {
        const clinic = overview.rows.find((row: any) => row.name.includes(e2ePrefix))
        expect(clinic, 'tenant E2E in billing overview').to.exist
        expect(clinic.invoice_lines, 'preview invoice lines').to.be.an('array').and.not.be.empty
        cy.get(`[data-testid="invoice-lines-${clinic.clinic_id}"]`).should('contain.text', clinic.invoice_lines[0].concept)
      })
      cy.visit('/superadmin/dpo-register')
      cy.get('aside').should('exist')
      cy.visit('/superadmin/status')
      cy.get('aside').should('exist')
      cy.contains('Estado del sistema').should('be.visible')
      cy.apiCall('GET', '/platform/overview').then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(JSON.stringify(body)).to.contain(e2ePrefix)
      })
      cy.apiCall('POST', `/billing/clinics/${clinicId}/suspend?reason=Prueba%20E2E`).its('status').should('eq', 200)
      cy.apiCall('POST', `/billing/clinics/${clinicId}/reactivate`).its('status').should('eq', 200)
      cy.apiCall('PUT', `/platform/clinics/${clinicId}/addons/video_consultation`, { enabled: true }).its('status').should('eq', 200)
      cy.apiCall('PUT', `/platform/clinics/${clinicId}/addons/video_consultation`, { enabled: false }).its('status').should('eq', 200)
    })
    })
  })

})