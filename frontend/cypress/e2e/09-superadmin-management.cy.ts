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
  cy.intercept('**/auth/me*', {
    statusCode: 200,
    body: { id: 1, email: 'support@example.test', is_superuser: true, role: 'superuser' },
  })
  cy.visit(path, { onBeforeLoad: (window) => {
    window.localStorage.setItem('access_token', 'mock-superadmin-token')
    window.localStorage.setItem('cookies_ack', '1')
  } })
  cy.window().should((window) => {
    expect(window.localStorage.getItem('access_token')).to.eq('mock-superadmin-token')
    expect(window.location.pathname).to.eq(path)
  })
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
    cy.intercept('GET', '**/platform/clinics/7/addons', { body: [] })
    cy.intercept('GET', '**/platform/clinics/7/deal', { body: { override: null, discounts: [] } })
    cy.intercept('GET', '**/billing/plans', { body: [{ id: 1, name: 'Starter', monthly_price: 29, included_workstations: 2, doctors_limit: 2 }] })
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

    cy.contains('button[role="tab"]', 'Datos fiscales').click()
    cy.contains('Identificación fiscal').should('be.visible')
    cy.contains('Contacto de facturación').should('be.visible')
    cy.contains('Numeración de facturas').should('be.visible')
    cy.contains('Faltan 3 datos obligatorios').should('be.visible')
    cy.contains('button', 'Editar datos fiscales').click()
    cy.get('input[name="legal_name"]').should('have.attr', 'required')
    cy.get('input[name="tax_id"]').should('have.attr', 'required')
    cy.get('input[name="address"]').should('have.attr', 'required')
  })

  it('previsualiza cambios fiscales y comerciales antes de guardarlos en conjunto', () => {
    const savedClinic = {
      ...clinicDetail,
      legal_name: 'Clínica Demo S.L.',
      tax_id: 'B12345678',
      address: 'Calle Mayor 1, Madrid',
      email: 'facturacion@example.test',
      phone: '+34 910 000 000',
    }
    const addons = [
      {
        code: 'patient_portal',
        name: 'Portal de pacientes',
        description: 'Portal para pacientes',
        monthly_price: 19,
        pricing_model: 'flat',
        is_active: true,
        released: true,
        included_units: 0,
        unit_price: 0,
        unit_label: null,
        enabled: false,
        custom_price: null,
        quantity: 1,
        expires_at: null,
        notes: null,
      },
      {
        code: 'whatsapp_bulk',
        name: 'WhatsApp',
        description: 'Recordatorios por mensaje',
        monthly_price: 9,
        pricing_model: 'per_unit',
        is_active: true,
        released: true,
        included_units: 0,
        unit_price: 0,
        unit_label: 'mensaje',
        enabled: false,
        custom_price: null,
        quantity: 1,
        expires_at: null,
        notes: null,
      },
    ]

    cy.intercept('GET', '**/billing/clinics/7', { body: savedClinic })
    cy.intercept('GET', '**/platform/clinics/7/addons', { body: addons }).as('clinicAddons')
    cy.intercept('GET', '**/platform/clinics/7/deal', { body: { override: null, discounts: [] } })
    cy.intercept('GET', '**/billing/plans', {
      body: [
          { id: 1, name: 'Starter', monthly_price: 29, included_workstations: 2, doctors_limit: 2, is_free: false },
        { id: 2, name: 'Professional', monthly_price: 59, included_workstations: 3, doctors_limit: 6, is_free: false },
      ],
    })
    cy.intercept('GET', '**/platform/clinics/7/history', { body: [] })
    cy.intercept('PUT', '**/platform/clinics/7/configuration', { body: { detail: 'Configuración guardada' } }).as('saveConfiguration')
    cy.intercept('POST', '**/billing/clinics/7/fiscal-data').as('legacyFiscalSave')
    cy.intercept('PATCH', '**/platform/clinics/7').as('legacyClinicSave')
    cy.intercept('PUT', '**/platform/clinics/7/addons/*').as('legacyAddonSave')

    enterAsSuperadmin('/superadmin/clinics/7')
    cy.contains('button[role="tab"]', 'Plan y condiciones').click()
    cy.wait('@clinicAddons').its('response.body').should('have.length', 2)
    cy.get('[data-testid^="clinic-addon-row-"]').should('have.length', 2)
    const planSelect = () => cy.contains('label', 'Plan').parent().find('select')
    planSelect().select('2')
    cy.get('input[aria-label="Puestos simultáneos contratados"]').clear().type('4')
    cy.get('input[placeholder="Precio pactado"]').first().clear().type('15')
    cy.get('[data-testid="clinic-addon-row-whatsapp_bulk"]').within(() => {
      cy.get('input').should('have.length', 2)
    }).then(($row) => {
      const style = $row[0].ownerDocument.defaultView!.getComputedStyle($row[0])
      expect(style.display).to.eq('grid')
      expect(style.alignItems).to.eq('center')
    })

    cy.contains('button[role="tab"]', 'Datos fiscales').click()
    cy.contains('button', 'Editar datos fiscales').click()
    cy.get('input[name="legal_name"]').clear().type('Clínica Demo Renovada S.L.')
    cy.contains('button[role="tab"]', 'Plan y condiciones').click()
    planSelect().should('have.value', '2')
    cy.get('input[aria-label="Puestos simultáneos contratados"]').should('have.value', '4')
    cy.get('input[placeholder="Precio pactado"]').first().should('have.value', '15')

    cy.get('@saveConfiguration.all').should('have.length', 0)
    cy.contains('button', 'Revisar y guardar').click()
    cy.get('[role="dialog"]')
      .should('contain.text', 'Clínica Demo Renovada S.L.')
      .and('contain.text', 'Professional')
      .and('contain.text', '4')
    cy.get('[role="dialog"]').invoke('text').should('include', '15,00')
    cy.contains('[role="dialog"] button', 'Confirmar y guardar').click()
    cy.wait('@saveConfiguration').its('request.body').should((body) => {
      expect(body.plan_id).to.eq(2)
      expect(body.billable_workstations).to.eq(4)
      expect(body.fiscal_data.legal_name).to.eq('Clínica Demo Renovada S.L.')
      expect(body.addons).to.deep.include({
        code: 'patient_portal',
        enabled: false,
        custom_price: 15,
        quantity: 1,
        expires_at: null,
        notes: null,
      })
    })
    cy.get('@legacyFiscalSave.all').should('have.length', 0)
    cy.get('@legacyClinicSave.all').should('have.length', 0)
    cy.get('@legacyAddonSave.all').should('have.length', 0)
  })

  it('muestra descripción e historial al abrir un ticket de soporte', () => {
    cy.intercept('GET', '**/support/admin/tickets*', {
      body: [{
        id: 88,
        subject: 'La agenda no carga',
        category: 'technical',
        status: 'open',
        priority: 'high',
        created_at: '2026-11-30T10:00:00',
        updated_at: '2026-11-30T10:30:00',
      }],
    })
    cy.intercept('GET', '**/support/admin/stats', {
      body: { total: 1, by_status: { open: 1 }, by_category: { technical: 1 }, by_priority: { high: 1 } },
    })
    cy.intercept('GET', '**/support/tickets/88', {
      body: {
        id: 88,
        clinic_id: 7,
        user_id: 10,
        subject: 'La agenda no carga',
        body: 'Al abrir la agenda aparece una pantalla en blanco desde esta mañana.',
        category: 'technical',
        status: 'open',
        priority: 'high',
        assigned_to: null,
        resolved_at: null,
        closed_at: null,
        created_at: '2026-11-30T10:00:00',
        updated_at: '2026-11-30T10:30:00',
        messages: [
          { id: 1, ticket_id: 88, user_id: 10, body: 'Hemos reproducido el problema.', is_internal: false, created_at: '2026-11-30T10:20:00' },
          { id: 2, ticket_id: 88, user_id: 1, body: 'Revisar el despliegue de la clínica.', is_internal: true, created_at: '2026-11-30T10:30:00' },
        ],
      },
    }).as('supportTicketDetail')

    enterAsSuperadmin('/superadmin/support')
    cy.get('[data-testid="support-ticket-toggle-88"]').click()
    cy.wait('@supportTicketDetail')
    cy.contains('Al abrir la agenda aparece una pantalla en blanco desde esta mañana.').should('be.visible')
    cy.contains('Hemos reproducido el problema.').should('be.visible')
    cy.contains('Revisar el despliegue de la clínica.').should('be.visible')
    cy.contains('Nota interna').should('be.visible')
  })

  it('permite responder al creador desde el detalle del ticket', () => {
    cy.intercept('GET', '**/support/admin/tickets*', {
      body: [{
        id: 88,
        subject: 'La agenda no carga',
        category: 'technical',
        status: 'open',
        priority: 'high',
        created_at: '2026-11-30T10:00:00',
        updated_at: '2026-11-30T10:30:00',
      }],
    })
    cy.intercept('GET', '**/support/admin/stats', {
      body: { total: 1, by_status: { open: 1 }, by_category: { technical: 1 }, by_priority: { high: 1 } },
    })
    cy.intercept('GET', '**/support/tickets/88', {
      body: {
        id: 88,
        clinic_id: 7,
        user_id: 10,
        subject: 'La agenda no carga',
        body: 'Al abrir la agenda aparece una pantalla en blanco desde esta mañana.',
        category: 'technical',
        status: 'open',
        priority: 'high',
        assigned_to: null,
        resolved_at: null,
        closed_at: null,
        created_at: '2026-11-30T10:00:00',
        updated_at: '2026-11-30T10:30:00',
        messages: [],
      },
    }).as('supportTicketDetail')
    cy.intercept('POST', '**/support/tickets/88/messages', (request) => {
      request.reply({
        statusCode: 200,
        body: {
          id: 3,
          ticket_id: 88,
          user_id: 1,
          body: request.body.body,
          is_internal: request.body.is_internal,
          created_at: '2026-11-30T10:45:00',
        },
      })
    }).as('sendSupportReply')

    enterAsSuperadmin('/superadmin/support')
    cy.get('[data-testid="support-ticket-toggle-88"]').click()
    cy.wait('@supportTicketDetail')
    cy.get('[data-testid="support-reply-input"]').type('Ya estamos revisando el problema.')
    cy.get('[data-testid="support-reply-submit"]').click()

    cy.wait('@sendSupportReply').its('request.body').should('deep.equal', {
      body: 'Ya estamos revisando el problema.',
      is_internal: false,
    })
    cy.contains('Ya estamos revisando el problema.').should('be.visible')
    cy.get('[data-testid="support-reply-input"]').should('have.value', '')
  })
})