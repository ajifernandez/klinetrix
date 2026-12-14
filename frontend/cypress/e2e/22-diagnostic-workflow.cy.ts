/// <reference types="cypress" />

export {}

const patient = {
  id: 14,
  full_name: 'Paciente Diagnóstico',
  email: 'diagnostic-patient@example.test',
  phone: '+34000000000',
  created_at: '2026-03-01T10:00:00Z',
  has_data_processing_consent: true,
}

const profile = {
  code: 'ambulatory_diagnostics',
  label: 'Diagnóstico ambulatorio',
  short_label: 'Diagnóstico',
  description: 'Solicitudes y resultados clínicos.',
  specialties: ['Diagnóstico ambulatorio'],
  availability: 'available',
  default_modules: ['clinical_notes', 'diagnostic_workflow'],
  terminology: { practitioner: 'Profesional de diagnóstico', appointment: 'Prueba', workspace: 'Sala de pruebas' },
}

describe('Solicitudes y resultados de diagnóstico ambulatorio', () => {
  let orders: any[]

  beforeEach(() => {
    orders = []
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 8,
        email: 'diagnostics@example.test',
        role: 'specialist',
        is_superuser: false,
        is_medical_professional: true,
        permissions: ['clinical.read', 'clinical.write'],
        home: '/doctor',
        clinic: {
          id: 3,
          name: 'Clínica Demo',
          status: 'active',
          clinic_type: 'ambulatory_diagnostics',
          clinic_specialties: ['ambulatory_diagnostics'],
          enabled_modules: ['clinical_notes', 'diagnostic_workflow'],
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
    cy.intercept('GET', '**/doctor/patients/14/diagnostics/orders', (request) => {
      request.reply({ body: orders })
    }).as('diagnosticOrders')
  })

  it('mantiene solicitud y resultado separados y muestra el estado trazable', () => {
    cy.intercept('POST', '**/doctor/patients/14/diagnostics/orders', (request) => {
      const order = {
        id: 901,
        clinic_id: 3,
        patient_id: 14,
        test_code: request.body.test_code,
        test_name: request.body.test_name,
        indication: request.body.indication,
        status: 'requested',
        requested_at: '2026-03-01T10:00:00Z',
        scheduled_at: null,
        created_by_id: 8,
        created_at: '2026-03-01T10:00:00Z',
        result: null,
      }
      orders = [order]
      request.reply({ statusCode: 201, body: order })
    }).as('createDiagnosticOrder')
    cy.intercept('PATCH', '**/doctor/patients/14/diagnostics/orders/901', (request) => {
      orders[0].status = request.body.status
      orders[0].scheduled_at = request.body.scheduled_at
      request.reply({ body: orders[0] })
    }).as('scheduleDiagnosticOrder')
    cy.intercept('POST', '**/doctor/patients/14/diagnostics/orders/901/results', (request) => {
      const result = {
        id: 902,
        clinic_id: 3,
        patient_id: 14,
        order_id: 901,
        performed_at: request.body.performed_at,
        result_summary: request.body.result_summary,
        structured_values: request.body.structured_values,
        source: request.body.source,
        provenance: request.body.provenance,
        clinical_document_id: null,
        created_by_id: 8,
        created_at: request.body.performed_at,
      }
      orders[0].status = 'completed'
      orders[0].result = result
      request.reply({ statusCode: 201, body: orders[0] })
    }).as('createDiagnosticResult')

    cy.visit('/doctor/patients/14?tab=diagnostics', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'diagnostics-test-token')
        window.localStorage.setItem('doctor_token', 'diagnostics-test-token')
      },
    })
    cy.wait('@authMe')
    cy.wait('@clinicProfiles')
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.wait('@diagnosticOrders')
    cy.contains('h2', 'Diagnóstico ambulatorio').should('be.visible')

    cy.contains('label', 'Prueba solicitada').parent().find('input').type('Prueba de ejemplo')
    cy.contains('label', 'Motivo o contexto de la solicitud').parent().find('textarea').type('Solicitud sintética de prueba')
    cy.contains('button', 'Crear solicitud').click()
    cy.wait('@createDiagnosticOrder')
    cy.wait('@diagnosticOrders')
    cy.contains('Prueba de ejemplo').should('be.visible')

    cy.contains('button', 'Programar').click()
    cy.contains('button', 'Guardar programación').click()
    cy.wait('@scheduleDiagnosticOrder')
    cy.wait('@diagnosticOrders')
    cy.contains('Programada').should('be.visible')

    cy.contains('button', 'Registrar resultado').click()
    cy.contains('label', 'Resumen del resultado (opcional)').parent().find('textarea').type('Resultado sintético')
    cy.contains('label', 'Valores estructurados (una fila: etiqueta | valor | unidad opcional)').parent().find('textarea').type('Medición | Valor de ejemplo | u')
    cy.contains('label', 'Procedencia (equipo, operador o informe)').parent().find('input').type('Captura manual de demostración')
    cy.contains('button', 'Guardar resultado').click()
    cy.wait('@createDiagnosticResult').its('request.body.structured_values').should('deep.equal', [
      { label: 'Medición', value: 'Valor de ejemplo', unit: 'u' },
    ])
    cy.wait('@diagnosticOrders')
    cy.contains('Completada').should('be.visible')
    cy.get('[data-testid="diagnostic-result-902"]').should('contain', 'Resultado sintético')
  })
})