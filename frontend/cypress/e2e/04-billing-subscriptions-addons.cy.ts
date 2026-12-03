/// <reference types="cypress" />

describe('04 · Suscripciones, planes, add-ons y facturación', () => {
  beforeEach(() => cy.loginAsE2EOwner())

  it('muestra el plan del trial y sus datos de uso en la interfaz', () => {
    cy.visit('/admin/subscription')
    cy.contains('Facturación y tarjeta').should('be.visible')
    cy.apiCall('GET', '/auth/me').then(({ body }) => {
      expect(body.billing.status).to.equal('trial')
      expect(body.billing.trial_ends_at).to.be.a('string')
      expect(body.addons).not.to.include('video_consultation')
    })
    cy.apiCall('GET', '/clinic/subscription').then(({ status, body }) => {
      expect(status).to.equal(200)
      expect(body.estimate.addons_charges).to.equal(0)
      const released = body.addons.filter((addon: any) => addon.trial_included)
      expect(released.length).to.be.greaterThan(0)
      const video = body.addons.find((addon: any) => addon.code === 'video_consultation')
      expect(video.released).to.equal(false)
      expect(video.trial_included).to.equal(false)
    })
    cy.apiCall('GET', '/clinic/plans').then(({ status, body }) => {
      expect(status).to.equal(200)
      expect(body.length).to.be.greaterThan(1)
      expect(body.some((plan: any) => plan.current)).to.equal(true)
    })
  })

  it('permite upgrade y downgrade con datos fiscales, tarjeta de prueba y prorrateo', function () {
    cy.e2eConfig().then(({ e2ePrefix }) => {
    const prefix = e2ePrefix as string
    cy.apiCall('PATCH', '/clinic/settings', {
      legal_name: `${prefix} E2E SL`,
      tax_id: `E2E-${prefix.replace(/\W/g, '')}`,
      address: 'Dirección ficticia para Cypress',
    }).its('status').should('eq', 200)

    cy.apiCall('GET', '/clinic/billing/info').then(({ body: info }) => {
      if (info.gateway_live) {
        cy.log('Se omite el cambio de plan: Cypress requiere FakeGateway para no contactar Stripe.')
        return
      }
      cy.apiCall('POST', '/clinic/billing/card/demo-setup').then((card) => {
        expect(card.status).to.equal(200)
        expect(card.body.card.last4).to.equal('4242')
      })

      cy.apiCall('GET', '/clinic/plans').then(({ body: plans }) => {
        const current = plans.find((plan: any) => plan.current)
        const ordered = [...plans].sort((a: any, b: any) => a.monthly_price - b.monthly_price)
        const upgrade = ordered.find((plan: any) => plan.monthly_price > current.monthly_price)
        expect(upgrade, 'an available higher-priced plan').to.exist
        const downgrade = ordered.find((plan: any) => plan.monthly_price < upgrade.monthly_price)
        expect(downgrade, 'an available lower-priced plan').to.exist

        cy.apiCall('GET', `/clinic/billing/prorate?plan_id=${upgrade.id}`).then((preview) => {
          expect(preview.status).to.equal(200)
          expect(preview.body.prorate).to.be.a('number')
        })
        cy.apiCall('POST', '/clinic/billing/plan', { plan_id: upgrade.id }).then((changed) => {
          expect(changed.status).to.equal(200)
        })
        cy.apiCall('GET', '/clinic/plans').then(({ body: upgradedPlans }) => {
          expect(upgradedPlans.find((plan: any) => plan.current).id).to.equal(upgrade.id)
        })
        cy.apiCall('GET', `/clinic/billing/prorate?plan_id=${downgrade.id}`).then((preview) => {
          expect(preview.status).to.equal(200)
          expect(preview.body.prorate).to.be.a('number')
        })
        cy.apiCall('POST', '/clinic/billing/plan', { plan_id: downgrade.id }).then((changed) => {
          expect(changed.status).to.equal(200)
        })
        cy.apiCall('GET', '/clinic/plans').then(({ body: downgradedPlans }) => {
          expect(downgradedPlans.find((plan: any) => plan.current).id).to.equal(downgrade.id)
        })
        cy.apiCall('GET', '/clinic/billing/invoices').then(({ status, body: invoices }) => {
          expect(status).to.equal(200)
          const invoice = invoices.find((item: any) => item.kind !== 'credit_note')
          expect(invoice, 'an issued SaaS invoice').to.exist

          cy.apiCall('GET', `/clinic/billing/invoices/${invoice.id}/pdf`).then((pdf) => {
            expect(pdf.status).to.equal(200)
            expect(pdf.headers['content-type']).to.contain('application/pdf')
            expect(pdf.headers['content-disposition']).to.contain(`${invoice.name}.pdf`)
            expect(pdf.body).to.not.be.empty
          })

          cy.visit('/admin/subscription')
          cy.contains('h2', 'Facturas de Telemed').should('be.visible')
          cy.contains('tr', invoice.name).within(() => {
            cy.contains('button', 'PDF').should('be.visible')
          })
        })
      })
    })
    })
  })
})