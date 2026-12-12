import { defineConfig } from 'cypress'

// Self-contained specs (cy.intercept only): no Docker stack, no tenant, no cleanup tasks.
// Usage: next dev -p 3100 & npx cypress run --config-file cypress.mock.config.ts
export default defineConfig({
  video: false,
  screenshotOnRunFailure: false,
  screenshotsFolder: '../docs/dossier-cliente/capturas',
  viewportWidth: 1440,
  viewportHeight: 960,
  e2e: {
    baseUrl: process.env.CYPRESS_BASE_URL || 'http://127.0.0.1:3100',
    specPattern: ['cypress/e2e/09-*.cy.ts', 'cypress/e2e/10-*.cy.ts', 'cypress/e2e/13-addon-catalog.cy.ts', 'cypress/e2e/14-*.cy.ts', 'cypress/e2e/15-*.cy.ts', 'cypress/e2e/16-*.cy.ts', 'cypress/e2e/17-addon-e2e.cy.ts', 'cypress/e2e/18-client-dossier.cy.ts'],
    supportFile: false,
  },
})
