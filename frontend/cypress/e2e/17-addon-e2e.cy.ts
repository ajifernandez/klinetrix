/// <reference types="cypress" />

describe('17 · Recorridos de add-ons en navegador', () => {
  it('reserva una cita y muestra el estado pendiente cuando el correo queda en cola', () => {
    const day = new Date().toISOString().slice(0, 10)
    cy.intercept('GET', '**/consultations/public/clinic?clinic=clinic-a', {
      body: { id: 7, name: 'Clínica E2E', slug: 'clinic-a', portal: false },
    }).as('publicClinic')
    cy.intercept('GET', '**/consultations/public/doctors?clinic=clinic-a', {
      body: [{ id: 12, full_name: 'Dra. E2E', specialty: 'Medicina general' }],
    }).as('publicDoctors')
    cy.intercept('GET', '**/consultations/public/availability*', {
      body: { slots: ['10:30'] },
    }).as('availability')
    cy.intercept('POST', '**/consultations/public/book', (request) => {
      expect(request.body).to.include({ doctor_id: 12, clinic_id: 7, duration_minutes: 30, accept_privacy: true })
      expect(request.body.patient).to.include({
        full_name: 'Paciente E2E',
        email: 'paciente@example.test',
        phone: '612345678',
        phone_secondary: '+34612345679',
      })
      request.reply({ body: {
        consultation: { id: 91, status: 'pending', consultation_type: 'in_person' },
        waiting_room_url: null,
        verification_required: true,
        patient_email_sent: false,
        verification_notification_status: 'queued',
      } })
    }).as('createBooking')

    cy.visit('/booking?clinic=clinic-a', { onBeforeLoad: (win) => win.localStorage.clear() })
    cy.wait('@publicClinic')
    cy.wait('@publicDoctors')
    cy.contains('a', 'Mi portal').should('not.exist')
    cy.contains('button', 'Dra. E2E').click()
    cy.contains('label', 'Día').parent().find('input[type="date"]').type(day)
    cy.wait('@availability')
    cy.contains('button', '10:30').click()
    cy.contains('button', 'Continuar').click()
    cy.contains('label', 'Nombre y apellidos').parent().find('input').type('Paciente E2E')
    cy.contains('label', 'Email').parent().find('input').type('paciente@example.test')
    cy.contains('label', 'Teléfono principal').parent().find('input').type('612345678')
    cy.contains('label', 'Teléfono secundario').parent().find('input').type('+34612345679')
    cy.contains('label', 'Acepto el tratamiento').find('input[type="checkbox"]').check()
    cy.contains('button', 'Confirmar reserva').click()
    cy.wait('@createBooking')
    cy.contains('Casi listo: confirma tu cita').should('be.visible')
    cy.contains('pulsa el botón del mensaje en los próximos 30 minutos').should('be.visible')
  })

  it('confirma una reserva por POST sin ofrecer la sala de espera retirada', () => {
    cy.intercept('POST', '**/consultations/public/confirm', {
      body: { status: 'confirmed', waiting_room_url: null },
    }).as('confirmBooking')

    cy.visit('/booking/confirm?id=91&t=valid-token&clinic=clinic-a', { onBeforeLoad: (win) => win.localStorage.clear() })
    cy.wait('@confirmBooking').its('request.body').should('deep.equal', { id: 91, t: 'valid-token' })
    cy.contains('¡Cita confirmada!').should('be.visible')
    cy.contains('a', 'Ir a la sala de espera').should('not.exist')
  })

  it('conserva la clínica al volver a reservar desde un enlace caducado', () => {
    cy.intercept('POST', '**/consultations/public/confirm', { statusCode: 410, body: { detail: 'expired' } })

    cy.visit('/booking/confirm?id=91&t=expired-token&clinic=clinic-a', { onBeforeLoad: (win) => win.localStorage.clear() })
    cy.contains('La reserva ha caducado').should('be.visible')
    cy.contains('a', 'Reservar de nuevo').should('have.attr', 'href', '/booking?clinic=clinic-a')
  })

  it('solicita un enlace del portal, lo canjea y consulta los datos autorizados', () => {
    cy.intercept({ method: 'POST', pathname: '/api/v1/portal/login-link' }, {
      body: { detail: 'Si el email está registrado, recibirás un enlace de acceso.' },
    }).as('requestPortalLink')
    cy.intercept({ method: 'POST', pathname: '/api/v1/portal/verify' }, {
      body: { access_token: 'patient-portal-session', token_type: 'bearer' },
    }).as('verifyPortalLink')
    cy.intercept({ method: 'GET', pathname: '/api/v1/portal/me' }, {
      body: { full_name: 'Paciente E2E', email: 'paciente@example.test', clinics: [{ id: 1, name: 'Clínica E2E A' }, { id: 2, name: 'Clínica E2E B' }] },
    }).as('portalMe')
    cy.intercept({ method: 'GET', pathname: '/api/v1/portal/appointments' }, {
      body: [
        { id: 91, start: '2026-12-20T10:30:00', doctor: 'Dra. E2E', specialty: 'Medicina general', status: 'confirmed', can_cancel: true, clinic: { id: 1, name: 'Clínica E2E A' } },
        { id: 92, start: '2026-12-21T10:30:00', doctor: 'Dr. E2E', specialty: 'Medicina general', status: 'confirmed', can_cancel: false, clinic: { id: 2, name: 'Clínica E2E B' } },
      ],
    }).as('portalAppointments')
    cy.intercept({ method: 'GET', pathname: '/api/v1/portal/documents' }, {
      body: [{ id: 3, number: 'DOC-3', title: 'Informe clínico', created_at: '2026-12-12T10:00:00', clinic: { id: 1, name: 'Clínica E2E A' } }],
    }).as('portalDocuments')
    cy.intercept({ method: 'GET', pathname: '/api/v1/portal/invoices' }, {
      body: [{ id: 4, number: 'F-4', date: '2026-12-12', total: 40, status: 'issued', clinic: { id: 2, name: 'Clínica E2E B' } }],
    }).as('portalInvoices')

    cy.visit('/portal', { onBeforeLoad: (win) => win.localStorage.clear() })
    cy.window().then((win) => cy.spy(win, 'fetch').as('portalFetch'))
    cy.get('input[type="email"]').should('be.enabled').type('paciente@example.com')
    cy.get('input[type="email"]').should(($input) => expect(($input[0] as HTMLInputElement).checkValidity()).to.equal(true))
    cy.contains('button', 'Enviarme el enlace').should('be.enabled').and('have.attr', 'type', 'submit')
    cy.contains('button', 'Enviarme el enlace').click()
    cy.get('@portalFetch').should('have.been.called')
    cy.get('@portalFetch').its('firstCall.args.0').should('include', '/portal/login-link')
    cy.wait('@requestPortalLink').its('request.body').should('deep.equal', { email: 'paciente@example.com' })
    cy.contains('Si tu email está registrado en alguna clínica').should('be.visible')

    cy.visit('/portal/verify?token=one-time-link', { onBeforeLoad: (win) => win.localStorage.clear() })
    cy.wait('@verifyPortalLink').its('request.body').should('deep.equal', { token: 'one-time-link' })
    cy.location('pathname').should('eq', '/portal/home')
    cy.wait('@portalMe')
    cy.wait('@portalAppointments')
    cy.contains('Dra. E2E').should('be.visible')
    cy.contains('Clínica E2E A').should('be.visible')
    cy.contains('Clínica E2E B').should('be.visible')
    cy.contains('button', 'documentos').click()
    cy.wait('@portalDocuments')
    cy.contains('Informe clínico').should('be.visible')
    cy.contains('button', 'facturas').click()
    cy.wait('@portalInvoices')
    cy.contains('F-4').should('be.visible')
  })

  it('configura WhatsApp y solicita un mensaje de prueba al número controlado por la clínica', () => {
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 7,
        email: 'owner@example.test',
        role: 'owner',
        is_superuser: false,
        is_medical_professional: false,
        permissions: ['settings.manage', 'consultations.manage'],
        addons: ['whatsapp_reminders'],
        home: '/admin',
        billing: null,
        clinic: { id: 7, name: 'Clínica E2E', status: 'active', enabled_modules: ['whatsapp_reminders'] },
        membership_id: 1,
        memberships: [],
      },
    }).as('session')
    cy.intercept('POST', '**/auth/workstations/heartbeat', { body: { ok: true } })
    cy.intercept('GET', '**/addons/whatsapp', {
      body: { template: 'Hola {nombre}', placeholders: ['{nombre}'], messages_this_month: 0, included_messages: 300, extra_message_price: 0.06 },
    }).as('whatsappConfig')
    cy.intercept('GET', '**/addons/whatsapp/status', {
      body: { state: 'connected', qr: null, qrExpiresAt: null, qrExpired: false, sender_name: 'Clínica E2E', sender_phone_masked: '***1234' },
    }).as('whatsappStatus')
    cy.intercept('GET', '**/addons/whatsapp/bulk/preview*', {
      body: { recipients: [], doctors: [], specialties: [], template: 'Hola {nombre}', when: 'mañana' },
    })
    cy.intercept('GET', '**/addons/whatsapp/bulk/history', { body: [] })
    cy.intercept('GET', '**/addons/whatsapp/jobs*', { body: { counts: { queued: 0, processing: 0, sent: 0, failed: 0 }, jobs: [] } })
    cy.intercept('PUT', '**/addons/whatsapp', (request) => {
      expect(request.body).to.deep.equal({ template: 'Recordatorio de prueba E2E.' })
      request.reply({ body: { detail: 'saved' } })
    }).as('saveWhatsapp')
    cy.intercept('POST', '**/addons/whatsapp/test', (request) => {
      expect(request.body).to.deep.equal({ phone: '612345678' })
      request.reply({ body: { sent: false, queued: true } })
    }).as('sendWhatsappTest')

    cy.visit('/admin/whatsapp', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'whatsapp-owner-token')
        win.localStorage.setItem('telemed_workstation_id', 'whatsapp-e2e-workstation-001')
      },
    })
    cy.wait('@session')
    cy.wait('@whatsappConfig')
    cy.wait('@whatsappStatus')
    cy.contains('WhatsApp está conectado').should('be.visible')
    cy.contains('label', 'Contenido').parent().find('textarea').clear().type('Recordatorio de prueba E2E.')
    cy.contains('button', 'Guardar plantilla').click()
    cy.wait('@saveWhatsapp')
    cy.get('input[placeholder="612345678"]').type('612345678')
    cy.contains('button', 'Probar').click()
    cy.wait('@sendWhatsappTest')
    cy.contains('Mensaje de prueba en cola.').should('be.visible')
  })

  it('descarga FHIR desde la ficha administrativa y usa la ruta del addon', () => {
    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 14,
        email: 'owner@example.test',
        role: 'owner',
        is_superuser: false,
        is_medical_professional: false,
        permissions: ['clinical.read', 'patients.read', 'consultations.manage'],
        addons: ['fhir_export'],
        home: '/admin',
        billing: null,
        clinic: { id: 7, name: 'Clínica E2E', status: 'active' },
        membership_id: 1,
        memberships: [],
      },
    }).as('fhirSession')
    cy.intercept('GET', '**/api/v1/admin/patients/14', {
      body: { id: 14, full_name: 'Paciente FHIR E2E', email: 'paciente@example.test', phone: '', tax_id: '', address: '' },
    }).as('patient')
    cy.intercept('GET', '**/api/v1/admin/consultations?patient_id=14', { body: [] })
    cy.intercept('GET', '**/api/v1/rgpd/consent/14', { body: [] })
    cy.intercept('GET', '**/api/v1/fhir-export/export/14/fhir', {
      body: { resourceType: 'Bundle', type: 'collection', entry: [{ resource: { resourceType: 'Patient', id: 'patient-14' } }] },
    }).as('fhirExport')

    cy.visit('/admin/patients/14', {
      onBeforeLoad(win) {
        win.localStorage.setItem('access_token', 'fhir-owner-token')
        win.localStorage.setItem('telemed_workstation_id', 'fhir-e2e-workstation-001')
        win.sessionStorage.clear()
      },
    })
    cy.wait('@fhirSession').its('response.body.addons').should('include', 'fhir_export')
    cy.wait('@patient')
    cy.contains('Protección de datos (RGPD)').should('be.visible')
    cy.contains('button', 'Exportar FHIR').click()
    cy.wait('@fhirExport').then(({ request, response }) => {
      expect(request.headers.authorization).to.equal('Bearer fhir-owner-token')
      expect(response?.body.resourceType).to.equal('Bundle')
    })
  })
})