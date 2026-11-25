/// <reference types="cypress" />

describe('03 · Flujo clínico y citas', () => {
  beforeEach(() => cy.loginAsE2EOwner())

  it('crea un paciente, valida conflictos, reprograma citas y emite una factura descargable', () => {
    cy.e2eConfig().then(({ e2ePrefix }) => {
    const prefix = e2ePrefix as string
    const patientName = `${prefix} Paciente`
    const patientEmail = `${prefix}patient@example.com`

    cy.visit('/admin/patients')
    cy.intercept('POST', '**/admin/patients').as('createPatient')
    cy.contains('button', 'Nuevo paciente').click()
    cy.contains('label', 'Nombre completo').parent().find('input').type(patientName)
    cy.contains('label', 'Email').parent().find('input').type(patientEmail)
    cy.contains('button', 'Crear').click()
    cy.wait('@createPatient').its('response.statusCode').should('eq', 201)
    cy.get('input[placeholder*="Buscar"]').type(patientName)
    cy.contains(patientName).should('be.visible')

    cy.task('provisionE2ERoles')
    cy.apiCall('GET', '/clinic/staff').then(({ body: staff }) => {
      const doctor = staff.find((user: any) => user.email.endsWith('specialist@example.com'))
      expect(doctor, 'demo clinician in isolated clinic').to.exist
      cy.apiCall('GET', '/clinic/services').then(({ body: services }) => {
        const service = services.find((item: any) => item.is_active)
        expect(service, 'demo tariff').to.exist
        cy.apiCall('GET', `/admin/patients?q=${encodeURIComponent(patientEmail)}`).then(({ body: patients }) => {
          const patient = patients.find((item: any) => item.email === patientEmail)
          expect(patient, 'created patient').to.exist
          const clinicalNote = {
            chief_complaint: 'Consulta de prueba E2E',
            assessment: 'Paciente estable',
            plan: 'Seguimiento en consulta',
          }
          cy.apiCall('POST', `/doctor/patients/${patient.id}/history`, clinicalNote)
            .its('status').should('eq', 403)
          cy.apiCall('POST', `/rgpd/consent/${patient.id}`, {}).its('status').should('eq', 200)
          cy.apiCall('POST', `/doctor/patients/${patient.id}/history`, clinicalNote)
            .its('status').should('eq', 200)

          const start = new Date()
          start.setDate(start.getDate() + 2)
          start.setHours(15, 0, 0, 0)
          const movedStart = new Date(start.getTime() + 60 * 60 * 1000)
          const secondStart = new Date(start.getTime() + 2 * 60 * 60 * 1000)
          const appointment = {
            doctor_id: doctor.id,
            patient_id: patient.id,
            start: start.toISOString(),
            duration: 30,
            service_id: service.id,
            type: 'in_person',
            reason: `${prefix} primera visita`,
            remind_whatsapp: false,
          }

          cy.apiCall('POST', '/agenda/appointments', appointment).then((created) => {
            expect(created.status).to.equal(201)
            const appointmentId = created.body.id

            cy.apiCall('POST', '/agenda/appointments', appointment).then((conflict) => {
              expect([400, 409]).to.include(conflict.status)
            })
            cy.apiCall('PATCH', `/agenda/appointments/${appointmentId}`, { start: movedStart.toISOString() })
              .its('status').should('eq', 200)
            cy.apiCall('PATCH', `/agenda/appointments/${appointmentId}`, { status: 'waiting' })
              .its('status').should('eq', 200)
            cy.apiCall('PATCH', `/agenda/appointments/${appointmentId}`, { status: 'in_progress' })
              .its('status').should('eq', 200)
            cy.apiCall('PATCH', `/agenda/appointments/${appointmentId}`, { status: 'completed' })
              .its('status').should('eq', 200)

            cy.loginAsE2ERole('specialist')
            cy.apiCall('POST', '/prescriptions/', {
              patient_id: patient.id,
              consultation_id: appointmentId,
              diagnosis: 'Consulta de demostración E2E',
              items: [{
                medication_name: 'Medicación de prueba E2E',
                dosage: '1 unidad',
                frequency: 'Una vez al día',
                duration: '3 días',
                route: 'oral',
                instructions: 'No administrar; solo dato de prueba.',
              }],
            }).then((prescription) => {
              expect(prescription.status).to.equal(200)
              cy.apiCall('GET', `/prescriptions/${prescription.body.id}/pdf`).then((pdf) => {
                expect(pdf.status).to.equal(200)
                expect(pdf.headers['content-type']).to.contain('application/pdf')
              })
            })
            cy.loginAsE2EOwner()

            cy.apiCall('POST', '/agenda/appointments', { ...appointment, start: secondStart.toISOString(), reason: `${prefix} cancelación` })
              .then((second) => {
                expect(second.status).to.equal(201)
                return cy.apiCall('PATCH', `/agenda/appointments/${second.body.id}`, { status: 'cancelled' })
              }).its('status').should('eq', 200)

            cy.apiCall('POST', `/clinic/invoices/from-consultation/${appointmentId}`).then((invoices) => {
              expect(invoices.status).to.equal(201)
              expect(invoices.body).to.have.length.greaterThan(0)
              const invoiceId = invoices.body[0].id
              cy.apiCall('GET', `/clinic/invoices/${invoiceId}/pdf`).then((pdf) => {
                expect(pdf.status).to.equal(200)
                expect(pdf.headers['content-type']).to.contain('application/pdf')
              })
              cy.apiCall('POST', `/clinic/invoices/${invoiceId}/pay`, { method: 'cash' }).then((paid) => {
                expect(paid.status).to.equal(200)
                expect(paid.body.status).to.equal('paid')
              })
              cy.visit('/admin/invoices')
              cy.contains(invoices.body[0].number).should('be.visible')
            })
          })
        })
      })
    })
    })
  })
})