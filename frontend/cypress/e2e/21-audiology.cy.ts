/// <reference types="cypress" />

export {}

const patient = {
  id: 14,
  full_name: 'Paciente Audiología',
  email: 'audiology-patient@example.test',
  phone: '+34000000000',
  created_at: '2026-03-01T10:00:00Z',
  has_data_processing_consent: true,
}

const profile = {
  code: 'audiology',
  label: 'Audiología',
  short_label: 'Audiología',
  description: 'Valoraciones auditivas seriadas.',
  specialties: ['Audiología'],
  availability: 'available',
  default_modules: ['clinical_notes', 'audiology_assessments'],
  terminology: { practitioner: 'Audiólogo', appointment: 'Evaluación', workspace: 'Cabina' },
}

describe('Valoraciones auditivas seriadas', () => {
  let assessments: any[]

  beforeEach(() => {
    assessments = []
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 8,
        email: 'audiologist@example.test',
        role: 'specialist',
        is_superuser: false,
        is_medical_professional: true,
        permissions: ['clinical.read', 'clinical.write'],
        home: '/doctor',
        clinic: {
          id: 3,
          name: 'Clínica Demo',
          status: 'active',
          clinic_type: 'audiology',
          clinic_specialties: ['audiology'],
          enabled_modules: ['clinical_notes', 'audiology_assessments'],
        },
      },
    }).as('authMe')
    cy.intercept('GET', '**/public/clinic-profiles', {
      body: { profiles: [profile], module_catalog: {} },
    }).as('clinicProfiles')
    cy.intercept('GET', '**/doctor/patients', { body: [patient] }).as('patientList')
    cy.intercept('GET', '**/doctor/patients/14/history*', { body: [] }).as('patientHistory')
    cy.intercept('GET', '**/doctor/patients/14/summary*', { body: { recent_visits: [] } })
    cy.intercept('GET', '**/rgpd/consent/14', { body: [] })
    cy.intercept('GET', '**/templates*', { body: [] })
    cy.intercept('GET', '**/templates/view-preferences*', { body: { preferences: null } })
    cy.intercept('GET', '**/doctor/patients/14/audiology/assessments', (request) => {
      request.reply({ body: assessments })
    }).as('audiologyList')
  })

  it('guarda una serie con frecuencias, unidad y procedencia visibles', () => {
    cy.intercept('POST', '**/doctor/patients/14/audiology/assessments', (request) => {
      expect(request.body.thresholds).to.deep.equal([
        { frequency_hz: 250, left_db_hl: 15, right_db_hl: 10 },
      ])
      expect(request.body.source).to.equal('manual')
      const assessment = {
        id: 801,
        clinic_id: 3,
        patient_id: 14,
        performed_at: request.body.performed_at,
        test_type: request.body.test_type,
        threshold_unit: 'dB HL',
        thresholds: request.body.thresholds,
        source: request.body.source,
        provenance: request.body.provenance,
        notes: request.body.notes,
        clinical_document_id: null,
        created_by_id: 8,
        created_at: request.body.performed_at,
      }
      assessments = [assessment]
      request.reply({ statusCode: 201, body: assessment })
    }).as('createAudiologyAssessment')

    cy.visit('/doctor/patients/14?tab=audiology', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'audiology-test-token')
        window.localStorage.setItem('doctor_token', 'audiology-test-token')
      },
    })
    cy.wait('@authMe')
    cy.wait('@clinicProfiles')
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.wait('@audiologyList')
    cy.contains('h2', 'Valoraciones auditivas').should('be.visible')
    cy.get('[aria-label="250 Hz izquierdo dB HL"]').type('15')
    cy.get('[aria-label="250 Hz derecho dB HL"]').type('10')
    cy.contains('label', 'Procedencia (equipo, operador o informe)').parent().find('input').type('Audiómetro de demostración')
    cy.contains('button', 'Guardar valoración').click()
    cy.wait('@createAudiologyAssessment')
    cy.wait('@audiologyList')
    cy.get('[data-testid="audiology-assessment-801"]')
      .should('contain', 'dB HL')
      .and('contain', 'Audiómetro de demostración')
  })
})