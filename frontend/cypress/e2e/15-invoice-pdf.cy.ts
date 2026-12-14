describe('15 · Descarga de factura SaaS', () => {
  const invoice = {
    id: 987,
    name: 'TM-2026-000987',
    kind: 'invoice',
    month: '2026-12',
    due_date: '2026-12-10',
    total_amount: 35.09,
    status: 'paid',
  }

  it('muestra la factura y abre el PDF desde el panel de suscripción', () => {
    cy.viewport(1440, 900)
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 8,
        email: 'owner@example.test',
        full_name: 'Propietaria Demo',
        role: 'owner',
        is_superuser: false,
        is_medical_professional: false,
        permissions: ['settings.manage', 'subscription.view'],
        addons: [],
        home: '/admin',
        billing: { status: 'active' },
        clinic: { id: 3, name: 'Clínica Demo', status: 'active' },
        membership_id: 12,
        memberships: [],
      },
    }).as('authMe')
    cy.intercept('POST', '**/auth/workstations/heartbeat*', { body: { ok: true } })
    cy.intercept('GET', '**/clinic/subscription*', {
      body: {
        clinic: { status: 'active' },
        plan: {
          name: 'Professional',
          custom_terms: false,
          monthly_price: 59,
          included_workstations: 3,
          doctors_limit: 6,
          excess_workstation_price: 12,
          excess_doctor_price: 19,
          included_users: 2,
        },
        estimate: {
          month: '2026-12',
          total_amount: 59,
          addons_charges: 0,
          lines: [{ concept: 'Professional', qty: 1, unit: 59, amount: 59 }],
        },
        billable_workstations: 1,
        licenses: { doctors: 1, admins: 0 },
        addons: [],
      },
    }).as('subscription')
    cy.intercept('GET', '**/clinic/billing/info*', {
      body: {
        gateway_live: false,
        card: { brand: 'visa', last4: '4242', exp: '12/34' },
        company_name: 'Clínica Demo SL',
      },
    })
    cy.intercept('GET', '**/clinic/billing/invoices*', { body: [invoice] }).as('invoices')
    cy.intercept('GET', '**/clinic/plans*', {
      body: [{
        id: 2,
        name: 'Professional',
        monthly_price: 59,
        included_workstations: 3,
        doctors_limit: 6,
        excess_workstation_price: 12,
        excess_doctor_price: 19,
        included_users: 2,
        current: true,
      }],
    })
    cy.intercept('GET', `**/clinic/billing/invoices/${invoice.id}/pdf`, {
      statusCode: 200,
      headers: {
        'content-type': 'application/pdf',
        'content-disposition': `attachment; filename="${invoice.name}.pdf"`,
      },
      body: '%PDF-1.4 synthetic invoice',
    }).as('invoicePdf')

    cy.visit('/admin/subscription', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'invoice-pdf-test-token')
      },
    })

    cy.wait('@authMe')
    cy.wait('@subscription')
    cy.wait('@invoices')
    cy.get('body').should(($body) => {
      expect($body.text()).to.contain('Facturas de Klinetrix')
    })
    cy.window().then((window) => cy.stub(window, 'open').as('openedPdf'))
    cy.contains('tr', invoice.name).within(() => {
      cy.contains('button', 'PDF').should('be.visible').click({ force: true })
    })
    cy.wait('@invoicePdf').then(({ request, response }) => {
      expect(request.headers.authorization).to.equal('Bearer invoice-pdf-test-token')
      expect(response?.statusCode).to.equal(200)
      expect(response?.headers['content-type']).to.contain('application/pdf')
      expect(response?.body).to.contain('%PDF-1.4')
    })
    cy.get('@openedPdf').should('have.been.calledOnce')
  })
})