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
  cy.get('main.overflow-y-auto').should('be.visible').then(($main) => {
    const main = $main[0]
    const documentWindow = main.ownerDocument.defaultView!
    expect(main.classList.contains('overflow-y-auto')).to.equal(true)
    const agendaDescendants = main.querySelectorAll<HTMLElement>(
      '[data-testid="agenda-week-calendar"] *, [data-testid="agenda-specialty-view"] *',
    )
    const nestedScrollers = Array.from(agendaDescendants).filter((element) => {
      const overflowY = documentWindow.getComputedStyle(element).overflowY
      const verticalScrollClass = ['overflow-auto', 'overflow-y-auto', 'overflow-scroll', 'overflow-y-scroll']
        .some((className) => element.classList.contains(className))
      return verticalScrollClass || (['auto', 'scroll'].includes(overflowY) && element.scrollHeight > element.clientHeight + 1)
    })
    expect(nestedScrollers, 'nested vertical scroll containers').to.have.length(0)
  })
}

function stubAgenda(session: Record<string, unknown>, path: string) {
  cy.intercept('GET', '**/api/v1/auth/me', { body: session }).as('authMe')
  cy.intercept('GET', '**/api/v1/agenda*', { body: agendaData }).as('agenda')
  cy.intercept('GET', '**/public/clinic-profiles', { body: { profiles: [], module_catalog: {} } })
  cy.intercept('POST', '**/auth/workstations/heartbeat', { body: { ok: true } })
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
      full_name: 'Doctora Demo',
      role: 'specialist',
      is_superuser: false,
      is_medical_professional: true,
      home: '/doctor',
      permissions: ['clinical.read', 'consultations.own'],
      addons: [],
      billing: null,
      membership_id: null,
      memberships: [],
      clinic: { id: 7, name: 'Clínica Demo', status: 'active', enabled_modules: ['clinical_notes', 'agenda_by_practitioner'] },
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
      full_name: 'Propietaria Demo',
      role: 'owner',
      is_superuser: false,
      is_medical_professional: false,
      home: '/admin',
      permissions: ['consultations.manage'],
      addons: [],
      billing: null,
      membership_id: null,
      memberships: [],
      clinic: { id: 7, name: 'Clínica Demo', status: 'active', enabled_modules: ['clinical_notes', 'agenda_by_practitioner'] },
    }, '/admin/agenda')

    cy.contains('label', 'Agrupar por especialidad').find('input').check({ force: true })
    assertAgendaUsesMainScroll()
  })
})