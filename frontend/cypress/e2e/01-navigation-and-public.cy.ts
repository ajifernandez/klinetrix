/// <reference types="cypress" />

const publicRoutes = ['/', '/contact', '/login', '/signup', '/status', '/privacidad', '/terminos']

describe('01 · Navegación y páginas públicas', () => {
  it('carga las páginas públicas sin errores JS ni respuestas HTTP fallidas', () => {
    const failedRoutes: string[] = []
    publicRoutes.forEach((route) => {
      cy.watchBrowserErrors()
      cy.request({ url: route, failOnStatusCode: false }).then((response) => {
        if (response.status < 200 || response.status >= 400) failedRoutes.push(`${route}: HTTP ${response.status}`)
      })
      cy.visit(route, { failOnStatusCode: false })
      cy.get('body').should('be.visible')
      if (route === '/status') {
        cy.get('body').invoke('text').then((text) => {
          if (text.includes('No se pudo cargar el estado de los servicios')) {
            failedRoutes.push('/status: no se pudo cargar la API de monitorización')
          }
        })
        cy.request({ url: '/api/v1/monitoring/status', failOnStatusCode: false }).then((response) => {
          if (response.status < 200 || response.status >= 400) failedRoutes.push(`/api/v1/monitoring/status: HTTP ${response.status}`)
        })
      }
      cy.get('@browserErrors').should((errors) => expect(errors).to.have.length(0))
    })
    cy.then(() => expect(failedRoutes, 'failed public routes').to.deep.equal([]))
  })

  it('la landing no contiene enlaces vacíos, # sin destino ni imágenes rotas', () => {
    cy.watchBrowserErrors()
    cy.visit('/')
    cy.get('a[href]').each(($link) => {
      const href = $link.attr('href')
      expect(href, `enlace: ${$link.text().trim()}`).to.be.a('string').and.not.be.empty
      expect(href, `enlace sin destino: ${$link.text().trim()}`).not.to.equal('#')
      if (href?.startsWith('#')) {
        cy.get(href).should('exist')
      }
    })
    cy.get('body').then(($body) => {
      const images = $body.find('img')
      images.each((_index, element) => {
        const image = element as unknown as HTMLImageElement
        expect(image.complete && image.naturalWidth > 0, `imagen: ${image.src}`).to.equal(true)
      })
    })
    cy.get('@browserErrors').should((errors) => expect(errors).to.have.length(0))
  })

  it('presenta los perfiles disponibles desde el catálogo y preselecciona la solución elegida', () => {
    cy.intercept('GET', '**/public/clinic-profiles').as('clinicProfiles')
    cy.visit('/')
    cy.wait('@clinicProfiles').its('response.statusCode').should('eq', 200)
    cy.contains('button', 'Diagnóstico').click()
    cy.contains('Disponible').should('be.visible')
    cy.contains('a', 'Explorar esta solución')
      .should('have.attr', 'href', '/signup?clinic_type=ambulatory_diagnostics&clinic_specialties=ambulatory_diagnostics')
  })

  it('todos los enlaces internos de la landing responden sin 404 ni 5xx', () => {
    cy.visit('/')
    cy.get('a[href]').then(($links) => {
      const origin = new URL(Cypress.config('baseUrl') || window.location.origin).origin
      const internal = Array.from(new Set(Array.from($links, (link) => (link as HTMLAnchorElement).href)))
        .filter((href) => new URL(href).origin === origin && !new URL(href).hash)
      const failures: string[] = []

      internal.forEach((href) => {
        const url = new URL(href)
        cy.request({ url: `${url.pathname}${url.search}`, failOnStatusCode: false }).then((response) => {
          if (response.status < 200 || response.status >= 400) failures.push(`${url.pathname}: HTTP ${response.status}`)
        })
      })
      cy.then(() => expect(failures, 'failed internal links').to.deep.equal([]))
    })
  })
})