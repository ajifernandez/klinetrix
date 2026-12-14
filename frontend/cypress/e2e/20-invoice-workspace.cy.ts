/// <reference types="cypress" />

const invoices = [
  {
    id: 5,
    number: 'K-2026-0005',
    issue_date: '2026-12-10',
    patient_name: 'Ana García',
    insurer_name: null,
    payer_type: 'patient',
    total: 120,
    collected_amount: 0,
    balance_due: 120,
    status: 'issued',
    payment_reference: null,
  },
  {
    id: 4,
    number: 'K-2026-0004',
    issue_date: '2026-12-09',
    patient_name: 'Luis Pérez',
    insurer_name: 'Sanitas',
    payer_type: 'insurer',
    total: 100,
    collected_amount: 100,
    balance_due: 0,
    status: 'paid',
    payment_reference: 'TRANSFER-001',
  },
]

const session = {
  id: 101,
  email: 'clinica.demo@example.test',
  full_name: 'Dirección Clínica Demo',
  role: 'owner',
  is_superuser: false,
  is_medical_professional: false,
  permissions: ['billing.view', 'billing.manage', 'settlements.view', 'settings.manage'],
  addons: [],
  home: '/admin',
  billing: {
    has_card: true,
    card_last4: '4242',
    status: 'active',
    trial_ends_at: null,
    access_mode: 'active',
    read_only_until: null,
    gateway_live: false,
    is_free: false,
    suspension_reason: null,
  },
  clinic: { id: 3, name: 'Clínica Demo', status: 'active', access_mode: 'active' },
  membership_id: 12,
  memberships: [],
}

describe('20 · Espacio de trabajo de facturación', () => {
  beforeEach(() => {
    cy.intercept('**/api/v1/**', (request) => {
      const path = new URL(request.url).pathname.replace(/^\/api\/v1/, '').replace(/\/$/, '') || '/'
      if (path === '/auth/me') return request.reply({ body: session })
      if (path === '/auth/workstations/heartbeat') return request.reply({ body: { ok: true } })
      if (path === '/clinic/onboarding') return request.reply({ body: { complete: true, steps: [] } })
      if (path === '/clinic/settings') return request.reply({ body: { name: 'Clínica Demo' } })
      if (path === '/clinic/invoices' && request.method === 'GET') return request.reply({ body: invoices })
      if (path === '/clinic/billing/summary') {
        return request.reply({ body: { invoiced: 220, collected: 100, pending: 120, pending_insurers: 0, pending_patients: 120 } })
      }
      if (path === '/clinic/invoices/5/pay' && request.method === 'POST') {
        request.alias = 'payInvoice'
        return request.reply({ body: { ...invoices[0], status: 'paid' } })
      }
      return request.reply({ body: [] })
    })
  })

  it('busca facturas, filtra pendientes y registra un pago con referencia', () => {
    cy.visit('/admin/invoices', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'invoice-workspace-test-token')
      },
    })

    cy.contains('K-2026-0005').should('be.visible')
    cy.contains('K-2026-0004').should('be.visible')
    cy.get('[aria-label="Buscar facturas"]').type('Ana García')
    cy.contains('K-2026-0005').should('be.visible')
    cy.contains('K-2026-0004').should('not.exist')

    cy.get('[aria-label="Buscar facturas"]').clear()
    cy.get('[aria-label="Filtrar por pagador"]').select('insurer')
    cy.contains('K-2026-0004').should('be.visible')
    cy.contains('K-2026-0005').should('not.exist')

    cy.get('[aria-label="Filtrar por pagador"]').select('')
    cy.contains('button', 'Pendientes').click()
    cy.contains('K-2026-0005').should('be.visible')
    cy.contains('K-2026-0004').should('not.exist')
    cy.contains('button', 'Registrar pago').click()
    cy.contains('K-2026-0005').should('be.visible')
    cy.contains('label', 'Método de pago').parent().find('select').select('transfer')
    cy.get('input[placeholder="Referencia de la transferencia"]').type('TRANSFER-2026-001')
    cy.contains('button', 'Confirmar pago').click()
    cy.wait('@payInvoice').its('request.body').should('deep.equal', {
      method: 'transfer',
      reference: 'TRANSFER-2026-001',
    })
  })
})

export {}