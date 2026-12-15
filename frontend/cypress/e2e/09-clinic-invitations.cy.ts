/// <reference types="cypress" />

const pendingInvite = {
  id: 41,
  email: 'doctor@example.test',
  role: 'specialist',
  expires_at: '2026-12-07T10:00:00',
}

const inviteUrl = 'https://klinetrix.example.test/invitations/accept?token=single-use-test-token'

const enterAsOwner = (writeText: (text: string) => Promise<void>) => {
  cy.intercept('GET', '**/auth/me*', {
    body: {
      id: 1,
      email: 'owner@example.test',
      full_name: 'Clinic Owner',
      role: 'owner',
      is_superuser: false,
      is_medical_professional: false,
      permissions: ['staff.manage'],
      addons: [],
      home: '/admin',
      billing: null,
      clinic: { id: 5, name: 'Demo Clinic' },
      membership_id: 51,
      memberships: [],
    },
  })
  cy.intercept('GET', '**/clinic/staff', { body: [] })
  cy.intercept('GET', '**/clinic/memberships', {
    body: { members: [], invitations: [pendingInvite] },
  })
  cy.intercept('POST', '**/auth/workstations/heartbeat*', { statusCode: 200, body: {} })
  cy.visit('/admin/personal', {
    onBeforeLoad: (window) => {
      window.localStorage.setItem('access_token', 'mock-owner-token')
      window.localStorage.setItem('refresh_token', 'mock-owner-refresh-token')
      window.localStorage.setItem('telemed_workstation_id', 'mock-owner-workstation-0001')
      window.localStorage.setItem('cookies_ack', '1')
      Object.defineProperty(window.navigator, 'clipboard', {
        configurable: true,
        value: { writeText },
      })
    },
  })
  cy.location('pathname').should('eq', '/admin/personal')
  cy.get('body').invoke('text').should('include', 'Equipo')
}

describe('09 · Invitaciones de clínica', () => {
  it('muestra el enlace aunque falle el correo y permite copiarlo', () => {
    const writeText = cy.stub().resolves()
    cy.intercept('POST', '**/clinic/memberships/invitations/41/resend', {
      body: { id: 41, email: pendingInvite.email, email_sent: false, invite_url: inviteUrl },
    }).as('resendInvitation')
    enterAsOwner(writeText)

    cy.contains('button', 'Reenviar').click()
    cy.wait('@resendInvitation')
    cy.contains(`No se pudo enviar el correo a ${pendingInvite.email}`).should('be.visible')
    cy.get('input[aria-label="Enlace de invitación"]').should('have.value', inviteUrl)
    cy.contains('button', 'Copiar enlace').last().click()

    cy.wrap(writeText).should('have.been.calledWith', inviteUrl)
    cy.contains('Copiado').should('be.visible')
  })

  it('genera un enlace nuevo desde una invitación pendiente sin enviarlo por email', () => {
    const writeText = cy.stub().resolves()
    cy.intercept('POST', '**/clinic/memberships/invitations/41/link', {
      body: { id: 41, email: pendingInvite.email, invite_url: inviteUrl },
    }).as('createInvitationLink')
    enterAsOwner(writeText)

    cy.contains('button', 'Copiar enlace').click()
    cy.wait('@createInvitationLink')
    cy.wrap(writeText).should('have.been.calledWith', inviteUrl)
    cy.contains(`Se generó un enlace nuevo para ${pendingInvite.email}`).should('be.visible')
  })

  it('conserva y muestra el enlace al crear una invitación si falla el email', () => {
    const writeText = cy.stub().resolves()
    cy.intercept('POST', '**/clinic/memberships/invitations', {
      statusCode: 201,
      body: {
        id: 42,
        email: 'new-doctor@example.test',
        role: 'specialist',
        email_sent: false,
        invite_url: inviteUrl,
      },
    }).as('createInvitation')
    enterAsOwner(writeText)

    cy.contains('button', 'Invitar usuario').click()
    cy.get('input[type="email"]').type('new-doctor@example.test')
    cy.contains('button', 'Enviar invitación').click()
    cy.wait('@createInvitation')

    cy.contains('No se pudo enviar el correo a new-doctor@example.test').should('be.visible')
    cy.get('input[aria-label="Enlace de invitación"]').should('have.value', inviteUrl)
  })

  it('ofrece copia manual cuando el navegador bloquea el portapapeles', () => {
    const writeText = cy.stub().rejects(new Error('Clipboard unavailable'))
    cy.intercept('POST', '**/clinic/memberships/invitations/41/link', {
      body: { id: 41, email: pendingInvite.email, invite_url: inviteUrl },
    })
    enterAsOwner(writeText)

    cy.contains('button', 'Copiar enlace').click()
    cy.contains('No se pudo copiar automáticamente. Selecciona el enlace y cópialo manualmente.')
      .should('be.visible')
    cy.get('input[aria-label="Enlace de invitación"]').should('have.value', inviteUrl)
  })
})