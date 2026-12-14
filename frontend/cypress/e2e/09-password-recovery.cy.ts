/// <reference types="cypress" />

export {}

// Self-contained: the API is stubbed with cy.intercept.
const visit = (url: string) => {
  cy.visit(url, { onBeforeLoad: (w) => w.localStorage.clear() })
  cy.get('[aria-label="Aviso de cookies"]').should('be.visible')
}

describe('09 · Recuperar contraseña', () => {
  it('el login enlaza a "¿Has olvidado tu contraseña?"', () => {
    visit('/login')
    cy.contains('a', '¿Has olvidado tu contraseña?').should('have.attr', 'href', '/forgot-password')
  })

  it('solicitar el enlace muestra siempre el mismo mensaje y envía el email', () => {
    cy.intercept('POST', '**/auth/reset-password', { body: { message: 'ok' } }).as('req')
    visit('/forgot-password')
    cy.get('input[type=email]').type('ana@clinica.es')
    cy.contains('button', 'Enviar enlace').click()
    cy.wait('@req').its('request.body').should('deep.equal', { email: 'ana@clinica.es' })
    cy.contains('Si existe una cuenta con ese email').should('be.visible')
  })

  it('reset-password sin token avisa y ofrece pedir otro', () => {
    visit('/reset-password')
    cy.contains('Falta el enlace de recuperación').should('be.visible')
    cy.contains('a', 'Recuperar contraseña').should('have.attr', 'href', '/forgot-password')
  })

  it('valida longitud y coincidencia antes de llamar a la API', () => {
    cy.intercept('POST', '**/auth/reset-password-confirm', cy.spy().as('api'))
    visit('/reset-password?token=abc')
    cy.get('input[type=password]').eq(0).type('corta')
    cy.get('input[type=password]').eq(1).type('corta')
    cy.contains('button', 'Guardar contraseña').click()
    cy.contains('al menos 8 caracteres').should('be.visible')
    cy.get('input[type=password]').eq(0).clear().type('unaclavelarga1')
    cy.get('input[type=password]').eq(1).clear().type('otraclavelarga2')
    cy.contains('button', 'Guardar contraseña').click()
    cy.contains('no coinciden').should('be.visible')
    cy.get('@api').should('not.have.been.called')
  })

  it('con token válido guarda la contraseña y lleva al login', () => {
    cy.intercept('POST', '**/auth/reset-password-confirm', { body: { message: 'ok' } }).as('confirm')
    visit('/reset-password?token=abc')
    cy.get('input[type=password]').eq(0).type('unaclavelarga1')
    cy.get('input[type=password]').eq(1).type('unaclavelarga1')
    cy.contains('button', 'Guardar contraseña').click()
    cy.wait('@confirm').its('request.body').should('deep.equal', { token: 'abc', new_password: 'unaclavelarga1' })
    cy.contains('Contraseña actualizada').should('be.visible')
    cy.contains('a', 'Ir a iniciar sesión').should('have.attr', 'href', '/login')
  })

  it('token caducado o inválido muestra un mensaje claro', () => {
    cy.intercept('POST', '**/auth/reset-password-confirm', { statusCode: 400, body: { detail: 'Reset token expired' } })
    visit('/reset-password?token=old')
    cy.get('input[type=password]').eq(0).type('unaclavelarga1')
    cy.get('input[type=password]').eq(1).type('unaclavelarga1')
    cy.contains('button', 'Guardar contraseña').click()
    cy.contains('El enlace ha caducado').should('be.visible')
  })
})
