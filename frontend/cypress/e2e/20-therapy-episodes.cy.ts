/// <reference types="cypress" />

export {}

const patient = {
  id: 14,
  full_name: 'Paciente Terapias',
  email: 'therapy-patient@example.test',
  phone: '+34000000000',
  created_at: '2026-03-01T10:00:00Z',
  has_data_processing_consent: true,
}

const profile = {
  code: 'speech_therapy',
  label: 'Logopedia / fonoaudiología',
  short_label: 'Logopedia',
  description: 'Evalúa objetivos de comunicación y registra sesiones y evolución.',
  specialties: ['Logopedia', 'Fonoaudiología'],
  availability: 'available',
  default_modules: ['clinical_notes', 'therapy_management'],
  terminology: { practitioner: 'Logopeda', appointment: 'Sesión', workspace: 'Consulta' },
}

describe('Episodios de terapias y rehabilitación', () => {
  let episodes: any[]

  beforeEach(() => {
    episodes = []
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 8,
        email: 'therapist@example.test',
        role: 'specialist',
        is_superuser: false,
        is_medical_professional: true,
        permissions: ['clinical.read', 'clinical.write'],
        home: '/doctor',
        clinic: {
          id: 3,
          name: 'Clínica Demo',
          status: 'active',
          clinic_type: 'speech_therapy',
          clinic_specialties: ['speech_therapy'],
          enabled_modules: ['clinical_notes', 'therapy_management'],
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
    cy.intercept('GET', '**/doctor/patients/14/therapy/episodes', (request) => {
      request.reply({ body: episodes })
    }).as('therapyList')
  })

  it('crea un episodio, un objetivo y registra una sesión con su evolución', () => {
    cy.intercept('POST', '**/doctor/patients/14/therapy/episodes', (request) => {
      episodes = [{
        id: 701,
        clinic_id: 3,
        patient_id: 14,
        discipline: 'speech_therapy',
        title: request.body.title,
        status: 'active',
        started_at: request.body.started_at,
        ended_at: null,
        referral_reason: request.body.referral_reason,
        created_by_id: 8,
        created_at: request.body.started_at,
        goals: [],
        sessions: [],
      }]
      request.reply({ statusCode: 201, body: episodes[0] })
    }).as('createEpisode')
    cy.intercept('POST', '**/doctor/patients/14/therapy/episodes/701/goals', (request) => {
      const goal = {
        id: 702,
        clinic_id: 3,
        patient_id: 14,
        episode_id: 701,
        description: request.body.description,
        status: 'active',
        target_date: null,
        created_by_id: 8,
        created_at: '2026-03-01T10:00:00Z',
        updated_at: '2026-03-01T10:00:00Z',
      }
      episodes[0].goals.push(goal)
      request.reply({ statusCode: 201, body: goal })
    }).as('createGoal')
    cy.intercept('POST', '**/doctor/patients/14/therapy/episodes/701/sessions', (request) => {
      const session = {
        id: 703,
        clinic_id: 3,
        patient_id: 14,
        episode_id: 701,
        consultation_id: null,
        performed_at: request.body.performed_at,
        duration_minutes: request.body.duration_minutes,
        session_notes: request.body.session_notes,
        home_program: request.body.home_program,
        goals_addressed: request.body.goals_addressed,
        created_by_id: 8,
        created_at: request.body.performed_at,
      }
      episodes[0].sessions.unshift(session)
      request.reply({ statusCode: 201, body: session })
    }).as('createTherapySession')

    cy.visit('/doctor/patients/14?tab=therapy', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'therapy-test-token')
        window.localStorage.setItem('doctor_token', 'therapy-test-token')
      },
    })
    cy.wait('@authMe')
    cy.wait('@clinicProfiles')
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.wait('@therapyList')
    cy.contains('h2', 'Terapias y rehabilitación').should('be.visible')

    cy.get('[data-testid="therapy-episodes"] input').first().should('be.enabled')
    cy.contains('label', 'Título del episodio').parent().find('input').type('Seguimiento de comunicación')
    cy.contains('label', 'Motivo o contexto de derivación').parent().find('textarea').type('Contexto de demostración')
    cy.contains('button', 'Crear episodio').click()
    cy.wait('@createEpisode').its('request.body.discipline').should('eq', 'speech_therapy')
    cy.wait('@therapyList')
    cy.contains('Seguimiento de comunicación').should('be.visible')

    cy.contains('button', 'Añadir objetivo').click()
    cy.contains('label', 'Objetivo acordado').parent().find('textarea').type('Registrar avances en tareas acordadas')
    cy.contains('button', 'Guardar objetivo').click()
    cy.wait('@createGoal')
    cy.wait('@therapyList')
    cy.contains('Registrar avances en tareas acordadas').should('be.visible')

    cy.contains('button', 'Añadir sesión').click()
    cy.contains('label', 'Registrar avances en tareas acordadas').parent().find('input[type="checkbox"]').check()
    cy.contains('label', 'Nota de evolución').parent().find('textarea').type('Evolución observada durante la sesión')
    cy.contains('button', 'Guardar sesión').click()
    cy.wait('@createTherapySession').its('request.body.goals_addressed').should('deep.equal', [702])
    cy.wait('@therapyList')
    cy.contains('Evolución observada durante la sesión').should('be.visible')
  })
})