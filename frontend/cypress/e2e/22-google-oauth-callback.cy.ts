/// <reference types="cypress" />

describe('Google OAuth callback security', () => {
  it('does not exchange a callback ticket unless the browser state matches', () => {
    let exchangeCalled = false
    cy.intercept('POST', '**/auth/google/exchange', (request) => {
      exchangeCalled = true
      request.reply({ body: { access_token: 'must-not-be-used' } })
    }).as('staffExchange')

    cy.visit('/oauth/callback?flow=staff_login&ticket=external-ticket&state=attacker-state', {
      onBeforeLoad(win) {
        win.localStorage.setItem('cookies_ack', '1')
        win.sessionStorage.setItem('google_oauth_state', 'expected-state')
      },
    })

    cy.contains('El enlace de acceso no es válido o ha caducado.').should('be.visible')
    cy.then(() => expect(exchangeCalled).to.equal(false))
    cy.window().then((win) => expect(win.localStorage.getItem('access_token')).to.be.null)
  })
})