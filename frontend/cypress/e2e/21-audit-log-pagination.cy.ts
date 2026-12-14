/// <reference types="cypress" />

const auditLogs = Array.from({ length: 51 }, (_, index) => ({
  id: index + 1,
  user_id: 701,
  user_email: `usuario-${index + 1}@example.test`,
  action: index % 2 === 0 ? 'VIEW_RECORD' : 'EDIT_RECORD',
  resource_type: index % 2 === 0 ? 'ClinicalRecord' : 'Patient',
  resource_id: index + 1,
  patient_id: 501,
  clinic_id: 301,
  ip_address: '192.0.2.1',
  created_at: new Date(Date.UTC(2026, 10, 30, 12, 0, -index)).toISOString(),
  details: `Auditoría de demostración ${index + 1}`,
  support_access_session_id: null,
}))

const session = {
  id: 701,
  email: 'admin@example.test',
  full_name: 'Administración',
  role: 'owner',
  is_superuser: true,
  is_medical_professional: false,
  permissions: ['audit.view'],
  addons: [],
  home: '/admin',
  billing: null,
  clinic: null,
  membership_id: null,
  memberships: [],
}

describe('21 · Paginación y filtros de auditoría', () => {
  beforeEach(() => {
    cy.intercept('**/api/v1/**', (request) => {
      const url = new URL(request.url)
      const path = url.pathname.replace(/^\/api\/v1/, '').replace(/\/$/, '') || '/'
      if (path === '/auth/me') return request.reply({ body: session })
      if (path === '/auth/workstations/heartbeat') return request.reply({ body: { ok: true } })
      if (path === '/rgpd/audit/logs') {
        const params = url.searchParams
        const filtered = auditLogs.filter((log) => {
          if (params.get('action') && log.action !== params.get('action')) return false
          if (params.get('resource_type') && log.resource_type !== params.get('resource_type')) return false
          if (params.get('patient_id') && String(log.patient_id) !== params.get('patient_id')) return false
          if (params.get('clinic_id') && String(log.clinic_id) !== params.get('clinic_id')) return false
          if (params.get('q') && !`${log.user_email} ${log.action} ${log.resource_type} ${log.details}`.toLowerCase().includes(params.get('q')!.toLowerCase())) return false
          if (params.get('from_date') && log.created_at.slice(0, 10) < params.get('from_date')!) return false
          if (params.get('to_date') && log.created_at.slice(0, 10) > params.get('to_date')!) return false
          return true
        })
        const limit = Number(params.get('limit') || 50)
        const offset = Number(params.get('offset') || 0)
        request.alias = 'auditLogs'
        return request.reply({
          body: { items: filtered.slice(offset, offset + limit), total: filtered.length, limit, offset },
        })
      }
      return request.reply({ body: [] })
    })
  })

  it('muestra el total, avanza páginas y filtra en el servidor', () => {
    cy.visit('/admin/audit-logs', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'audit-pagination-test-token')
      },
    })

    cy.wait('@auditLogs')
    cy.contains('Resultados filtrados').parent().should('contain.text', '51')
    cy.contains('Mostrando 1–50 de 51 registros').should('be.visible')
    cy.contains('usuario-51@example.test').should('not.exist')
    cy.contains('button', 'Siguiente').click()
    cy.wait('@auditLogs')
    cy.contains('Mostrando 51–51 de 51 registros').should('be.visible')
    cy.contains('usuario-51@example.test').should('be.visible')

    cy.get('input[placeholder="VIEW_RECORD"]').type('VIEW_RECORD')
    cy.get('input[placeholder="ClinicalRecord"]').type('ClinicalRecord')
    cy.get('input[placeholder="Texto libre…"]').type('usuario-1')
    cy.get('input[type="number"]').first().type('501')
    cy.get('input[type="number"]').last().type('301')
    cy.get('input[type="date"]').first().type('2026-11-30')
    cy.get('input[type="date"]').last().type('2026-11-30')
    cy.contains('button', 'Aplicar filtros').click()
    cy.wait('@auditLogs').then(({ request }) => {
      const params = new URL(request.url).searchParams
      expect(params.get('action')).to.equal('VIEW_RECORD')
      expect(params.get('resource_type')).to.equal('ClinicalRecord')
      expect(params.get('patient_id')).to.equal('501')
      expect(params.get('clinic_id')).to.equal('301')
      expect(params.get('from_date')).to.equal('2026-11-30')
      expect(params.get('to_date')).to.equal('2026-11-30')
      expect(params.get('q')).to.equal('usuario-1')
    })
    cy.contains('Mostrando 1–6 de 6 registros').should('be.visible')
  })
})

export {}