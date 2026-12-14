/// <reference types="cypress" />

describe('02 · Autenticación, cuentas demo y RBAC', () => {
  it('registra una clínica aislada desde el formulario público', () => {
    cy.e2eConfig().then(({ e2ePrefix, e2eEmail, e2ePassword, workstationId }) => {
      cy.visit('/signup')
      cy.window().then((win) => win.localStorage.setItem('telemed_workstation_id', workstationId))
      cy.intercept('POST', '**/public/signup').as('signup')
      cy.contains('label', 'Nombre de la clínica').parent().find('input').type(`${e2ePrefix} Clínica E2E`)
      cy.get('input[name="clinic-specialties"][value="general_medicine"]').check()
      cy.contains('label', 'Tu nombre').parent().find('input').type('QA Automation')
      cy.contains('label', 'Email').parent().find('input').type(e2eEmail)
      cy.contains('label', 'Contraseña').parent().find('input').type(e2ePassword, { log: false })
      cy.contains('button', 'Empezar gratis').click()
      cy.wait('@signup').then(({ request, response }) => {
        expect(response?.statusCode).to.eq(201)
        expect(request.body.clinic_specialties).to.deep.equal(['general_medicine'])
      })
      cy.location('pathname').should('eq', '/admin')
      cy.task('markE2EOwnerCreated')
    })
  })

  it('login, sesión cacheada y logout liberan el acceso del navegador', () => {
    cy.loginAsE2EOwner()
    cy.e2eConfig().then(({ e2eEmail, e2ePrefix }) => {
      cy.apiCall('GET', '/auth/me').then(({ status, body }) => {
        expect(status).to.equal(200)
        expect(body.email).to.equal(e2eEmail)
        expect(body.role).to.equal('owner')
        expect(body.clinic.name).to.contain(e2ePrefix)
      })
    })
    cy.intercept('POST', '**/auth/logout').as('logout')
    cy.contains('button', 'Cerrar sesión').click()
    cy.wait('@logout').its('response.statusCode').should('eq', 200)
    cy.location('pathname').should('eq', '/login')
    cy.window().then((win) => expect(win.localStorage.getItem('access_token')).to.be.null)
  })

  it('una cuenta sin privilegios no accede a APIs de plataforma y el reset no revela emails', () => {
    cy.request({ url: '/api/v1/platform/overview', failOnStatusCode: false })
      .its('status').should('eq', 401)
    cy.request({
      method: 'POST',
      url: '/api/v1/auth/reset-password',
      body: { email: `qa_e2e_${Date.now().toString(36)}_missing@example.com` },
      failOnStatusCode: false,
    }).then((response) => {
      expect(response.status).to.equal(200)
      expect(response.body.message).to.contain('If the email exists')
    })
    cy.visit('/login')
    cy.contains(/recuperar contraseña|restablecer contraseña/i).should('not.exist')
  })

  it('el propietario ve solo navegación de clínica y un rol no privilegiado recibe 403', () => {
    cy.loginAsE2EOwner()
    cy.apiCall('GET', '/platform/overview').its('status').should('eq', 403)
    cy.get('nav a[href^="/superadmin"]').should('not.exist')

    cy.visit('/admin/patients')
    cy.get('nav a[href]').then(($links) => {
      const hrefs = Array.from(new Set(Array.from($links, (link) => (link as HTMLAnchorElement).getAttribute('href') || '')))
        .filter((href) => href.startsWith('/'))
      hrefs.forEach((href) => {
        cy.request({ url: href, failOnStatusCode: false }).then((response) => {
          expect(response.status, `ruta privada ${href}`).to.be.within(200, 399)
        })
      })
    })
  })

  it('muestra los nombres de secciones del menú con suficiente legibilidad', () => {
    cy.loginAsE2EOwner()

    ;['Atención', 'Recepción'].forEach((title) => {
      cy.contains('nav button', title).should(($button) => {
        const style = window.getComputedStyle($button[0])
        expect(parseFloat(style.fontSize), `${title} font size`).to.be.at.least(12)
        expect(Number(style.fontWeight), `${title} font weight`).to.be.at.least(600)
        expect(style.color, `${title} text color`).to.equal('rgb(226, 232, 240)')
      })
    })
  })

  it('los roles de recepción y médico respetan sus permisos y se pueden editar como personal', () => {
    cy.task('provisionE2ERoles')
    cy.loginAsE2EOwner()
    cy.apiCall('GET', '/clinic/staff').then(({ status, body }) => {
      expect(status).to.equal(200)
      const reception = body.find((user: any) => user.email.endsWith('reception@example.com'))
      expect(reception).to.exist
      cy.apiCall('PATCH', `/clinic/staff/${reception.id}`, { full_name: 'Recepción E2E editada' })
        .then((updated) => expect(updated.status).to.equal(200))
    })

    cy.loginAsE2ERole('reception')
    cy.apiCall('GET', '/auth/me').then(({ status, body }) => {
      expect(status).to.equal(200)
      expect(body.role).to.equal('reception')
      expect(body.permissions).to.include('consultations.manage')
      expect(body.permissions).not.to.include('settings.manage')
    })
    cy.apiCall('GET', '/admin/patients').its('status').should('eq', 200)
    cy.apiCall('GET', '/clinic/staff').its('status').should('eq', 403)
    cy.apiCall('GET', '/platform/overview').its('status').should('eq', 403)

    cy.loginAsE2ERole('specialist')
    cy.apiCall('GET', '/auth/me').then(({ status, body }) => {
      expect(status).to.equal(200)
      expect(body.role).to.equal('specialist')
      expect(body.home).to.equal('/doctor')
      expect(body.permissions).to.include('clinical.read')
      expect(body.permissions).not.to.include('consultations.manage')
    })
    cy.apiCall('GET', '/clinic/staff').its('status').should('eq', 403)
  })
})