export {}

type DossierScreen = {
  id: string
  path: string
}

const screens: DossierScreen[] = [
  { id: '01-home', path: '/' },
  { id: '02-contact', path: '/contact' },
  { id: '03-login', path: '/login' },
  { id: '04-signup', path: '/signup' },
  { id: '05-forgot-password', path: '/forgot-password' },
  { id: '06-reset-password', path: '/reset-password?token=demo-token' },
  { id: '07-status', path: '/status' },
  { id: '08-privacy', path: '/privacidad' },
  { id: '09-terms', path: '/terminos' },
  { id: '10-booking', path: '/booking?clinic=centro-demo' },
  { id: '11-booking-confirm', path: '/booking/confirm?token=demo-token' },
  { id: '12-public-clinic', path: '/c/centro-demo' },
  { id: '13-public-reservation', path: '/reserva' },
  { id: '14-admin-home', path: '/admin' },
  { id: '15-admin-agenda', path: '/admin/agenda' },
  { id: '16-admin-consultations', path: '/admin/consultations' },
  { id: '17-admin-patients', path: '/admin/patients' },
  { id: '18-admin-patient-detail', path: '/admin/patients/1' },
  { id: '19-admin-dashboard', path: '/admin/dashboard' },
  { id: '20-admin-services', path: '/admin/services' },
  { id: '21-admin-insurers', path: '/admin/insurers' },
  { id: '22-admin-invoices', path: '/admin/invoices' },
  { id: '23-admin-invoice-detail', path: '/admin/invoices/1' },
  { id: '24-admin-payments', path: '/admin/payments' },
  { id: '25-admin-cash-register', path: '/admin/cash-register' },
  { id: '26-admin-insurance-collections', path: '/admin/insurance-collections' },
  { id: '27-admin-settlements', path: '/admin/settlements' },
  { id: '28-admin-settings', path: '/admin/settings' },
  { id: '29-admin-staff', path: '/admin/personal' },
  { id: '30-admin-subscription', path: '/admin/subscription' },
  { id: '31-admin-specialty-profiles', path: '/admin/specialty-profiles' },
  { id: '32-admin-import', path: '/admin/import' },
  { id: '33-admin-whatsapp', path: '/admin/whatsapp' },
  { id: '34-admin-audit-logs', path: '/admin/audit-logs' },
  { id: '35-admin-pending-emails', path: '/admin/pending-emails' },
  { id: '36-admin-self-invoices', path: '/admin/self-invoices' },
  { id: '37-admin-support', path: '/admin/support' },
  { id: '38-admin-monitoring', path: '/admin/monitoring' },
  { id: '39-admin-login', path: '/admin/login' },
  { id: '40-doctor-home', path: '/doctor' },
  { id: '41-doctor-agenda', path: '/doctor/agenda' },
  { id: '42-doctor-patients', path: '/doctor/patients' },
  { id: '43-doctor-patient-detail', path: '/doctor/patients/1' },
  { id: '44-doctor-consultation-detail', path: '/doctor/patients/1/edit/1' },
  { id: '45-doctor-new-consultation', path: '/doctor/new-consultation' },
  { id: '46-doctor-documents', path: '/doctor/documents' },
  { id: '47-doctor-templates', path: '/doctor/templates' },
  { id: '48-doctor-payments', path: '/doctor/payments' },
  { id: '49-doctor-earnings', path: '/doctor/ganancias' },
  { id: '50-doctor-login', path: '/doctor/login' },
  { id: '51-change-password', path: '/change-password' },
  { id: '52-dashboard', path: '/dashboard' },
  { id: '53-impersonation-dashboard', path: '/impersonation/dashboard' },
  { id: '54-invitation-acceptance', path: '/invitations/accept?token=demo-token' },
  { id: '55-it-login', path: '/it/login' },
  { id: '56-patient-portal', path: '/portal' },
  { id: '57-patient-portal-home', path: '/portal/home?token=demo-token' },
  { id: '58-patient-portal-verification', path: '/portal/verify?token=demo-token' },
  { id: '61-superadmin-home', path: '/superadmin' },
  { id: '62-superadmin-addons', path: '/superadmin/addons' },
  { id: '63-superadmin-analytics', path: '/superadmin/analytics' },
  { id: '64-superadmin-billing', path: '/superadmin/billing' },
  { id: '65-superadmin-clinic', path: '/superadmin/clinics/1' },
  { id: '66-superadmin-dpo-register', path: '/superadmin/dpo-register' },
  { id: '67-superadmin-impersonation', path: '/superadmin/impersonate' },
  { id: '68-superadmin-issuer', path: '/superadmin/issuer' },
  { id: '69-superadmin-login', path: '/superadmin/login' },
  { id: '70-superadmin-plans', path: '/superadmin/plans' },
  { id: '71-superadmin-status', path: '/superadmin/status' },
  { id: '72-superadmin-support', path: '/superadmin/support' },
  { id: '73-superadmin-users', path: '/superadmin/users' },
  { id: '74-superadmin-user-detail', path: '/superadmin/users/1' },
]

const dossierPatient = {
  id: 1,
  full_name: 'Lucía Paciente Demo',
  email: 'lucia.demo@example.test',
  phone: '600 000 111',
  date_of_birth: '1988-03-12',
  address: 'Calle de Ejemplo, 10',
  city: 'Madrid',
  postal_code: '28000',
  is_active: true,
}

function demoSession(path: string) {
  const isSuperadmin = path.startsWith('/superadmin/') || path === '/superadmin'
  const isDoctor = path.startsWith('/doctor/') || path === '/doctor'
  return {
    id: isSuperadmin ? 900 : isDoctor ? 202 : 101,
    email: isSuperadmin ? 'equipo.demo@example.test' : isDoctor ? 'profesional.demo@example.test' : 'clinica.demo@example.test',
    full_name: isSuperadmin ? 'Equipo Klinetrix Demo' : isDoctor ? 'Dra. Profesional Demo' : 'Dirección Clínica Demo',
    role: isSuperadmin ? 'owner' : isDoctor ? 'specialist' : 'owner',
    is_superuser: isSuperadmin,
    is_medical_professional: isDoctor,
    permissions: [
      'patients.read', 'patients.write', 'consultations.manage', 'billing.view', 'billing.manage',
      'settings.manage', 'services.manage', 'insurance.manage', 'settlements.view', 'subscription.view',
      'documents.manage', 'staff.manage', 'audit.view', 'addons.manage', 'platform.manage',
    ],
    addons: ['online_booking', 'patient_portal', 'whatsapp_reminders', 'fhir_export'],
    home: isSuperadmin ? '/superadmin' : isDoctor ? '/doctor' : '/admin',
    billing: {
      has_card: true,
      card_last4: '4242',
      status: 'active',
      trial_ends_at: null,
      access_mode: 'active',
      read_only_until: null,
      gateway_live: false,
      is_free: false,
      suspension_reason: null,
    },
    clinic: isSuperadmin ? null : {
      id: 101,
      name: 'Centro de Salud Demo',
      logo_url: null,
      primary_color: '#2563eb',
      status: 'active',
      plan_name: 'Profesional',
      access_mode: 'active',
      read_only_until: null,
    },
    membership_id: 501,
    memberships: [],
  }
}

function responseFor(path: string, method: string, session: ReturnType<typeof demoSession>) {
  if (path === '/auth/me') return session
  if (path === '/addons/catalog') {
    return [
      { code: 'online_booking', name: 'Reserva online', description: 'Solicitudes de cita desde una página pública.', monthly_price: 19, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
      { code: 'patient_portal', name: 'Portal del paciente', description: 'Acceso del paciente a citas, documentos y facturas.', monthly_price: 39, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
      { code: 'whatsapp_reminders', name: 'Recordatorios por WhatsApp', description: '300 mensajes incluidos; 0,06 € por mensaje adicional.', monthly_price: 29, pricing_model: 'metered', included_units: 300, unit_price: 0.06, unit_label: 'mensaje' },
      { code: 'fhir_export', name: 'Exportación FHIR R4', description: 'Exportación unidireccional de datos clínicos.', monthly_price: 49, pricing_model: 'flat', included_units: 0, unit_price: 0, unit_label: null },
    ]
  }
  if (path === '/billing/catalog/plans') {
    return [
      { name: 'Starter', description: 'Para consultas pequeñas.', monthly_price: 29, currency: 'EUR', consultations_limit: 0, doctors_limit: 1, included_workstations: 1, storage_limit_gb: 5, included_users: 2, excess_user_price: 5, excess_doctor_price: 15, excess_workstation_price: 10, is_free: false },
      { name: 'Professional', description: 'Para equipos en crecimiento.', monthly_price: 59, currency: 'EUR', consultations_limit: 0, doctors_limit: 3, included_workstations: 2, storage_limit_gb: 25, included_users: 2, excess_user_price: 5, excess_doctor_price: 14, excess_workstation_price: 10, is_free: false },
      { name: 'Business', description: 'Para clínicas con varios profesionales.', monthly_price: 119, currency: 'EUR', consultations_limit: 0, doctors_limit: 6, included_workstations: 4, storage_limit_gb: 100, included_users: 2, excess_user_price: 5, excess_doctor_price: 13, excess_workstation_price: 10, is_free: false },
    ]
  }
  if (path === '/rgpd/audit/logs') return { items: [], total: 0, limit: 50, offset: 0 }
  if (path === '/public/c/centro-demo') {
    return {
      name: 'Centro de Salud Demo',
      slug: 'centro-demo',
      logo_url: null,
      address: 'Calle de Ejemplo, 10 · Madrid',
      phone: '600 000 111',
      email: 'clinica.demo@example.test',
      hours: 'Lunes a viernes, 08:00–20:00',
      booking: true,
      portal: true,
      services: [{ name: 'Consulta de medicina general', duration: 30, price: 60, first_visit_discount_pct: 0 }],
      team: [{ name: 'Dra. Profesional Demo', specialty: 'Medicina general' }],
    }
  }
  if (path === '/clinic/settings') {
    return {
      id: 101,
      name: 'Centro de Salud Demo',
      slug: 'centro-demo',
      legal_name: 'Centro de Salud Demo, S.L.',
      tax_id: 'DEMO-0001',
      address: 'Calle de Ejemplo, 10',
      phone: '600 000 111',
      email: 'clinica.demo@example.test',
      primary_color: '#2563eb',
      invoice_prefix: 'DEMO',
      default_tax_pct: 0,
      email_invoices: false,
      agenda_start_hour: 8,
      agenda_end_hour: 20,
      slot_minutes: 30,
    }
  }
  if (path === '/clinic/onboarding') {
    return { complete: true, steps: [] }
  }
  if (path === '/admin/patients' || path === '/doctor/patients') return [dossierPatient]
  if (path === '/admin/consultations' || path === '/agenda' || path === '/consultations') {
    return [{
      id: 1,
      patient_id: dossierPatient.id,
      patient: dossierPatient,
      doctor: { id: 202, full_name: 'Dra. Profesional Demo' },
      specialty: 'Medicina general',
      consultation_type: 'in_person',
      scheduled_at: '2026-12-15T10:30:00Z',
      status: 'confirmed',
      reason: 'Consulta de seguimiento demo',
      price: 60,
    }]
  }
  if (path === '/clinic/services') {
    return [{ id: 1, name: 'Consulta de medicina general', specialty: 'Medicina general', price: 60, tax_pct: 0, duration_minutes: 30, is_active: true }]
  }
  if (path === '/clinic/private-rates') {
    return [{ id: 1, month: '2026-12', specialty: 'Medicina general', price: 60, is_active: true }]
  }
  if (path === '/clinic/insurers') {
    return [{ id: 1, name: 'Aseguradora Demo', email: 'pagos@example.test', payment_days: 30, default_coverage_pct: 80, is_active: true }]
  }
  if (path === '/clinic/invoices') {
    return [{ id: 1, number: 'DEMO-0001', issue_date: '2026-12-01', patient: dossierPatient, payer_type: 'patient', total: 60, status: 'paid', payment_method: 'card' }]
  }
  if (path === '/clinic/invoices/1') {
    return {
      id: 1,
      number: 'DEMO-0001',
      issue_date: '2026-12-01',
      due_date: '2026-12-15',
      status: 'paid',
      payer_type: 'patient',
      patient: dossierPatient,
      clinic: { name: 'Centro de Salud Demo', legal_name: 'Centro de Salud Demo, S.L.', logo_url: null, tax_id: 'DEMO-0001', address: 'Calle de Ejemplo, 10', phone: '600 000 111', email: 'clinica.demo@example.test' },
      lines: [{ description: 'Consulta de medicina general', quantity: 1, unit_price: 60, tax_pct: 0, total: 60 }],
      subtotal: 60,
      tax_total: 0,
      total: 60,
      collected_amount: 60,
      balance_due: 0,
      payment_method: 'card',
      paid_at: '2026-12-01T10:30:00Z',
    }
  }
  if (path === '/clinic/settlements') {
    return {
      totals: { collected: 4320, doctor_share: 2160, clinic_share: 2160 },
      rows: [{ doctor_id: 202, doctor_name: 'Dra. Profesional Demo', specialty: 'Medicina general', consultations: 48, collected_payments: 4320, collected_insurance: 0, collected: 4320, commission_pct: 50, doctor_share: 2160, clinic_share: 2160, pending_collection: 0 }],
    }
  }
  if (path === '/clinic/subscription') {
    return {
      clinic: { status: 'active', trial_ends_at: null },
      plan: { name: 'Profesional', custom_terms: false, monthly_price: 49, included_workstations: 1, doctors_limit: 3, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 15 },
      estimate: { month: '2026-12', total_amount: 49, lines: [{ concept: 'Plan Profesional', qty: 1, unit: 49, amount: 49 }] },
      billable_workstations: 1,
      licenses: { doctors: 1, admins: 1 },
      addons: [],
    }
  }
  if (path === '/clinic/billing/info') {
    return { gateway_live: false, card: { brand: 'Visa', last4: '4242', exp: '12/2028' }, company_name: 'Centro de Salud Demo', email: 'clinica.demo@example.test' }
  }
  if (path === '/clinic/billing/invoices' || path === '/clinic/plans') {
    return [{ id: 1, name: 'Profesional', monthly_price: 49, included_workstations: 1, doctors_limit: 3, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 15, current: true }]
  }
  if (path === '/financial/dashboard-stats') {
    return { consultations: 48, patients: 126, collected: 4320, pending: 360, attendance_rate: 94 }
  }
  if (path === '/financial/summary') {
    return { total_revenue: 4320, pending_revenue: 360, completed_consultations: 48, pending_consultations: 4, monthly_revenue: [{ month: '2026-12', consultation_count: 48, total_amount: 4320 }], patient_revenue: [{ patient_id: 1, patient_name: dossierPatient.full_name, consultation_count: 2, total_amount: 120 }] }
  }
  if (path === '/clinic/billing/summary') {
    return { collected: 4320, pending: 360, outstanding: 360, total: 4680, currency: 'EUR' }
  }
  if (path === '/billing/my-plan') {
    return { plan_name: 'Profesional', status: 'active', price: 49, currency: 'EUR', addons: session.addons }
  }
  if (path === '/monitoring/metrics') {
    return { timestamp: '2026-12-12T10:00:00Z', consultations: { today: 12, completed_today: 9, this_week: 48, avg_duration_minutes: 30 }, users: { doctors: 3, patients: 126 }, clinics: { total: 1, active: 1 } }
  }
  if (path === '/monitoring/usage/summary') {
    return { period_days: 30, since: '2026-11-12', status_breakdown: { completed: 48 }, specialty_breakdown: { 'Medicina general': 48 } }
  }
  if (path === '/platform/overview') {
    return { month: '2026-12', mrr: 49, active_clinics: 1, clinics: 1, seats: 4, addons_mrr: 0, unpaid: 0, rows: [], addon_revenue: [] }
  }
  if (path === '/platform/analytics') {
    return {
      summary: { current_mrr: 49, total_clinics: 1, total_users: 4 },
      plan_distribution: [{ plan_id: 1, plan_name: 'Profesional', clinics: 1, monthly_price: 49 }],
      status_distribution: [{ status: 'active', clinics: 1 }],
      trial_conversion: { total_completed: 1, conversion_rate: 100 },
      signup_cohort: [{ month: '2026-12', clinics: 1 }],
      top_clinics: [],
      top_addons: [],
      churn_metrics: [],
      mrr_trend: [{ month: '2026-12', mrr: 49 }],
    }
  }
  if (path === '/monitoring/status') {
    return { overall_status: 'operational', uptime_30d: 99.9, services: [{ name: 'API', status: 'operational' }, { name: 'Base de datos', status: 'operational' }, { name: 'Email', status: 'operational' }] }
  }
  if (path === '/monitoring/status/whatsapp') {
    return { service: { status: 'operational', detail: 'Servicio de demostración' }, worker: { enabled: true, active: true, state: 'running', last_heartbeat_at: '2026-12-12T10:00:00Z' }, queue: { queued: 0, processing: 0, failed_last_24h: 0, sent_last_24h: 12 }, last_success_at: '2026-12-12T09:55:00Z', last_failure_at: null, checked_at: '2026-12-12T10:00:00Z' }
  }
  if (path === '/platform/users') {
    return { items: [{ id: 101, email: 'clinica.demo@example.test', full_name: 'Dirección Clínica Demo', is_active: true, is_superuser: false, created_at: '2026-01-15T10:00:00Z', last_login: '2026-12-12T09:00:00Z', memberships: [{ clinic_id: 101, clinic_name: 'Centro de Salud Demo', clinic_status: 'active', role: 'owner', status: 'active' }] }], total: 1 }
  }
  if (path === '/support/admin/stats') {
    return { total: 2, by_status: { open: 1, in_progress: 1, waiting_customer: 0, resolved: 0, closed: 0 }, by_category: { technical: 1, billing: 1 }, by_priority: { low: 0, medium: 1, high: 1, critical: 0 } }
  }
  if (path === '/support/admin/tickets') {
    return [{ id: 1, subject: 'Ayuda con la configuración de agenda', category: 'technical', status: 'open', priority: 'medium', created_at: '2026-12-10T09:00:00Z', updated_at: '2026-12-12T09:00:00Z' }]
  }
  if (path === '/billing/clinics/1') {
    return {
      clinic_id: 101,
      name: 'Centro de Salud Demo',
      domain: 'centro-demo',
      owner_name: 'Dirección Clínica Demo',
      owner_email: 'clinica.demo@example.test',
      created_at: '2026-01-15T10:00:00Z',
      updated_at: '2026-12-12T09:00:00Z',
      status: 'active',
      plan_name: 'Profesional',
      plan_id: 1,
      billable_workstations: 1,
      trial_ends_at: null,
      suspended_at: null,
      suspension_reason: null,
      billing_access_mode: 'active',
      read_only_until: null,
      payment_failures: 0,
      legal_name: 'Centro de Salud Demo, S.L.',
      tax_id: 'DEMO-0001',
      address: 'Calle de Ejemplo, 10',
      phone: '600 000 111',
      email: 'clinica.demo@example.test',
      invoice_prefix: 'DEMO',
      has_card: true,
      card_last4: '4242',
      email_configured: false,
      email_invoices_enabled: false,
      active_addons: [],
      consultations_used: 48,
      consultations_limit: 1000,
      doctors_used: 1,
      doctors_limit: 3,
      rooms_used: 1,
      rooms_limit: 1,
      video_minutes: 0,
      storage_mb: 34,
      warning_level: 'none',
      monthly_revenue: 4320,
      invoices: [],
      overrides: [],
    }
  }
  if (path === '/billing/clinics') {
    return [{ clinic_id: 101, name: 'Centro de Salud Demo' }]
  }
  if (/\/(patients|invoices|clinics|users)\/\d+$/.test(path)) {
    if (path.includes('/patients/')) return dossierPatient
    if (path === '/platform/users/1') {
      return { id: 101, email: 'clinica.demo@example.test', full_name: 'Dirección Clínica Demo', is_active: true, is_superuser: false, is_first_login: false, created_at: '2026-01-15T10:00:00Z', last_login: '2026-12-12T09:00:00Z', memberships: [{ membership_id: 501, clinic_id: 101, clinic_name: 'Centro de Salud Demo', clinic_status: 'active', role: 'owner', status: 'active', is_medical_professional: false }] }
    }
    return { id: 1, name: 'Registro demo', status: 'active' }
  }
  if (method === 'GET') return []
  return { detail: 'Acción de demostración no persistida' }
}

describe('Capturas del dossier comercial con datos sintéticos', () => {
  const screensToCapture = Cypress.expose('dossierHomeOnly')
    ? screens.filter((screen) => screen.id === '01-home')
    : screens

  screensToCapture.forEach((screen) => {
    it(`captura ${screen.path}`, () => {
      const session = demoSession(screen.path)
      cy.intercept('**/api/v1/**', (request) => {
        const path = new URL(request.url).pathname
          .replace(/^\/api\/v1/, '')
          .replace(/\/$/, '') || '/'
        request.reply({ statusCode: 200, body: responseFor(path, request.method, session) })
      })

      cy.visit(screen.path, {
        onBeforeLoad(window) {
          window.localStorage.setItem('access_token', 'synthetic-dossier-token')
          window.localStorage.setItem('refresh_token', 'synthetic-dossier-refresh')
          window.localStorage.setItem('auth_email', session.email)
          window.localStorage.setItem('telemed_workstation_id', 'synthetic-dossier-workstation')
          window.localStorage.setItem('cookies_ack', '1')
        },
      })
      cy.viewport(1440, 960)
      cy.window().its('innerWidth').should('eq', 1440)
      cy.window().its('innerHeight').should('eq', 960)
      cy.get('body').should('be.visible')
      cy.get('.animate-spin').should('not.exist')
      cy.document().then((document) => {
        document.querySelector('nextjs-portal')?.remove()
      })
      cy.get('[data-testid="public-language-selector"]').then(($selector) => $selector.remove())
      cy.wait(100)
      cy.screenshot(screen.id, { capture: 'fullPage', overwrite: true, scale: false })
    })
  })
})