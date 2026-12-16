import { defineConfig } from 'cypress'

export default defineConfig({
  video: false,
  screenshotOnRunFailure: false,
  trashAssetsBeforeRuns: false,
  screenshotsFolder: '../docs/dossier-cliente/capturas',
  expose: {
    dossierScreen: process.env.CYPRESS_DOSSIER_SCREEN,
    dossierSector: process.env.CYPRESS_DOSSIER_SECTOR,
  },
  viewportWidth: 1440,
  viewportHeight: 960,
  e2e: {
    baseUrl: process.env.CYPRESS_BASE_URL || 'http://127.0.0.1:3100',
    specPattern: ['cypress/e2e/18-client-dossier.cy.ts'],
    supportFile: false,
    setupNodeEvents(on) {
      on('before:browser:launch', (browser, launchOptions) => {
        if (browser.name === 'electron') {
          launchOptions.preferences.width = 1440
          launchOptions.preferences.height = 960
        }
        return launchOptions
      })
    },
  },
})