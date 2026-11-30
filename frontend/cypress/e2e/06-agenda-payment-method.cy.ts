/// <reference types="cypress" />

describe('06 · Método de pago en el detalle de cita', () => {
  beforeEach(() => cy.loginAsE2EOwner())

  it('keeps a selected payment method pending until saving appointment changes', () => {
    const localIso = (date: Date) => {
      const offset = -date.getTimezoneOffset()
      const sign = offset >= 0 ? '+' : '-'
      const offsetHours = String(Math.floor(Math.abs(offset) / 60)).padStart(2, '0')
      const offsetMinutes = String(Math.abs(offset) % 60).padStart(2, '0')
      return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}T${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}:00${sign}${offsetHours}:${offsetMinutes}`
    }
    const start = new Date()
    start.setHours(10, 0, 0, 0)
    const end = new Date(start.getTime() + 30 * 60 * 1000)
    const appointmentId = 94001
    const agenda = {
      specialties: ['Medicina de familia'],
      config: { start_hour: 8, end_hour: 21, slot_minutes: 30 },
      addons: { whatsapp: false, calendar: false, video: false },
      doctors: [{ id: 1, name: 'Dra. E2E', specialty: 'Medicina de familia' }],
      items: [{
        id: appointmentId,
        doctor_id: 1,
        doctor_name: 'Dra. E2E',
        patient_id: 1,
        patient_name: 'Paciente de prueba',
        patient_phone: null,
        start: localIso(start),
        end: localIso(end),
        duration: 30,
        status: 'confirmed',
        type: 'in_person',
        specialty: 'Medicina de familia',
        reason: 'Prueba de método de pago',
        price: 40,
        service_id: 1,
        payment_method: null,
        remind_whatsapp: false,
        invoiced: true,
        room_url: null,
      }],
      blocks: [],
    }
    let paymentRequests = 0

    cy.intercept('GET', /\/api\/v1\/agenda\/?\?.*/, { body: agenda }).as('loadAgenda')
    cy.intercept('POST', `**/payments/consultations/${appointmentId}/register-payment`, (request) => {
      paymentRequests += 1
      request.reply({ statusCode: 200, body: { id: 1, method: 'cash' } })
    }).as('registerPayment')

    cy.visit('/admin/agenda', {
      onBeforeLoad(window) {
        window.localStorage.setItem('cookies_ack', '1')
      },
    })
    cy.wait('@loadAgenda')
    cy.contains('button', 'Paciente de prueba').click()

    cy.contains('button', 'Guardar cambios').should('be.disabled')
    cy.contains('button', 'Efectivo').click()
    cy.then(() => expect(paymentRequests).to.equal(0))
    cy.contains('button', 'Efectivo').should('have.attr', 'aria-pressed', 'true')
    cy.contains('button', 'Guardar cambios').should('be.enabled')

    cy.contains('button', 'Guardar cambios').click()
    cy.wait('@registerPayment').its('response.statusCode').should('eq', 200)
    cy.then(() => expect(paymentRequests).to.equal(1))
  })

  it('does not offer a payment method for an appointment without a price', () => {
    const start = new Date()
    start.setHours(11, 0, 0, 0)
    const end = new Date(start.getTime() + 30 * 60 * 1000)
    const agenda = {
      specialties: ['Medicina de familia'],
      config: { start_hour: 8, end_hour: 21, slot_minutes: 30 },
      addons: { whatsapp: false, calendar: false, video: false },
      doctors: [{ id: 1, name: 'Dra. E2E', specialty: 'Medicina de familia' }],
      items: [{
        id: 94002,
        doctor_id: 1,
        doctor_name: 'Dra. E2E',
        patient_id: 2,
        patient_name: 'Cita sin precio',
        patient_phone: null,
        start: start.toISOString(),
        end: end.toISOString(),
        duration: 30,
        status: 'confirmed',
        type: 'in_person',
        specialty: 'Medicina de familia',
        reason: 'Prueba cita sin precio',
        price: null,
        service_id: null,
        payment_method: null,
        remind_whatsapp: false,
        invoiced: false,
        room_url: null,
      }],
      blocks: [],
    }

    cy.intercept('GET', /\/api\/v1\/agenda\/?\?.*/, { body: agenda }).as('loadUnpricedAgenda')
    cy.visit('/admin/agenda', {
      onBeforeLoad(window) {
        window.localStorage.setItem('cookies_ack', '1')
      },
    })
    cy.wait('@loadUnpricedAgenda')
    cy.contains('button', 'Cita sin precio').click()

    cy.contains('Para registrar un pago, la cita debe tener un importe configurado.').should('be.visible')
    cy.contains('button', 'Efectivo').should('not.exist')
  })
})