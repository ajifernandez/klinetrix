/// <reference types="cypress" />

const agendaData = {
  config: { start_hour: 8, end_hour: 21, slot_minutes: 30 },
  items: [],
  doctors: [
    { id: 21, name: 'Doctora Demo', specialty: 'Medicina general' },
    { id: 22, name: 'Doctor Demo', specialty: 'Medicina general' },
  ],
  specialties: ['Medicina general'],
  chairs: [],
  locations: [],
  blocks: [],
}

function assertAgendaUsesMainScroll() {
  cy.get('main').should('be.visible').then(($main) => {
    const main = $main[0]
    expect(window.getComputedStyle(main).overflowY).to.equal('auto')
    const nestedScrollers = Array.from(main.querySelectorAll<HTMLElement>('*')).filter((element) => {
      const overflowY = window.getComputedStyle(element).overflowY
      return ['auto', 'scroll'].includes(overflowY) && element.scrollHeight > element.clientHeight + 1
    })
    expect(nestedScrollers, 'nested vertical scroll containers').to.have.length(0)
  })
}

function stubAgenda(session: Record<string, unknown>, path: string) {
  cy.intercept('GET', '**/api/v1/auth/me', { body: session }).as('authMe')
  cy.intercept('GET', '**/api/v1/agenda*', { body: agendaData }).as('agenda')
  cy.visit(path, {
    onBeforeLoad(win) {
      win.localStorage.setItem('access_token', 'agenda-viewport-test-token')
    },
  })
  cy.wait('@authMe')
  cy.wait('@agenda')
}

describe('Vista de agenda a 1920×1080', () => {
  beforeEach(() => {
    cy.viewport(1920, 1080)
  })

  it('mantiene un solo scroll vertical en las vistas semanal y diaria', () => {
    stubAgenda({
      id: 21,
      email: 'doctor@example.test',
      role: 'specialist',
      is_superuser: false,
      home: '/doctor',
      permissions: ['clinical.read', 'consultations.own'],
      clinic: { id: 7, name: 'Clínica Demo', status: 'active', enabled_modules: ['clinical_notes'] },
    }, '/doctor/agenda')

    cy.contains('button', 'Semana').should('be.visible')
    cy.contains('button', 'Día').should('be.visible')
    assertAgendaUsesMainScroll()

    cy.contains('button', 'Día').click()
    cy.wait('@agenda')
    assertAgendaUsesMainScroll()
  })

  it('mantiene un solo scroll vertical en la vista agrupada por especialidad', () => {
    stubAgenda({
      id: 22,
      email: 'owner@example.test',
      role: 'owner',
      is_superuser: false,
      home: '/admin',
      permissions: ['consultations.manage'],
      clinic: { id: 7, name: 'Clínica Demo', status: 'active', enabled_modules: ['clinical_notes'] },
    }, '/admin/agenda')

    cy.contains('label', 'Agrupar por especialidad').find('input').check({ force: true })
    assertAgendaUsesMainScroll()
  })
})