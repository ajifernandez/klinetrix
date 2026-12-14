describe('14 · Personalización de la ficha clínica', () => {
  it('guarda el orden, la visibilidad y la anchura sin permitir ocultar campos protegidos', () => {
    let savedPreferences: any = null

    cy.intercept('GET', '**/auth/me*', {
      body: {
        id: 8,
        email: 'doctor@example.test',
        full_name: 'Doctora Demo',
        role: 'specialist',
        is_superuser: false,
        is_medical_professional: true,
        permissions: ['clinical.read', 'clinical.write', 'templates.manage', 'consultations.own'],
        addons: [],
        home: '/doctor',
        billing: null,
        clinic: { id: 3, name: 'Clínica Demo', status: 'active', enabled_modules: ['clinical_notes'] },
        membership_id: 12,
        memberships: [],
      },
    }).as('authMe')
    cy.intercept('POST', '**/auth/workstations/heartbeat*', { body: { ok: true } })
    cy.intercept('GET', '**/doctor/patients', {
      body: [{ id: 123, full_name: 'Paciente Ficticio', email: 'patient@example.test', created_at: '2026-01-01T10:00:00Z' }],
    }).as('patientList')
    cy.intercept('GET', '**/doctor/patients/123/history*', { body: [] }).as('patientHistory')
    cy.intercept('GET', '**/templates*', { body: [] })
    cy.intercept('GET', '**/templates/view-preferences*', (request) => {
      const preferences = savedPreferences
      request.alias = preferences ? 'savedLayoutPreferences' : 'initialLayoutPreferences'
      request.reply({ body: { preferences } })
    })
    cy.intercept('PUT', '**/templates/view-preferences*', (request) => {
      savedPreferences = request.body
      request.reply({ body: { preferences: savedPreferences } })
    }).as('saveLayoutPreferences')
    cy.intercept('DELETE', '**/templates/view-preferences*', { body: { preferences: null } })

    cy.visit('/doctor/patients/123', {
      onBeforeLoad(window) {
        window.localStorage.setItem('access_token', 'layout-test-token')
        window.localStorage.setItem('doctor_token', 'layout-test-token')
      },
    })
    cy.window().should((window) => {
      expect(window.localStorage.getItem('access_token')).to.equal('layout-test-token')
    })
    cy.location('pathname').should('eq', '/doctor/patients/123')
    cy.wait('@authMe')
    cy.wait(['@patientList', '@patientHistory', '@initialLayoutPreferences'])
    cy.contains('button', 'Personalizar vista').click()

    cy.get('[data-testid="layout-item-stats"]')
      .find('button[aria-label="Subir Estadísticas"]')
      .click()
    cy.get('[data-testid="layout-item-stats"]')
      .find('button[aria-label="Subir Estadísticas"]')
      .click()
    cy.get('[data-testid="layout-item-stats"]')
      .find('select[aria-label="Anchura Estadísticas"]')
      .select('full')

    cy.contains('[role="tab"]', 'Notas clínicas').click()
    cy.get('[data-testid="layout-item-allergies"]')
      .find('[role="switch"][aria-label="Mostrar Alergias"]')
      .should('be.disabled')
      .and('have.attr', 'aria-checked', 'true')
    cy.get('[data-testid="layout-item-background"]')
      .find('[role="switch"][aria-label="Mostrar Antecedentes"]')
      .click()
    cy.get('[data-testid="layout-item-background"]')
      .find('[role="switch"][aria-label="Mostrar Antecedentes"]')
      .should('have.attr', 'aria-checked', 'false')

    cy.contains('button', 'Guardar disposición').click()
    cy.wait('@saveLayoutPreferences').then(({ request }) => {
      expect(request.body.summary_sections.map((item: any) => item.key)).to.deep.equal([
        'stats', 'antecedentes', 'medications',
      ])
      expect(request.body.summary_sections[0].width).to.equal('full')
      expect(request.body.note_fields.find((item: any) => item.key === 'background').visible).to.equal(false)
      expect(request.body.note_fields.find((item: any) => item.key === 'allergies')).to.include({ visible: true, width: 'full' })
    })

    cy.reload()
    cy.wait('@patientList')
    cy.wait('@patientHistory')
    cy.wait('@savedLayoutPreferences').then(({ response }) => {
      expect(response?.body.preferences.summary_sections.map((item: any) => item.key)).to.deep.equal([
        'stats', 'antecedentes', 'medications',
      ])
    })
    cy.get('[data-testid^="summary-section-"]').should(($sections) => {
      expect([...$sections].map((section) => section.getAttribute('data-testid'))).to.deep.equal([
        'summary-section-stats', 'summary-section-antecedentes', 'summary-section-medications',
      ])
    })
    cy.get('[data-testid="summary-section-stats"]').should('have.css', 'grid-column', '1 / -1')
    cy.get('[data-testid="patient-detail-tabs"]').click()
    cy.contains('button', 'Nueva nota').click()
    cy.get('[data-testid="clinical-field-background"]').should('not.exist')
    cy.get('[data-testid="clinical-field-allergies"]').should('be.visible').and('have.attr', 'data-layout', 'full')
  })
})