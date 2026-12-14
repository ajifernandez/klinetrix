describe('13 · Catálogo comercial de add-ons', () => {
  it('presenta precios actuales, suma el pack sin descuento y aclara las limitaciones', () => {
    cy.intercept('GET', '**/api/v1/addons/catalog', {
      body: [
        { code: 'online_booking', name: 'Reserva online', description: 'Reservas públicas', monthly_price: 19, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
        { code: 'patient_portal', name: 'Portal del paciente', description: 'Acceso del paciente', monthly_price: 39, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
        { code: 'whatsapp_reminders', name: 'Recordatorios por WhatsApp', description: 'Recordatorios', monthly_price: 29, pricing_model: 'metered', included_units: 300, unit_price: 0.06, unit_label: 'mensajes' },
        { code: 'fhir_export', name: 'Exportación FHIR R4', description: 'Exportación unidireccional de datos clínicos', monthly_price: 49, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
      ],
    }).as('addonCatalog')

    cy.visit('/')
    cy.wait('@addonCatalog')
    cy.get('main').should('have.length', 1)
    cy.get('#main-content').should('exist')
    cy.contains('Reserva online').should('be.visible')
    cy.contains('Portal del paciente').should('be.visible')
    cy.contains('Recordatorios por WhatsApp').should('be.visible')
    cy.contains('Exportación FHIR R4').should('be.visible')
    cy.contains('Pack Autoservicio del paciente').should('be.visible')
    cy.contains('Reserva online + portal del paciente, en una cuota total de').should('contain', '58,00')
    cy.contains('Los complementos publicados se incluyen durante los 14 días de prueba').should('be.visible')
    cy.contains('Las funciones no disponibles en la beta requieren implementación antes de su uso clínico.').should('be.visible')
    cy.contains('29,00').should('exist')
    cy.contains('0,06').should('exist')
    cy.contains('19,00').should('exist')
    cy.contains('39,00').should('exist')
    cy.contains('49,00').should('exist')
    cy.contains('automatización de WhatsApp Web, no con la API oficial de Meta').should('exist')
    cy.contains('No es una migración universal de historias clínicas ni de archivos').should('exist')
  })
})