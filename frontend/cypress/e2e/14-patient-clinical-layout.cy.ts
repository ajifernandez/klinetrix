/// <reference types="cypress" />

describe('Ficha clínica del paciente', () => {
  let consentGranted: boolean
  let createdNote: any
  let createFailure: { statusCode: number; body: any } | null
  let failCreateWithNetwork: boolean

  beforeEach(() => {
    consentGranted = false
    createdNote = null
    createFailure = null
    failCreateWithNetwork = false
    cy.intercept('GET', '**/rgpd/consent/14', (request) => {
      request.reply({ body: consentGranted ? [{
        id: 1,
        consent_type: 'data_processing',
        version: '1.0',
        is_active: true,
        consented_at: '2026-12-11T10:00:00Z',
        signed: false,
      }] : [] })
    }).as('patientConsents')
    cy.intercept('POST', '**/rgpd/consent/14*', (request) => {
      consentGranted = true
      request.reply({ body: { id: 1, consented_at: '2026-12-11T10:00:00Z', version: '1.0' } })
    }).as('recordConsent')
    cy.intercept('POST', '**/doctor/patients/14/history', (request) => {
      if (failCreateWithNetwork) {
        request.destroy()
        return
      }
      const response = !consentGranted
        ? { statusCode: 403, body: { detail: 'El paciente no tiene consentimiento activo de tratamiento de datos.' } }
        : createFailure || { statusCode: 200, body: { id: 141, patient_id: 14, chief_complaint: request.body.chief_complaint, created_at: '2026-12-11T10:01:00Z' } }
      if (consentGranted && !createFailure) createdNote = response.body
      request.reply(response)
    }).as('createNote')
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 14,
        email: 'doctor@example.test',
        role: 'specialist',
        is_superuser: false,
        home: '/doctor',
        permissions: ['clinical.read', 'clinical.write'],
        clinic: { id: 1, name: 'Clínica de prueba', status: 'active', enabled_modules: ['clinical_notes'] },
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
    cy.intercept('GET', '**/doctor/patients/*/history*', (request) => {
      request.reply({ body: [
        ...(createdNote ? [createdNote] : []),
        {
          id: 140,
          patient_id: 14,
          chief_complaint: 'Revisión anual',
          background: 'Antecedente de prueba',
          assessment: 'Evolución estable',
          plan: 'Seguimiento habitual',
          allergies: 'Penicilina, Ibuprofeno',
          medications: 'Tratamiento de prueba',
          created_at: '2026-12-01T10:00:00Z',
        },
      ] })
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
    cy.get('[data-testid="clinical-note-form-actions"]').should('be.visible').then(($actions) => {
      cy.contains('label', 'Motivo de consulta').then(($label) => {
        expect($actions[0].getBoundingClientRect().top).to.be.lessThan($label[0].getBoundingClientRect().top)
      })
    })
    cy.get('[data-testid="clinical-field-allergies"]')
      .should('have.attr', 'data-layout', 'full')
      .and('have.class', 'col-span-full')
      .find('textarea')
      .should('be.visible')
  })

  it('separa el listado del detalle completo de cada nota', () => {
    cy.contains('button', 'Notas clínicas').click()
    cy.get('[data-testid="clinical-note-list"]').should('be.visible')
    cy.get('[data-testid="clinical-note-summary-140"]')
      .should('be.visible')
      .and('not.contain', 'Antecedente de prueba')
      .within(() => cy.contains('button', 'Ver detalle').click())

    cy.get('[data-testid="clinical-note-detail"]')
      .should('be.visible')
      .within(() => {
        cy.contains('Nota #140').should('be.visible')
        cy.contains('Antecedente de prueba').should('be.visible')
      })
    cy.get('[data-testid="clinical-note-list"]').should('not.exist')

    cy.contains('button', 'Volver al listado').click()
    cy.get('[data-testid="clinical-note-list"]').should('be.visible')
    cy.get('[data-testid="clinical-note-detail"]').should('not.exist')
  })

  it('permite gestionar el consentimiento desde el formulario de notas', () => {
    cy.contains('button', 'Notas clínicas').click()
    cy.contains('button', 'Nueva nota').click()
    cy.contains('label', 'Motivo de consulta').parent().find('textarea').type('Consulta de prueba')
    cy.contains('button', 'Guardar nota').click()
    cy.wait('@createNote').its('response.statusCode').should('eq', 403)
    cy.get('[data-testid="clinical-note-save-error"]')
      .should('contain', 'El paciente no tiene consentimiento activo de tratamiento de datos.')

    cy.get('[data-testid="clinical-consent"]').within(() => {
      cy.contains('Tratamiento de datos (RGPD)').should('be.visible')
      cy.contains('li', 'Tratamiento de datos (RGPD)').within(() => {
        cy.contains('button', 'Registrar').click()
      })
    })

    cy.get('[role="dialog"]').within(() => {
      cy.contains('p', 'El paciente puede firmar en pantalla; la firma es opcional.').should('be.visible')
      cy.contains('button', 'Registrar').click()
    })
    cy.wait('@recordConsent').its('request.url').should('contain', 'consent_type=data_processing')
    cy.get('[data-testid="clinical-consent"]').within(() => {
      cy.contains('li', 'Tratamiento de datos (RGPD)').should('contain', 'Otorgado el')
    })
    cy.contains('button', 'Guardar nota').click()
    cy.wait('@createNote').its('response.statusCode').should('eq', 200)
    cy.get('[data-testid="clinical-note-detail"]').should('be.visible').and('contain', 'Nota #141')
    cy.get('[data-testid="clinical-note-list"]').should('not.exist')
  })

  it('explica el campo obligatorio antes de permitir guardar', () => {
    cy.contains('button', 'Notas clínicas').click()
    cy.contains('button', 'Nueva nota').click()

    cy.get('[data-testid="clinical-note-form"]')
      .should('contain', 'Completa los campos marcados con *. El motivo de consulta es obligatorio.')
      .find('textarea')
      .first()
      .should('have.attr', 'required')
    cy.contains('button', 'Guardar nota').click()
    cy.get('[data-testid="clinical-note-save-error"]')
      .should('contain', 'Completa los campos obligatorios: Motivo de consulta.')
    cy.get('[data-testid="clinical-note-field-chief_complaint"]')
      .should('have.attr', 'aria-invalid', 'true')
  })

  it('muestra la validación del servidor sin borrar el borrador', () => {
    consentGranted = true
    createFailure = {
      statusCode: 422,
      body: { detail: [{ loc: ['body', 'chief_complaint'], msg: 'Field required', type: 'missing' }] },
    }
    cy.contains('button', 'Notas clínicas').click()
    cy.contains('button', 'Nueva nota').click()
    cy.contains('label', 'Motivo de consulta').parent().find('textarea').type('Consulta pendiente de validar')
    cy.contains('button', 'Guardar nota').click()

    cy.wait('@createNote').its('response.statusCode').should('eq', 422)
    cy.get('[data-testid="clinical-note-save-error"]')
      .should('contain', 'No se pudo guardar la nota. Revisa: Motivo de consulta.')
    cy.contains('label', 'Motivo de consulta').parent().find('textarea')
      .should('have.value', 'Consulta pendiente de validar')
  })

  it('conserva el borrador y permite reintentar si falla la conexión', () => {
    consentGranted = true
    failCreateWithNetwork = true
    cy.contains('button', 'Notas clínicas').click()
    cy.contains('button', 'Nueva nota').click()
    cy.contains('label', 'Motivo de consulta').parent().find('textarea').type('Consulta pendiente de conexión')
    cy.contains('button', 'Guardar nota').click()

    cy.wait('@createNote').should('have.property', 'error')
    cy.get('[data-testid="clinical-note-save-error"]')
      .should('contain', 'No se pudo conectar. El borrador sigue disponible; comprueba la conexión e inténtalo de nuevo.')
    cy.contains('label', 'Motivo de consulta').parent().find('textarea')
      .should('have.value', 'Consulta pendiente de conexión')
    cy.contains('button', 'Guardar nota').should('be.enabled')
  })
})