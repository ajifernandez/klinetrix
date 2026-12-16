export {}
import sectorCatalog from '../../../docs/dossier-cliente/sector-catalog.json'

type DossierSector = typeof sectorCatalog.sectors[number]
type DossierScreen = {
  id: string
  path: string
  sector?: DossierSector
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
  { id: '75-public-solutions', path: '/?dossier_section=solutions' },
  { id: '76-public-pricing', path: '/?dossier_section=pricing' },
]

const sectorScreens: DossierScreen[] = sectorCatalog.sectors.flatMap((sector) => [
  { id: `sectores/${sector.code}/01-agenda`, path: `/admin/agenda?dossier_sector=${sector.code}`, sector },
  { id: `sectores/${sector.code}/02-pacientes`, path: `/doctor/patients?dossier_sector=${sector.code}`, sector },
  { id: `sectores/${sector.code}/03-ficha`, path: `/doctor/patients/1?tab=${sector.patient_tab}&dossier_sector=${sector.code}`, sector },
  ...(sector.code === 'dental'
    ? [{ id: `sectores/${sector.code}/04-tratamiento`, path: `/doctor/patients/1?tab=dental&dossier_sector=${sector.code}&dossier_focus=detail`, sector }]
    : []),
  ...(sector.code === 'nutrition'
    ? [{ id: `sectores/${sector.code}/04-tanita`, path: `/doctor/patients/1?tab=tanita&dossier_sector=${sector.code}&dossier_focus=detail`, sector }]
    : []),
])

const dossierPatients = Array.from({ length: 30 }, (_, index) => {
  const id = index + 1
  const registeredAt = new Date()
  registeredAt.setDate(registeredAt.getDate() - id * 4)
  return {
    id,
    full_name: `Paciente Demo ${String(id).padStart(2, '0')}`,
    email: `paciente${String(id).padStart(2, '0')}@example.test`,
    phone: `+34910000${String(id).padStart(3, '0')}`,
    phone_secondary: id % 4 === 0 ? `+34600000${String(id).padStart(3, '0')}` : null,
    date_of_birth: `19${70 + (id % 25)}-${String((id % 12) + 1).padStart(2, '0')}-${String((id % 27) + 1).padStart(2, '0')}`,
    address: `Calle de Ejemplo ${id}, ${10 + id}`,
    tax_id: `1234567${String(id).padStart(2, '0')}A`,
    city: ['Madrid', 'Valencia', 'Sevilla', 'Málaga', 'Zaragoza'][index % 5],
    postal_code: '28000',
    is_active: true,
    created_at: registeredAt.toISOString(),
    records_count: 2 + (id % 5),
    latest_record_date: registeredAt.toISOString(),
    has_data_processing_consent: true,
    allergies: id % 3 === 0 ? 'Penicilina' : null,
    email_delivery_status: id === 1 ? 'bounced' : 'delivered',
    email_bounced_at: id === 1 ? new Date(Date.now() - 2 * 86400000).toISOString() : null,
    email_suppressed_at: id === 1 ? new Date(Date.now() - 2 * 86400000).toISOString() : null,
    email_suppression_reason: id === 1 ? 'hard_bounce' : null,
    email_is_suppressed: id === 1,
  }
})
const dossierPatient = dossierPatients[0]
const dossierInvoices = dossierPatients.slice(0, 8).map((patient, index) => {
  const total = 60 + index * 10
  const status = index % 2 ? 'issued' : 'paid'
  return {
    id: index + 1,
    number: `DEMO-${String(index + 1).padStart(4, '0')}`,
    issue_date: new Date(Date.now() - index * 86400000 * 4).toISOString().slice(0, 10),
    patient_name: patient.full_name,
    patient,
    payer_type: 'patient',
    insurer_name: null,
    total,
    collected_amount: status === 'paid' ? total : 0,
    balance_due: status === 'paid' ? 0 : total,
    status,
    payment_method: status === 'paid' ? (index % 4 ? 'card' : 'cash') : null,
    payment_reference: status === 'paid' ? `PAY-${String(index + 1).padStart(4, '0')}` : null,
    consultation_id: 401 + index,
  }
})
const dossierInsurerInvoices = dossierPatients.slice(0, 4).map((patient, index) => {
  const total = 150 + index * 35
  const paid = index % 2 === 1
  return {
    id: 20 + index,
    number: `DEMO-M-${String(index + 1).padStart(3, '0')}`,
    issue_date: new Date(Date.now() - index * 86400000 * 7).toISOString().slice(0, 10),
    patient_name: patient.full_name,
    patient,
    payer_type: 'insurer',
    insurer_name: index % 2 ? 'Salud Ejemplo' : 'Aseguradora Demo',
    total,
    collected_amount: paid ? total : 0,
    balance_due: paid ? 0 : total,
    status: paid ? 'paid' : 'issued',
    payment_method: paid ? 'transfer' : null,
    payment_reference: paid ? `MUT-${String(index + 1).padStart(3, '0')}` : null,
    consultation_id: 501 + index,
  }
})
const dossierClinicalHistory = [
  { id: 301, patient_id: 1, author_name: 'Dra. Profesional Demo', chief_complaint: 'Revisión anual', background: 'Sin antecedentes relevantes.', assessment: 'Evolución estable.', plan: 'Seguimiento en 6 meses.', allergies: 'Ninguna conocida', medications: 'Ninguna', created_at: new Date(Date.now() - 3 * 86400000).toISOString() },
  { id: 302, patient_id: 1, author_name: 'Dra. Profesional Demo', chief_complaint: 'Dolor de espalda', background: 'Trabajo de oficina.', assessment: 'Contractura muscular leve.', plan: 'Ejercicios y revisión.', allergies: 'Ninguna conocida', medications: 'Ibuprofeno', created_at: new Date(Date.now() - 12 * 86400000).toISOString() },
]
const dossierDoctors = [
  { id: 202, full_name: 'Dra. Profesional Demo', specialty: 'Medicina general' },
  { id: 203, full_name: 'Dr. Odontología Demo', specialty: 'Odontología' },
  { id: 204, full_name: 'Dra. Fisioterapia Demo', specialty: 'Fisioterapia' },
]
const dossierAppointments = (() => {
  const weekStart = new Date()
  weekStart.setHours(0, 0, 0, 0)
  weekStart.setDate(weekStart.getDate() - ((weekStart.getDay() + 6) % 7))
  return Array.from({ length: 14 }, (_, index) => {
    const start = new Date(weekStart)
    start.setDate(weekStart.getDate() + (index % 7))
    start.setHours(9 + Math.floor(index / 7) * 4, index % 2 ? 30 : 0, 0, 0)
    const patient = dossierPatients[index]
    const doctor = dossierDoctors[index % dossierDoctors.length]
    return {
      id: 401 + index,
      patient_id: patient.id,
      patient_name: patient.full_name,
      patient_phone: patient.phone,
      doctor_id: doctor.id,
      doctor_name: doctor.full_name,
      specialty: doctor.specialty,
      start: start.toISOString(),
      end: new Date(start.getTime() + 30 * 60_000).toISOString(),
      status: ['confirmed', 'completed', 'in_progress', 'confirmed'][index % 4],
      type: 'in_person',
      consultation_type: 'in_person',
      reason: ['Revisión', 'Seguimiento', 'Primera visita', 'Control'][index % 4],
      price: 60 + (index % 3) * 10,
      duration: 30,
      duration_minutes: 30,
      service_id: null,
      payment_method: index % 2 ? 'card' : null,
      payment_reference: index % 2 ? `PAY-${String(index + 1).padStart(4, '0')}` : null,
      payment_status: index % 2 ? 'paid' : null,
      invoice_count: index % 2 ? 1 : 0,
      invoice_collected_amount: index % 2 ? 60 + (index % 3) * 10 : 0,
      invoice_balance_due: 0,
      remind_whatsapp: index % 3 === 0,
      invoiced: index % 2 === 0,
      room_url: null,
      patient,
    }
  })
})()

function demoSession(path: string, sector?: DossierSector) {
  const isSuperadmin = path.startsWith('/superadmin/') || path === '/superadmin'
  const isDoctor = path.startsWith('/doctor/') || path === '/doctor'
  const clinicName = sector ? `Clínica ${sector.label} Demo` : 'Centro de Salud Demo'
  const defaultClinicModules = ['agenda_by_practitioner', 'clinical_notes', 'standard_billing', 'digital_consents', 'multi_site']
  const implementedModules = sector
    ? [...new Set([...defaultClinicModules, ...sector.implemented_modules])]
    : defaultClinicModules
  return {
    id: isSuperadmin ? 900 : isDoctor ? 202 : 101,
    email: isSuperadmin ? 'equipo.demo@example.test' : isDoctor ? 'profesional.demo@example.test' : 'clinica.demo@example.test',
    full_name: isSuperadmin
      ? 'Equipo Klinetrix Demo'
      : isDoctor
        ? sector ? `${sector.practitioner} Demo` : 'Dra. Profesional Demo'
        : 'Dirección Clínica Demo',
    role: isSuperadmin ? 'owner' : isDoctor ? 'specialist' : 'owner',
    is_superuser: isSuperadmin,
    is_medical_professional: isDoctor,
    preferred_language: 'es',
    permissions: [
      'patients.read', 'patients.write', 'clinical.read', 'clinical.write', 'consultations.manage', 'consultations.own', 'billing.view', 'billing.manage',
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
    specialty: isDoctor ? sector?.specialty || 'Medicina general' : undefined,
    clinic: isSuperadmin ? null : {
      id: 101,
      name: clinicName,
      logo_url: null,
      primary_color: '#2563eb',
      status: 'active',
      plan_name: 'Professional',
      clinic_type: sector?.code || 'polyclinic',
      clinic_specialties: sector ? [sector.code] : ['general_medicine', 'dental', 'physiotherapy'],
      enabled_modules: implementedModules,
      dossier_sector: sector?.code,
      access_mode: 'active',
      read_only_until: null,
    },
    membership_id: 501,
    memberships: [],
  }
}

function responseFor(path: string, method: string, session: ReturnType<typeof demoSession>, query = new URLSearchParams()) {
  const sector = sectorCatalog.sectors.find((item) => item.code === session.clinic?.dossier_sector)
  const sectorPatients = sector
    ? dossierPatients.map((patient) => ({
      ...patient,
      full_name: `${sector.label} · ${patient.full_name}`,
      allergies: sector.code === 'nutrition' ? 'Lactosa' : patient.allergies,
    }))
    : dossierPatients
  const sectorHistory = sector
    ? dossierClinicalHistory.map((record) => ({
      ...record,
      chief_complaint: `${sector.appointment}: ${record.chief_complaint}`,
      author_name: session.full_name,
    }))
    : dossierClinicalHistory
  const sectorDoctors = sector
    ? dossierDoctors.map((doctor, index) => ({
      ...doctor,
      id: index === 0 ? 202 : 203 + index,
      full_name: `${sector.practitioner} ${index + 1} Demo`,
      specialty: sector.specialty,
    }))
    : dossierDoctors
  const sectorAppointments = dossierAppointments.map((appointment, index) => ({
    ...appointment,
    patient: sectorPatients[index % sectorPatients.length],
    patient_id: sectorPatients[index % sectorPatients.length].id,
    patient_name: sectorPatients[index % sectorPatients.length].full_name,
    doctor_id: sectorDoctors[index % sectorDoctors.length].id,
    doctor_name: sectorDoctors[index % sectorDoctors.length].full_name,
    specialty: sector?.specialty || appointment.specialty,
    reason: sector ? `${sector.appointment}: ${appointment.reason}` : appointment.reason,
  }))
  if (path === '/auth/me') return session
  if (path === '/public/clinic-profiles') {
    const modules = new Set(sectorCatalog.sectors.flatMap((profile) => profile.enabled_modules))
    const implementedModules = new Set(sectorCatalog.sectors.flatMap((profile) => profile.implemented_modules))
    return {
      profiles: sectorCatalog.sectors.map((profile) => ({
        code: profile.code,
        label: profile.label,
        short_label: profile.label,
        description: profile.day_in_clinic,
        specialties: [profile.specialty],
        availability: profile.availability,
        default_modules: profile.enabled_modules,
        terminology: { practitioner: profile.practitioner, appointment: profile.appointment, workspace: profile.workspace },
      })),
      module_catalog: Object.fromEntries([...modules].map((module) => [module, {
        code: module,
        label: module,
        availability: implementedModules.has(module) ? 'available' : 'planned',
      }])),
    }
  }
  if (path === '/portal/me') {
    return {
      id: dossierPatient.id,
      full_name: dossierPatient.full_name,
      email: dossierPatient.email,
      phone: dossierPatient.phone,
      phone_secondary: dossierPatient.phone_secondary,
      preferred_language: 'es',
      email_delivery_status: dossierPatient.email_delivery_status,
      email_is_suppressed: dossierPatient.email_is_suppressed,
      email_suppression_reason: dossierPatient.email_suppression_reason,
      email_suppressed_at: dossierPatient.email_suppressed_at,
      clinics: [{ id: 101, name: 'Centro de Salud Demo', logo_url: null, primary_color: '#2563eb' }],
    }
  }
  if (path === '/portal/appointments') {
    return dossierAppointments.slice(0, 5).map((appointment) => ({
      id: appointment.id,
      start: appointment.start,
      doctor: appointment.doctor_name,
      status: appointment.status,
      specialty: appointment.specialty,
      clinic: { id: 101, name: 'Centro de Salud Demo', phone: '+34910000000' },
      can_cancel: true,
      room_url: null,
    }))
  }
  if (path === '/portal/documents') {
    return [
      { id: 1, title: 'Consentimiento de tratamiento', number: 'DOC-2026-011', created_at: '2026-12-01T10:00:00Z', doc_type: 'consent' },
      { id: 2, title: 'Informe de consulta', number: 'DOC-2026-010', created_at: '2026-11-25T12:15:00Z', doc_type: 'clinical_report' },
      { id: 3, title: 'Resumen clínico', number: 'DOC-2026-009', created_at: '2026-11-10T09:30:00Z', doc_type: 'clinical_record' },
    ]
  }
  if (path === '/portal/invoices') {
    return dossierInvoices.slice(0, 4).map((invoice) => ({ id: invoice.id, number: invoice.number, date: invoice.issue_date, total: invoice.total, currency: 'EUR', status: invoice.status, paid_at: invoice.status === 'paid' ? invoice.issue_date : null }))
  }
  if (path === '/portal/google/config') return { enabled: false }
  if (path === '/portal/google/identity') return { linked: false }
  if (path === '/portal/me') {
    return {
      id: dossierPatient.id,
      full_name: dossierPatient.full_name,
      email: dossierPatient.email,
      phone: dossierPatient.phone,
      phone_secondary: dossierPatient.phone_secondary,
      preferred_language: 'es',
      email_delivery_status: dossierPatient.email_delivery_status,
      email_is_suppressed: dossierPatient.email_is_suppressed,
      email_suppression_reason: dossierPatient.email_suppression_reason,
      email_suppressed_at: dossierPatient.email_suppressed_at,
      clinics: [{ id: 101, name: 'Centro de Salud Demo', logo_url: null, primary_color: '#2563eb' }],
    }
  }
  if (path === '/portal/appointments') {
    return dossierAppointments.slice(0, 5).map((appointment) => ({
      id: appointment.id,
      scheduled_at: appointment.start,
      duration_minutes: appointment.duration,
      consultation_type: appointment.type,
      status: appointment.status,
      specialty: appointment.specialty,
      doctor_name: appointment.doctor_name,
      clinic_name: 'Centro de Salud Demo',
      can_cancel: true,
    }))
  }
  if (path === '/portal/documents') {
    return [
      { id: 1, title: 'Consentimiento de tratamiento', doc_type: 'consent', issued_at: '2026-12-01T10:00:00Z' },
      { id: 2, title: 'Informe de consulta', doc_type: 'clinical_report', issued_at: '2026-11-25T12:15:00Z' },
      { id: 3, title: 'Resumen clínico', doc_type: 'clinical_record', issued_at: '2026-11-10T09:30:00Z' },
    ]
  }
  if (path === '/portal/invoices') {
    return dossierInvoices.slice(0, 4).map((invoice) => ({
      id: invoice.id,
      number: invoice.number,
      issue_date: invoice.issue_date,
      total: invoice.total,
      currency: 'EUR',
      status: invoice.status,
      paid_at: invoice.status === 'paid' ? invoice.issue_date : null,
    }))
  }
  if (path === '/portal/google/config') return { enabled: false }
  if (path === '/portal/google/identity') return { linked: false }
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
      name: sector ? `Clínica ${sector.label} Demo` : 'Centro de Salud Demo',
      slug: 'centro-demo',
      logo_url: null,
      address: 'Calle de Ejemplo, 10 · Madrid',
      phone: '600 000 111',
      email: 'clinica.demo@example.test',
      hours: 'Lunes a viernes, 08:00–20:00',
      booking: true,
      portal: true,
      services: [{ name: 'Consulta de medicina general', duration: 30, price: 60, first_visit_discount_pct: 0 }],
      team: [{ name: session.full_name, specialty: sector?.specialty || 'Medicina general' }],
    }
  }
  if (path === '/clinic/settings') {
    return {
      id: 101,
      name: sector ? `Clínica ${sector.label} Demo` : 'Centro de Salud Demo',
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
      clinic_type: 'polyclinic',
      clinic_specialties: ['general_medicine', 'dental', 'physiotherapy'],
      enabled_modules: ['clinical_notes', 'agenda_by_practitioner', 'standard_billing', 'digital_consents', 'multi_site'],
      specialties: ['Medicina general', 'Odontología', 'Fisioterapia'],
      locations: [{ id: 1, name: 'Sede Centro', address: 'Calle de Ejemplo 10' }],
      chairs: [],
      doctors: dossierDoctors,
    }
  }
  if (path === '/public/clinic-profiles') {
    return {
      profiles: [
        { code: 'general_medicine', label: 'Medicina general y especialidades', short_label: 'Medicina', description: 'Agenda, historia clínica y facturación para consultas médicas.', specialties: ['Medicina general'], availability: 'available', default_modules: ['agenda_by_practitioner', 'clinical_notes', 'standard_billing', 'whatsapp_reminders', 'digital_consents', 'multi_site'], terminology: { practitioner: 'Médico / Especialista', appointment: 'Consulta', workspace: 'Consulta' } },
        { code: 'dental', label: 'Clínica odontológica', short_label: 'Odontología', description: 'Agenda por sillón, odontograma y planes de tratamiento dental.', specialties: ['Odontología'], availability: 'available', default_modules: ['agenda_by_chair', 'odontogram', 'dental_treatment_plans'], terminology: { practitioner: 'Odontólogo', appointment: 'Cita', workspace: 'Gabinete / Sillón' } },
        { code: 'physiotherapy', label: 'Fisioterapia y rehabilitación', short_label: 'Fisioterapia', description: 'Agenda de sesiones, bonos y notas de evolución.', specialties: ['Fisioterapia'], availability: 'available', default_modules: ['agenda_by_practitioner', 'session_bonos', 'evolution_notes'], terminology: { practitioner: 'Fisioterapeuta', appointment: 'Sesión', workspace: 'Gabinete' } },
      ],
      module_catalog: {
        agenda_by_practitioner: { code: 'agenda_by_practitioner', label: 'Agenda profesional', availability: 'available' },
        clinical_notes: { code: 'clinical_notes', label: 'Notas clínicas', availability: 'available' },
        prescriptions: { code: 'prescriptions', label: 'Prescripciones', availability: 'retired' },
        odontogram: { code: 'odontogram', label: 'Odontograma', availability: 'available' },
      },
    }
  }
  if (path === '/financial/dashboard-stats') {
    return {
      consultations_this_month: 42,
      consultations_last_month: 36,
      no_show_rate_this_month: 5.2,
      no_show_rate_last_month: 6.4,
      revenue_this_month: 2840,
      active_patients_this_month: 30,
      new_patients_this_month: 8,
      avg_duration_minutes: 34,
      monthly_trend: [
        { month: '2026-07', completed: 24 },
        { month: '2026-08', completed: 29 },
        { month: '2026-09', completed: 27 },
        { month: '2026-10', completed: 34 },
        { month: '2026-11', completed: 36 },
        { month: '2026-12', completed: 42 },
      ],
    }
  }
  if (path === '/templates/specialty-profiles') {
    const noteFields = [
      { field: 'chief_complaint', label: 'Motivo de consulta', required: true, type: 'textarea', layout: 'full' },
      { field: 'background', label: 'Antecedentes', required: false, type: 'textarea', layout: 'full' },
      { field: 'assessment', label: 'Valoración', required: false, type: 'textarea', layout: 'full' },
      { field: 'plan', label: 'Plan de tratamiento', required: false, type: 'textarea', layout: 'full' },
    ]
    return Object.fromEntries(['Medicina general', 'Odontología', 'Fisioterapia'].map((specialty, index) => [specialty, {
      specialty,
      template_id: 501 + index,
      is_default: index === 0,
      layout_config: { summary_sections: [{ type: 'antecedentes', label: 'Antecedentes clínicos' }, { type: 'medications', label: 'Medicación actual' }, { type: 'vitals', label: 'Últimos signos vitales' }], note_fields: noteFields },
    }]))
  }
  if (path === '/admin/medical-professionals') {
    return dossierDoctors.map((doctor) => ({ ...doctor, is_active: true, is_medical_professional: true }))
  }
  if (path.startsWith('/templates/specialty-profiles/')) {
    return { specialty: decodeURIComponent(path.split('/').pop() || 'Medicina general'), layout_config: { summary_sections: [{ type: 'antecedentes', label: 'Antecedentes clínicos' }, { type: 'medications', label: 'Medicación actual' }, { type: 'vitals', label: 'Últimos signos vitales' }], note_fields: [
      { field: 'chief_complaint', label: 'Motivo de consulta', required: true, type: 'textarea', layout: 'full' },
      { field: 'background', label: 'Antecedentes', required: false, type: 'textarea', layout: 'full' },
      { field: 'assessment', label: 'Valoración', required: false, type: 'textarea', layout: 'full' },
      { field: 'plan', label: 'Plan de tratamiento', required: false, type: 'textarea', layout: 'full' },
    ] } }
  }
  if (path === '/clinic/onboarding') {
    return { complete: true, steps: [] }
  }
  if (path === '/clinic/resources' || path === '/agenda/resources') {
    return { locations: [{ id: 1, name: 'Sede Centro' }], chairs: [] }
  }
  if (path === '/admin/patients' || path === '/doctor/patients' || path === '/clinic/patients') return sectorPatients
  if (path === '/doctor/patients/1/history' || path === '/clinic/patients/1/history') return sectorHistory
  if (path === '/doctor/patients/1/summary') {
    return { recent_visits: sectorAppointments.slice(0, 5), notes_count: sectorHistory.length }
  }
  if (path === '/doctor/patients/1' || path === '/clinic/patients/1') {
    return { ...sectorPatients[0], latest_record: sectorHistory[0] }
  }
  if (path === '/admin/patients/1') return sectorPatients[0]
  if (path === '/rgpd/consent/1') {
    return [{ id: 1, consent_type: 'data_processing', version: '1.0', is_active: true, consented_at: '2026-12-01T10:00:00Z' }]
  }
  if (path === '/dental/patients/1/chart') {
    return {
      current: {
        id: 701,
        odontogram: {
          '11': {
            vestibular: { finding: 'caries', note: 'Lesión inicial' },
            mesial: { finding: 'obturacion', planned: true },
          },
          '26': { oclusal_incisal: { finding: 'corona' } },
        },
        periodontogram: {
          '11': { mesiobuccal: { pocket_depth_mm: 4, recession_mm: 1, bleeding: true, plaque: false } },
        },
        note: 'Revisión preventiva; confirmar evolución en la siguiente visita.',
        recorded_by: 'Dr. Odontología Demo',
        created_at: new Date(Date.now() - 2 * 86400000).toISOString(),
      },
      history: [
        { id: 701, created_at: new Date(Date.now() - 2 * 86400000).toISOString(), recorded_by: 'Dr. Odontología Demo' },
        { id: 700, created_at: new Date(Date.now() - 120 * 86400000).toISOString(), recorded_by: 'Dra. Odontología Demo' },
      ],
    }
  }
  if (path === '/dental/patients/1/plans') {
    return [{
      id: 801,
      title: 'Saneamiento y restauración · Plan de ejemplo',
      status: 'draft',
      notes: 'Propuesta clínica sintética para el dossier.',
      accepted_at: null,
      created_at: new Date(Date.now() - 2 * 86400000).toISOString(),
      phases: [{
        id: 811,
        name: 'Fase 1 · Saneamiento',
        position: 1,
        items: [
          { id: 821, catalog_item_id: 1, tooth_number: 11, surface: 'vestibular', name: 'Obturación compuesta', notes: null, quantity: 1, unit_price: 95, tax_pct: 0, total: 95 },
          { id: 822, catalog_item_id: 2, tooth_number: 26, surface: 'oclusal_incisal', name: 'Revisión de corona', notes: null, quantity: 1, unit_price: 120, tax_pct: 0, total: 120 },
        ],
      }],
      installments: [{ id: 831, amount: 80, due_date: new Date(Date.now() + 14 * 86400000).toISOString().slice(0, 10), paid_at: null, status: 'pending', payment_method: null, invoice_id: null }],
      subtotal: 215,
      tax_total: 0,
      total: 215,
    }]
  }
  if (path === '/agenda') {
    return {
      items: sectorAppointments,
      doctors: sectorDoctors,
      specialties: sector ? [sector.specialty] : ['Medicina general', 'Odontología', 'Fisioterapia'],
      config: { start_hour: 8, end_hour: 20, slot_minutes: 30 },
      locations: [{ id: 1, name: 'Sede Centro' }],
      chairs: sector?.code === 'dental' ? [{ id: 1, name: 'Sillón 1', location_id: 1 }] : [],
      blocks: [],
    }
  }
  if (path === '/admin/consultations' || path === '/consultations') {
    return sectorAppointments.map((item) => ({
      ...item,
      scheduled_at: item.start,
      doctor: { id: item.doctor_id, full_name: item.doctor_name },
    }))
  }
  if (path === '/dental/catalog') {
    return [
      { id: 1, code: 'OD-OBT', name: 'Obturación compuesta', specialty: 'Odontología', price: 95, tax_pct: 0, duration_minutes: 45, is_active: true },
      { id: 2, code: 'OD-REV', name: 'Revisión de corona', specialty: 'Odontología', price: 120, tax_pct: 0, duration_minutes: 30, is_active: true },
      { id: 3, code: 'OD-LIM', name: 'Higiene dental', specialty: 'Odontología', price: 70, tax_pct: 0, duration_minutes: 45, is_active: true },
    ]
  }
  if (path === '/doctor/patients/1/nutrition/assessments') {
    return [
      { id: 901, assessment_type: 'follow_up', recorded_at: new Date(Date.now() - 3 * 86400000).toISOString(), dietary_pattern: 'Seguimiento de hábitos y registro de comidas.', goals: ['Aumentar hidratación', 'Mantener horarios regulares'], professional_notes: 'Revisión profesional sintética.', tanita_measurement_id: 1001, created_by_id: 202 },
      { id: 900, assessment_type: 'initial', recorded_at: new Date(Date.now() - 40 * 86400000).toISOString(), dietary_pattern: 'Valoración inicial.', goals: ['Registrar comidas durante una semana'], professional_notes: null, tanita_measurement_id: null, created_by_id: 202 },
    ]
  }
  if (path === '/doctor/patients/1/tanita') {
    return [
      { id: 1001, patient_id: 1, clinic_id: 101, measured_at: new Date(Date.now() - 3 * 86400000).toISOString(), metrics: { weight: 68.4, body_fat_pct: 22.1, muscle_mass: 32.4, metabolic_age: 38, bmi: 23.8, total_body_water_pct: 54.2, visceral_fat: 6, bone_mass: 2.8, bmr: 1430, daily_calorie_intake: 2050, physique_rating: 'Estándar', abdominal_circumference: 79 }, segmental_metrics: { muscle_arm_left: 2.2, muscle_arm_right: 2.3 }, source: 'manual', source_row_number: null, created_by_id: 202, created_at: new Date(Date.now() - 3 * 86400000).toISOString(), updated_at: new Date(Date.now() - 3 * 86400000).toISOString(), corrected_by_id: null, corrected_at: null },
      { id: 1000, patient_id: 1, clinic_id: 101, measured_at: new Date(Date.now() - 38 * 86400000).toISOString(), metrics: { weight: 70.1, body_fat_pct: 23.4, muscle_mass: 31.7, bmi: 24.4, total_body_water_pct: 53.1, visceral_fat: 7 }, segmental_metrics: {}, source: 'csv', source_row_number: 3, created_by_id: 202, created_at: new Date(Date.now() - 38 * 86400000).toISOString(), updated_at: new Date(Date.now() - 38 * 86400000).toISOString(), corrected_by_id: null, corrected_at: null },
    ]
  }
  if (path === '/doctor/patients/1/therapy/episodes') {
    return [{
      id: 1101, discipline: sector?.code || 'speech_therapy', title: 'Plan de intervención y seguimiento', status: 'active',
      started_at: new Date(Date.now() - 30 * 86400000).toISOString(), ended_at: null,
      referral_reason: 'Valoración inicial y objetivos acordados.',
      goals: [
        { id: 1111, description: 'Practicar el ejercicio pautado', status: 'active', target_date: new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10) },
        { id: 1112, description: 'Revisar evolución funcional', status: 'achieved', target_date: null },
      ],
      sessions: [{ id: 1121, performed_at: new Date(Date.now() - 5 * 86400000).toISOString(), duration_minutes: 45, session_notes: 'Sesión de seguimiento sintética.', home_program: 'Ejercicio breve en casa.', goals_addressed: [1111], consultation_id: null }],
    }]
  }
  if (path === '/doctor/patients/1/audiology/assessments') {
    return [{
      id: 1201,
      performed_at: new Date(Date.now() - 4 * 86400000).toISOString(),
      test_type: 'air_conduction',
      threshold_unit: 'dB HL',
      thresholds: [125, 250, 500, 1000, 2000, 4000, 8000].map((frequency_hz, index) => ({ frequency_hz, left_db_hl: 15 + index * 2, right_db_hl: 10 + index * 2 })),
      source: 'manual',
      provenance: 'Audiometría tonal · medición sintética',
      notes: 'Seguimiento de ejemplo; sin interpretación automática.',
      clinical_document_id: null,
    }]
  }
  if (path === '/agenda') {
    return {
      items: sectorAppointments,
      doctors: sectorDoctors,
      specialties: sector ? [sector.specialty] : ['Medicina general', 'Odontología', 'Fisioterapia'],
      config: { start_hour: 8, end_hour: 20, slot_minutes: 30 },
      locations: [{ id: 1, name: 'Sede Centro' }],
      chairs: sector?.code === 'dental' ? [{ id: 1, name: 'Sillón 1', location_id: 1 }] : [],
      blocks: [],
    }
  }
  if (path === '/admin/consultations' || path === '/agenda' || path === '/consultations') {
    return sectorAppointments.map((appointment) => ({
      ...appointment,
      scheduled_at: appointment.start,
      doctor: { id: appointment.doctor_id, full_name: appointment.doctor_name },
    }))
  }
  if (path === '/clinic/services') {
    return [{ id: 1, name: 'Consulta de medicina general', specialty: 'Medicina general', price: 60, tax_pct: 0, duration_minutes: 30, is_active: true }]
  }
  if (path === '/clinic/private-rates') {
    return [{ id: 1, month: '2026-12', specialty: 'Medicina general', price: 60, is_active: true }]
  }
  if (path === '/clinic/insurers') {
    return [
      { id: 1, name: 'Aseguradora Demo', email: 'pagos@example.test', payment_days: 30, default_coverage_pct: 80, is_active: true },
      { id: 2, name: 'Salud Ejemplo', email: 'liquidaciones@example.test', payment_days: 45, default_coverage_pct: 75, is_active: true },
      { id: 3, name: 'Mutua Modelo', email: 'pagos2@example.test', payment_days: 30, default_coverage_pct: 70, is_active: true },
    ]
  }
  if (path === '/clinic/cash-register') {
    const businessDate = new Date().toISOString().slice(0, 10)
    const recentCloses = Array.from({ length: 5 }, (_, index) => {
      const date = new Date()
      date.setDate(date.getDate() - index)
      const day = date.toISOString().slice(0, 10)
      const opening = 100 + index * 10
      const received = 380 + index * 35
      const withdrawals = index % 2 ? 40 : 0
      const counted = opening + received - withdrawals + (index === 0 ? -10 : 0)
      return {
        id: 800 + index,
        business_date: day,
        opening_balance: opening,
        cash_received: received,
        withdrawals,
        expected_balance: opening + received - withdrawals,
        counted_balance: counted,
        difference: counted - (opening + received - withdrawals),
        notes: index === 0 ? 'Diferencia revisada por recepción.' : null,
      }
    })
    return { business_date: businessDate, cash_received: recentCloses[0].cash_received, close: recentCloses[0], recent_closes: recentCloses }
  }
  if (path === '/clinic/insurance-collections') {
    return dossierPatients.slice(0, 8).map((patient, index) => ({
      id: 901 + index, clinic_id: 101,
      insurer_name: ['Aseguradora Demo', 'Salud Ejemplo', 'Mutua Modelo'][index % 3],
      invoice_id: index % 2 ? null : 20 + index,
      invoice_number: index % 2 ? null : `DEMO-M-${String(index + 1).padStart(3, '0')}`,
      consultation_id: 401 + index, patient_name: patient.full_name,
      collection_date: new Date(Date.now() - index * 86400000 * 3).toISOString().slice(0, 10),
      amount: 120 + index * 35, reference: `LOTE-${String(index + 1).padStart(4, '0')}`,
      notes: index % 3 === 0 ? 'Liquidación mensual recibida.' : null,
    }))
  }
  if (path === '/clinic/invoices') {
    if (query.get('payer_type') === 'insurer') {
      return dossierInsurerInvoices
    }
    return [...dossierInvoices, ...dossierInsurerInvoices]
  }
  if (path === '/clinic/billing/summary') {
    const patientPending = dossierInvoices.reduce((total, invoice) => total + invoice.balance_due, 0)
    const insurerPending = dossierInsurerInvoices.reduce((total, invoice) => total + invoice.balance_due, 0)
    const collected = dossierInvoices.reduce((total, invoice) => total + invoice.collected_amount, 0)
      + dossierInsurerInvoices.reduce((total, invoice) => total + invoice.collected_amount, 0)
    const invoiced = dossierInvoices.reduce((total, invoice) => total + invoice.total, 0)
      + dossierInsurerInvoices.reduce((total, invoice) => total + invoice.total, 0)
    return { collected, pending: patientPending + insurerPending, outstanding: patientPending + insurerPending, invoiced, pending_insurers: insurerPending, pending_patients: patientPending, currency: 'EUR' }
  }
  if (path.startsWith('/clinic/invoices/')) {
    const invoiceId = Number(path.split('/').pop())
    if (!Number.isFinite(invoiceId)) return { valid: true, checked_at: new Date().toISOString(), error_count: 0 }
    const invoice = [...dossierInvoices, ...dossierInsurerInvoices].find((item) => item.id === invoiceId) || dossierInvoices[0]
    return {
      ...invoice,
      clinic: { id: 101, name: 'Centro de Salud Demo', legal_name: 'Centro de Salud Demo SL', tax_id: 'B12345678', address: 'Calle de Ejemplo 10, Madrid', phone: '+34910000000', email: 'clinica@example.test', logo_url: null },
      insurer: invoice.payer_type === 'insurer' ? { id: 1, name: invoice.insurer_name, tax_id: 'B87654321' } : null,
      lines: [{ description: 'Consulta clínica', quantity: 1, unit_price: invoice.total, tax_pct: 0, total: invoice.total }],
      subtotal: invoice.total,
      tax_total: 0,
      paid_at: invoice.status === 'paid' ? invoice.issue_date : null,
      due_date: invoice.status === 'issued' ? invoice.issue_date : null,
      insurance_collections: [],
      notes: 'Consulta de seguimiento demo.',
    }
  }
  if (path === '/clinic/settlements') {
    return {
      totals: { collected: 9840, doctor_share: 4210, clinic_share: 5630 },
      rows: [
        { doctor_id: 202, doctor_name: 'Dra. Profesional Demo', specialty: 'Medicina general', consultations: 24, collected_payments: 2040, collected_insurance: 780, collected: 2820, commission_pct: 45, doctor_share: 1269, clinic_share: 1551, pending_collection: 180 },
        { doctor_id: 203, doctor_name: 'Dr. Odontología Demo', specialty: 'Odontología', consultations: 18, collected_payments: 3180, collected_insurance: 1120, collected: 4300, commission_pct: 40, doctor_share: 1720, clinic_share: 2580, pending_collection: 350 },
        { doctor_id: 204, doctor_name: 'Dra. Fisioterapia Demo', specialty: 'Fisioterapia', consultations: 22, collected_payments: 1920, collected_insurance: 800, collected: 2720, commission_pct: 45, doctor_share: 1221, clinic_share: 1499, pending_collection: 90 },
      ],
    }
  }
  if (path === '/clinic/subscription') {
    return {
      clinic: { status: 'active', trial_ends_at: null },
      plan: { name: 'Professional', custom_terms: false, monthly_price: 59, included_workstations: 2, doctors_limit: 3, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 14 },
      estimate: { month: new Date().toISOString().slice(0, 7), total_amount: 59, lines: [{ concept: 'Plan Professional', qty: 1, unit: 59, amount: 59 }] },
      billable_workstations: 2,
      licenses: { doctors: 3, admins: 2 },
      addons: [],
    }
  }
  if (path === '/clinic/billing/info') {
    return { gateway_live: false, card: { brand: 'Visa', last4: '4242', exp: '12/2028' }, company_name: 'Centro de Salud Demo', email: 'clinica.demo@example.test' }
  }
  if (path === '/clinic/billing/invoices') {
    return [{ id: 3001, name: 'KX-2026-0012', amount: 59, currency: 'EUR', status: 'paid', issued_at: '2026-12-01T10:00:00Z' }]
  }
  if (path === '/clinic/plans') {
    return [
      { id: 1, name: 'Starter', monthly_price: 29, included_workstations: 1, doctors_limit: 1, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 15, current: false },
      { id: 2, name: 'Professional', monthly_price: 59, included_workstations: 2, doctors_limit: 3, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 14, current: true },
      { id: 3, name: 'Business', monthly_price: 119, included_workstations: 4, doctors_limit: 6, included_users: 2, excess_workstation_price: 10, excess_doctor_price: 13, current: false },
    ]
  }
  if (path === '/financial/dashboard-stats') {
    return {
      consultations_this_month: 42,
      consultations_last_month: 36,
      no_show_rate_this_month: 5.2,
      no_show_rate_last_month: 6.4,
      revenue_this_month: 4320,
      active_patients_this_month: dossierPatients.length,
      new_patients_this_month: 8,
      avg_duration_minutes: 34,
      monthly_trend: [
        { month: '2026-07', completed: 24 }, { month: '2026-08', completed: 29 },
        { month: '2026-09', completed: 27 }, { month: '2026-10', completed: 34 },
        { month: '2026-11', completed: 36 }, { month: new Date().toISOString().slice(0, 7), completed: 42 },
      ],
    }
  }
  if (path === '/financial/summary') {
    return { total_revenue: 4320, pending_revenue: 400, completed_consultations: 42, pending_consultations: 4, monthly_revenue: [{ month: new Date().toISOString().slice(0, 7), consultation_count: 42, total_amount: 4320 }], patient_revenue: dossierPatients.slice(0, 8).map((patient, index) => ({ patient_id: patient.id, patient_name: patient.full_name, consultation_count: 1 + (index % 2), total_amount: 120 + index * 10 })) }
  }
  if (path === '/clinic/billing/summary') {
    const patientPending = dossierInvoices.reduce((total, invoice) => total + invoice.balance_due, 0)
    const insurerPending = dossierInsurerInvoices.reduce((total, invoice) => total + invoice.balance_due, 0)
    const collected = dossierInvoices.reduce((total, invoice) => total + invoice.collected_amount, 0)
      + dossierInsurerInvoices.reduce((total, invoice) => total + invoice.collected_amount, 0)
    const invoiced = dossierInvoices.reduce((total, invoice) => total + invoice.total, 0)
      + dossierInsurerInvoices.reduce((total, invoice) => total + invoice.total, 0)
    return { collected, pending: patientPending + insurerPending, outstanding: patientPending + insurerPending, invoiced, pending_insurers: insurerPending, pending_patients: patientPending, currency: 'EUR' }
  }
  if (path === '/billing/my-plan') {
    return { plan_name: 'Professional', status: 'active', price: 59, currency: 'EUR', addons: session.addons }
  }
  if (path === '/monitoring/metrics') {
    return { timestamp: '2026-12-12T10:00:00Z', consultations: { today: 12, completed_today: 9, this_week: 48, avg_duration_minutes: 30 }, users: { doctors: 3, patients: 126 }, clinics: { total: 1, active: 1 } }
  }
  if (path === '/monitoring/usage/summary') {
    return { period_days: 30, since: '2026-11-12', status_breakdown: { completed: 48 }, specialty_breakdown: { 'Medicina general': 48 } }
  }
  if (path === '/platform/overview') {
    return { month: new Date().toISOString().slice(0, 7), mrr: 59, active_clinics: 1, clinics: 1, seats: 4, addons_mrr: 0, unpaid: 0, rows: [], addon_revenue: [] }
  }
  if (path === '/platform/analytics') {
    return {
      summary: { current_mrr: 59, total_clinics: 1, total_users: 4 },
      plan_distribution: [{ plan_id: 2, plan_name: 'Professional', clinics: 1, monthly_price: 59 }],
      status_distribution: [{ status: 'active', clinics: 1 }],
      trial_conversion: { total_completed: 1, conversion_rate: 100 },
      signup_cohort: [{ month: new Date().toISOString().slice(0, 7), clinics: 1 }],
      top_clinics: [],
      top_addons: [],
      churn_metrics: [],
      mrr_trend: [{ month: new Date().toISOString().slice(0, 7), mrr: 59 }],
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
      plan_name: 'Professional',
      plan_id: 2,
      billable_workstations: 2,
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
  const requestedScreen = Cypress.expose('dossierScreen')
  const requestedSector = Cypress.expose('dossierSector')
  const allScreens = [...screens, ...sectorScreens]
  const requestedScreenIds = typeof requestedScreen === 'string'
    ? requestedScreen.split(',').map((screenId) => screenId.trim()).filter(Boolean)
    : []
  const screensToCapture = typeof requestedSector === 'string' && requestedSector.length > 0
    ? requestedSector === 'all'
      ? sectorScreens
      : sectorScreens.filter((screen) => screen.sector?.code === requestedSector)
    : requestedScreenIds.length === 1 && requestedScreenIds[0] === 'general'
      ? screens
    : requestedScreenIds.length > 0
      ? allScreens.filter((screen) => requestedScreenIds.includes(screen.id))
      : allScreens

  screensToCapture.forEach((screen) => {
    it(`captura ${screen.path}`, () => {
      const session = demoSession(screen.path, screen.sector)
      let customCapture = false
      cy.intercept('**/api/v1/**', (request) => {
        const requestUrl = new URL(request.url)
        const path = requestUrl.pathname.replace(/^\/api\/v1/, '').replace(/\/$/, '') || '/'
        if (path === '/auth/me') request.alias = 'dossierSession'
        request.reply({ statusCode: 200, body: responseFor(path, request.method, session, requestUrl.searchParams) })
      })

      cy.viewport(1440, 960)
      cy.visit(screen.path, {
        onBeforeLoad(window) {
          window.localStorage.clear()
          window.sessionStorage.clear()
          window.localStorage.setItem('access_token', 'synthetic-dossier-token')
          window.localStorage.setItem('refresh_token', 'synthetic-dossier-refresh')
          window.localStorage.setItem('auth_email', session.email)
          window.localStorage.setItem('telemed_workstation_id', 'synthetic-dossier-workstation')
          window.localStorage.setItem('cookies_ack', '1')
          if (screen.path.startsWith('/portal')) {
            window.localStorage.setItem('portal_token', 'synthetic-patient-portal-token')
          }
        },
      })
      if (screen.id.endsWith('/02-pacientes') || screen.id === '17-admin-patients' || screen.id === '42-doctor-patients') {
        cy.wait('@dossierSession')
        cy.wait('@dossierSession')
      }
      cy.get('body').should('be.visible')
      cy.get('.animate-spin').should('not.exist')
      if (screen.path.includes('dossier_focus=detail')) {
        if (screen.sector?.code === 'dental') {
          cy.contains('h2', 'Planes de tratamiento y presupuestos').should('be.visible')
          cy.get('[data-testid="dental-plan-801"]').scrollIntoView().should('be.visible')
          cy.screenshot(screen.id, { capture: 'viewport', overwrite: true, scale: false })
          customCapture = true
        }
        if (screen.sector?.code === 'nutrition' && screen.path.includes('tab=tanita')) {
          cy.get('[data-testid="tanita-trend-section"]').scrollIntoView().should('be.visible')
          cy.screenshot(screen.id, { capture: 'viewport', overwrite: true, scale: false })
          customCapture = true
        }
      }
      if (screen.id === '75-public-solutions') {
        cy.contains('h2', 'Soluciones por tipo de clínica').scrollIntoView()
      }
      if (screen.id === '76-public-pricing') {
        cy.contains('h2', 'Planes según el tamaño de tu equipo').scrollIntoView()
      }
      cy.window().its('innerWidth').should('eq', 1440)
      cy.window().its('innerHeight').should('eq', 960)
      if (screen.id.endsWith('/01-agenda')) {
        cy.get('[data-testid="agenda-week-calendar"]').should('be.visible')
        cy.contains('Paciente Demo 01').should('be.visible')
      }
      if (screen.id.endsWith('/02-pacientes')) {
        cy.get('.animate-spin').should('not.exist')
        cy.wait(200)
        cy.get('[data-testid="doctor-patient-search"]').should('be.visible').and('be.enabled')
        cy.get('[data-testid="doctor-patient-search"]').type('Paciente Demo', { delay: 75 })
        cy.contains('Paciente Demo 01').should('be.visible')
        cy.contains('Paciente Demo 30').should('be.visible')
      }
      if (screen.id === '17-admin-patients') {
        cy.get('.animate-spin').should('not.exist')
        cy.get('[data-testid="admin-patient-search"]').type('Paciente Demo')
        cy.contains('Paciente Demo 01').should('be.visible')
        cy.contains('Paciente Demo 30').should('be.visible')
      }
      if (screen.id === '18-admin-patient-detail' || screen.id === '43-doctor-patient-detail') {
        cy.contains('El email actual rebotó permanentemente.').should('be.visible')
      }
      if (screen.id === '57-patient-portal-home') {
        cy.contains('El email de tu cuenta no recibe mensajes.').should('be.visible')
      }
      if (screen.id === '15-admin-agenda' || screen.id === '41-doctor-agenda') {
        cy.get('[data-testid="agenda-week-calendar"]').should('be.visible')
        cy.contains('Paciente Demo 01').should('be.visible')
      }
      if (screen.id === '17-admin-patients') {
        cy.contains('Paciente Demo 01').should('be.visible')
        cy.contains('Paciente Demo 30').should('be.visible')
      }
      if (screen.id === '25-admin-cash-register') {
        cy.contains('Efectivo registrado').should('be.visible')
        cy.contains('Cierres recientes').should('be.visible')
        cy.contains('Caja cerrada').should('be.visible')
      }
      if (screen.id === '26-admin-insurance-collections') {
        cy.contains('Aseguradora Demo').should('be.visible')
        cy.contains('Mutua Modelo').should('be.visible')
      }
      if (screen.id === '27-admin-settlements') {
        cy.contains('Dra. Profesional Demo').should('be.visible')
        cy.contains('Dr. Odontología Demo').should('be.visible')
        cy.contains('Dra. Fisioterapia Demo').should('be.visible')
      }
      if (screen.id === '31-admin-specialty-profiles') {
        cy.contains('Medicina general').should('be.visible')
        cy.contains('Odontología').should('be.visible')
      }
      cy.document().then((document) => {
        document.querySelector('nextjs-portal')?.remove()
      })
      cy.get('[data-testid="public-language-selector"]').then(($selector) => $selector.remove())
      cy.wait(100)
      if (!customCapture) {
        cy.screenshot(screen.id, {
          capture: 'viewport',
          overwrite: true,
          scale: false,
        })
      }
    })
  })
})