import { defineConfig } from 'cypress'

export default defineConfig({
  video: false,
  screenshotOnRunFailure: false,
  screenshotsFolder: '../docs/dossier-cliente/capturas',
  e2e: {
    baseUrl: process.env.CYPRESS_BASE_URL || 'http://127.0.0.1:3100',
    specPattern: ['cypress/e2e/18-client-dossier.cy.ts'],
    supportFile: false,
  },
})