/// <reference types="cypress" />

describe('08 · Preferencia de tema', () => {
  it('usa tema claro por defecto aunque el sistema prefiera oscuro', () => {
    cy.visit('/login', {
      onBeforeLoad(win) {
        win.localStorage.removeItem('telemed-theme')
        Object.defineProperty(win, 'matchMedia', {
          configurable: true,
          value: () => ({ matches: true }),
        })
      },
    })

    cy.window().should((win) => {
      expect(win.localStorage.getItem('telemed-theme')).to.equal('light')
    })
    cy.get('html').should('not.have.class', 'dark')
  })

  it('conserva el tema oscuro cuando el usuario lo eligió', () => {
    cy.visit('/login', {
      onBeforeLoad(win) {
        win.localStorage.setItem('telemed-theme', 'dark')
      },
    })

    cy.window().should((win) => {
      expect(win.localStorage.getItem('telemed-theme')).to.equal('dark')
    })
    cy.get('html').should('have.class', 'dark')
  })
})