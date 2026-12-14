/// <reference types="cypress" />

export {}

const tanitaPatient = {
  id: 14,
  full_name: 'Paciente Tanita',
  email: 'tanita-patient@example.test',
  phone: '+34000000000',
  created_at: '2026-01-01T10:00:00Z',
  has_data_processing_consent: true,
}

const measurements = [
  {
    id: 502,
    clinic_id: 3,
    patient_id: 14,
    measured_at: '2026-03-01T10:00:00Z',
    source: 'csv',
    source_row_number: 4,
    metrics: { weight: 78, body_fat_pct: 19.5 },
    segmental_metrics: { muscle_arm_left: 2.2 },
    created_by_id: 8,
    created_at: '2026-03-01T10:00:00Z',
    corrected_by_id: null,
    corrected_at: null,
  },
  {
    id: 501,
    clinic_id: 3,
    patient_id: 14,
    measured_at: '2026-02-01T10:00:00Z',
    source: 'manual',
    source_row_number: null,
    metrics: { weight: 80, body_fat_pct: 20.1 },
    segmental_metrics: {},
    created_by_id: 8,
    created_at: '2026-02-01T10:00:00Z',
    corrected_by_id: null,
    corrected_at: null,
  },
]

describe('Mediciones Tanita en la ficha clínica', () => {
  let tanitaResponse: any
  let permissions: string[]
  let nutritionAssessments: any[]

  beforeEach(() => {
    tanitaResponse = { body: measurements }
    permissions = ['clinical.read', 'clinical.write']
    nutritionAssessments = []

    cy.intercept('GET', '**/auth/me*', (request) => {
      request.reply({
        body: {
          id: 8,
          email: 'doctor@example.test',
          role: 'specialist',
          is_superuser: false,
          is_medical_professional: true,
          permissions,
          home: '/doctor',
          clinic: {
            id: 3,
            name: 'Clínica Demo',
            status: 'active',
            clinic_type: 'nutrition',
            clinic_specialties: ['nutrition'],
            enabled_modules: ['clinical_notes', 'nutrition_followup', 'tanita_measurements'],
          },
        },
      })
    }).as('authMe')
    cy.intercept('GET', '**/public/clinic-profiles', {
      body: {
        profiles: [{
          code: 'nutrition',
          label: 'Nutrición y dietética',
          short_label: 'Nutrición',
          description: 'Valoración y seguimiento nutricional.',
          specialties: ['Nutrición clínica'],
          availability: 'available',
          default_modules: ['clinical_notes', 'nutrition_followup', 'tanita_measurements'],
          terminology: { practitioner: 'Nutricionista', appointment: 'Consulta nutricional', workspace: 'Consulta' },
        }],
        module_catalog: {},
      },
    }).as('clinicProfiles')
    cy.intercept('GET', '**/doctor/patients', { body: [tanitaPatient] }).as('patientList')
    cy.intercept('GET', '**/doctor/patients/14/history*', { body: [] }).as('patientHistory')
    cy.intercept('GET', '**/doctor/patients/14/summary*', { body: { recent_visits: [] } })
    cy.intercept('GET', '**/rgpd/consent/14', { body: [] })
    cy.intercept('GET', '**/templates*', { body: [] })
    cy.intercept('GET', '**/templates/view-preferences*', { body: { preferences: null } })
    cy.intercept('GET', '**/doctor/patients/14/tanita', (request) => {
      request.reply(tanitaResponse)
    }).as('tanitaMeasurements')
  })

  function visitTanita(expectWritePermission = true) {
    cy.visit('/doctor/patients/14?tab=tanita', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'tanita-test-token')
        window.localStorage.setItem('doctor_token', 'tanita-test-token')
      },
    })
    cy.wait('@authMe').then(({ response }) => {
      if (expectWritePermission) {
        expect(response?.body.permissions).to.include('clinical.write')
      }
    })
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.location('pathname').should('eq', '/doctor/patients/14')
  }

  it('muestra la carga, los valores ausentes y la evolución recibida de la API', () => {
    tanitaResponse = { delay: 1500, body: measurements }
    cy.intercept('PATCH', '**/doctor/patients/14/tanita/502', (request) => {
      expect(request.body.metrics.weight).to.equal(78)
      expect(request.body.segmental_metrics.muscle_arm_left).to.equal(2.2)
      expect(request.body.correction_reason).to.equal('Corrección de prueba')
      measurements[0] = {
        ...measurements[0],
        ...request.body,
        corrected_by_id: 8,
        corrected_at: '2026-03-02T10:00:00Z',
      }
      request.reply({ body: measurements[0] })
    }).as('tanitaCorrection')
    cy.intercept('GET', '**/doctor/patients/14/tanita/502/pdf', {
      statusCode: 200,
      headers: {
        'content-type': 'application/pdf',
        'content-disposition': 'attachment; filename="tanita_ficha_14_502.pdf"',
      },
      body: '%PDF-1.4 mock\n%%EOF',
    }).as('tanitaOfficialPdf')
    cy.intercept('GET', '**/doctor/patients/14/tanita/reports/trend.pdf*', (request) => {
      request.reply({
        statusCode: 200,
        headers: {
          'content-type': 'application/pdf',
          'content-disposition': 'attachment; filename="tanita_evolucion_14_weight.pdf"',
        },
        body: '%PDF-1.4 mock\n%%EOF',
      })
    }).as('tanitaTrendPdf')
    visitTanita()

    cy.get('[data-testid="tanita-trend-loading"]').should('be.visible')
    cy.wait('@tanitaMeasurements')
    cy.get('[data-testid="tanita-measurement-history"]').should('be.visible')
    cy.get('[data-testid="tanita-measurement-502"]').within(() => {
      cy.contains('78 kg').should('be.visible')
      cy.contains('Fila 4').should('be.visible')
      cy.contains('IMC').parent().should('contain', '—')
      cy.contains('Masa muscular · Brazo izquierdo').parent().should('contain', '2,2')
    })
    cy.get('svg[aria-label="Evolución de peso en 2 mediciones"]').should('be.visible')

    cy.get('[data-testid="tanita-measurement-502"]').contains('button', 'Corregir medición').click()
    cy.get('[role="dialog"] textarea').type('Corrección de prueba')
    cy.get('[role="dialog"]').contains('button', 'Guardar corrección').click()
    cy.wait('@tanitaCorrection')
    cy.wait('@tanitaMeasurements')
    cy.get('[role="status"]').should('contain', 'Corrección guardada')
    cy.get('[data-testid="tanita-measurement-502"]').contains('Corregida').should('be.visible')

    cy.get('[data-testid="tanita-measurement-502"]').contains('button', 'Descargar ficha').click()
    cy.wait('@tanitaOfficialPdf').its('response.statusCode').should('eq', 200)
    cy.get('#tanita-report-start').type('2026-02-01')
    cy.get('#tanita-report-end').type('2026-03-01')
    cy.contains('button', 'Descargar informe gráfico').click()
    cy.wait('@tanitaTrendPdf').then(({ request, response }) => {
      expect(request.url).to.include('metrics=weight')
      expect(request.url).to.include('start_date=2026-02-01')
      expect(request.url).to.include('end_date=2026-03-01')
      expect(response?.headers['content-type']).to.include('application/pdf')
    })
  })

  it('previsualiza un CSV y representa los errores y posibles duplicados', () => {
    cy.intercept('POST', '**/doctor/patients/14/tanita/preview', {
      body: {
        rows: [{
          row_number: 2,
          measured_at: '2026-03-01T10:00:00',
          metrics: { weight: 78 },
          segmental_metrics: {},
        }],
        issues: [{ row_number: 3, message: 'Peso: valor no numérico' }],
        duplicate_candidates: [{
          row_number: 2,
          measured_at: '2026-03-01T10:00:00',
          candidate_measurement_id: 502,
          matched_row_number: null,
        }],
      },
    }).as('tanitaPreview')
    visitTanita()
    cy.wait('@tanitaMeasurements')

    cy.get('#tanita-csv-file').selectFile({
      contents: Cypress.Buffer.from('Fecha;Peso\n01/03/2026;78\n'),
      fileName: 'DATAX.CSV',
      mimeType: 'text/csv',
    })
    cy.contains('button', 'Previsualizar').click()
    cy.wait('@tanitaPreview')
    cy.get('[data-testid="tanita-import-preview"]').within(() => {
      cy.contains('1 filas válidas').should('be.visible')
      cy.contains('Fila 3: Peso: valor no numérico').should('be.visible')
      cy.contains('coincide con la medición #502').should('be.visible')
      cy.contains('He revisado los candidatos').should('be.visible')
      cy.contains('button', 'Importar 1 filas válidas').should('be.disabled')
    })
  })

  it('muestra el estado vacío y oculta las mutaciones a perfiles de solo lectura', () => {
    tanitaResponse = { body: [] }
    visitTanita()
    cy.wait('@tanitaMeasurements')
    cy.contains('Sin mediciones Tanita').should('be.visible')
    cy.contains('Sin datos para graficar').should('be.visible')
    cy.contains('button', 'Previsualizar').should('be.visible')

    cy.then(() => {
      permissions = ['clinical.read']
    })
    cy.reload()
    cy.wait('@authMe')
    cy.wait('@tanitaMeasurements')
    cy.contains('requieren permiso clínico de escritura').should('be.visible')
    cy.get('#tanita-csv-file').should('not.exist')
    cy.contains('button', 'Guardar medición').should('not.exist')
    cy.contains('button', 'Corregir medición').should('not.exist')
  })

  it('registra valoraciones nutricionales vinculadas a una medición Tanita', () => {
    const recordedAt = '2026-03-02T10:00:00.000Z'
    cy.intercept('GET', '**/doctor/patients/14/nutrition/assessments', (request) => {
      request.reply({ body: nutritionAssessments })
    }).as('nutritionList')
    cy.intercept('POST', '**/doctor/patients/14/nutrition/assessments', (request) => {
      expect(request.body.assessment_type).to.equal('initial')
      expect(request.body.goals).to.deep.equal(['Registrar hábitos'])
      expect(request.body.tanita_measurement_id).to.equal(502)
      const assessment = {
        id: 901,
        clinic_id: 3,
        patient_id: 14,
        assessment_type: 'initial',
        recorded_at: request.body.recorded_at || recordedAt,
        dietary_pattern: 'Patrón de demostración',
        goals: request.body.goals,
        professional_notes: null,
        tanita_measurement_id: 502,
        created_by_id: 8,
        created_at: recordedAt,
      }
      nutritionAssessments = [assessment]
      request.reply({
        statusCode: 201,
        body: assessment,
      })
    }).as('nutritionCreate')
    cy.visit('/doctor/patients/14?tab=nutrition', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'tanita-test-token')
        window.localStorage.setItem('doctor_token', 'tanita-test-token')
      },
    })
    cy.wait('@authMe')
    cy.wait('@clinicProfiles')
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.wait('@nutritionList')
    cy.wait('@tanitaMeasurements')
    cy.contains('h2', 'Valoración nutricional').should('be.visible')
    cy.contains('label', 'Patrón alimentario / valoración').parent().find('textarea').type('Patrón de demostración')
    cy.contains('label', 'Objetivos acordados (uno por línea)').parent().find('textarea').type('Registrar hábitos')
    cy.get('[data-testid="nutrition-assessments"] select').last().select('502')
    cy.contains('button', 'Guardar valoración').click()
    cy.wait('@nutritionCreate')
    cy.wait('@nutritionList')
    cy.get('[data-testid="nutrition-assessments"]').should('contain', 'Medición Tanita asociada: #502')
  })

  it('presenta el error de lectura sin exponer controles de captura', () => {
    permissions = ['clinical.read']
    tanitaResponse = {
      statusCode: 403,
      body: { detail: 'No tienes permiso para leer mediciones Tanita.' },
    }
    visitTanita(false)
    cy.wait('@tanitaMeasurements')
    cy.contains('No tienes permiso para leer mediciones Tanita.').should('be.visible')
  })
})