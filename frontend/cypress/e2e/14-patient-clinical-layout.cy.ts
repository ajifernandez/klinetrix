/// <reference types="cypress" />

describe('Ficha clínica del paciente', () => {
  beforeEach(() => {
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 14,
        email: 'doctor@example.test',
        role: 'specialist',
        is_superuser: false,
        home: '/doctor',
        permissions: ['clinical.read', 'clinical.write'],
      },
    }).as('authMe')
    cy.intercept('GET', '**/doctor/patients', {
      body: [{
        id: 14,
        full_name: 'Paciente de prueba',
        email: 'patient@example.test',
        phone: '+34000000000',
        created_at: '2026-12-01T10:00:00Z',
      }],
    }).as('patientList')
    cy.intercept('GET', '**/doctor/patients/*/history*', {
      body: [{
        id: 140,
        patient_id: 14,
        chief_complaint: 'Revisión anual',
        background: 'Antecedente de prueba',
        assessment: 'Evolución estable',
        plan: 'Seguimiento habitual',
        allergies: 'Penicilina, Ibuprofeno',
        medications: 'Tratamiento de prueba',
        created_at: '2026-12-01T10:00:00Z',
      }],
    }).as('clinicalHistory')
    cy.intercept('GET', '**/doctor/patients/*/summary*', {
      body: { recent_visits: [] },
    }).as('patientSummary')
    cy.intercept('GET', '**/templates*', { body: [] })

    cy.visit('/doctor/patients/14', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'patient-layout-test-token')
        win.localStorage.setItem('doctor_token', 'patient-layout-test-token')
      },
    })
    cy.wait('@authMe').its('response.statusCode').should('eq', 200)
    cy.wait('@patientList').its('response.body.0.id').should('eq', 14)
    cy.wait('@clinicalHistory').its('response.body.0.allergies').should('eq', 'Penicilina, Ibuprofeno')
    cy.location('pathname').should('eq', '/doctor/patients/14')
  })

  it('mantiene alergias y advertencia clínica arriba, a todo el ancho, en ambas pestañas', () => {
    cy.contains('Paciente de prueba').should('be.visible')
    cy.get('[data-testid="patient-clinical-priority"]')
      .should('be.visible')
      .and('have.class', 'w-full')
      .within(() => {
        cy.contains('Alergias y alertas clínicas').should('be.visible')
        cy.contains('Penicilina').should('be.visible')
        cy.contains('Ibuprofeno').should('be.visible')
        cy.contains('Confirma su vigencia antes de prescribir').should('be.visible')
      })

    cy.get('[data-testid="patient-clinical-priority"]').then(($priority) => {
      const priorityTop = $priority[0].getBoundingClientRect().top
      const tabsTop = Cypress.$('[data-testid="patient-detail-tabs"]')[0].getBoundingClientRect().top
      expect(priorityTop).to.be.lessThan(tabsTop)
    })

    cy.contains('button', 'Notas clínicas').click()
    cy.get('[data-testid="patient-clinical-priority"]').should('be.visible')
    cy.contains('button', 'Nueva nota').click()
    cy.get('[data-testid="clinical-field-allergies"]')
      .should('have.attr', 'data-layout', 'full')
      .and('have.class', 'col-span-full')
      .find('textarea')
      .should('be.visible')
  })
})