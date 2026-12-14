export type ClinicType =
  | 'general_medicine'
  | 'dental'
  | 'physiotherapy'
  | 'aesthetic'
  | 'psychology'
  | 'podiatry'
  | 'ophthalmology'
  | 'polyclinic'

export type ClinicTerminology = {
  practitioner: string
  appointment: string
  workspace: string
}

export const CLINIC_TYPE_OPTIONS: {
  value: ClinicType
  label: string
  shortLabel: string
  description: string
}[] = [
  { value: 'general_medicine', label: 'Medicina general y especialidades médicas', shortLabel: 'Medicina', description: 'Agenda, historia clínica, recetas y facturación para consultas médicas.' },
  { value: 'dental', label: 'Clínica odontológica / dental', shortLabel: 'Odontología', description: 'Organiza sillones, profesionales, odontograma y planes de tratamiento.' },
  { value: 'physiotherapy', label: 'Fisioterapia, rehabilitación y osteopatía', shortLabel: 'Fisioterapia', description: 'Gestiona sesiones, bonos y evolución de pacientes.' },
  { value: 'aesthetic', label: 'Medicina estética y dermatología', shortLabel: 'Estética', description: 'Planifica tratamientos, paquetes y trazabilidad de productos.' },
  { value: 'psychology', label: 'Psicología, psiquiatría y salud mental', shortLabel: 'Psicología', description: 'Protege notas terapéuticas y organiza sesiones y bonos.' },
  { value: 'podiatry', label: 'Podología y biomecánica', shortLabel: 'Podología', description: 'Gestiona consultas, notas clínicas y biomecánica.' },
  { value: 'ophthalmology', label: 'Oftalmología y optometría', shortLabel: 'Oftalmología', description: 'Organiza consultas y registros de refracción y optometría.' },
  { value: 'polyclinic', label: 'Policlínica multidisciplinar', shortLabel: 'Policlínica', description: 'Combina profesionales, consultas, gabinetes y especialidades.' },
]

export const DEFAULT_MODULES_BY_CLINIC_TYPE: Record<ClinicType, string[]> = {
  general_medicine: ['agenda_by_practitioner', 'clinical_notes', 'prescriptions', 'standard_billing', 'whatsapp_reminders', 'digital_consents', 'multi_site'],
  dental: ['agenda_by_chair', 'odontogram', 'periodontogram', 'dental_treatment_plans', 'installment_billing', 'whatsapp_reminders', 'digital_consents', 'multi_site'],
  physiotherapy: ['agenda_by_practitioner', 'session_bonos', 'body_map', 'evolution_notes', 'standard_billing', 'whatsapp_reminders', 'digital_consents'],
  aesthetic: ['agenda_by_chair', 'before_after_photos', 'treatment_packages', 'batch_traceability', 'installment_billing', 'whatsapp_reminders', 'digital_consents'],
  psychology: ['agenda_by_practitioner', 'therapy_notes_encrypted', 'session_bonos', 'standard_billing', 'whatsapp_reminders', 'digital_consents'],
  podiatry: ['agenda_by_practitioner', 'podogram_biomechanics', 'clinical_notes', 'standard_billing', 'whatsapp_reminders', 'digital_consents'],
  ophthalmology: ['agenda_by_practitioner', 'refraction_optometry', 'clinical_notes', 'standard_billing', 'whatsapp_reminders', 'digital_consents'],
  polyclinic: ['agenda_by_practitioner', 'agenda_by_chair', 'clinical_notes', 'odontogram', 'session_bonos', 'installment_billing', 'whatsapp_reminders', 'digital_consents', 'multi_site'],
}

export const CLINIC_TERMINOLOGY: Record<ClinicType, ClinicTerminology> = {
  general_medicine: { practitioner: 'Médico / Especialista', appointment: 'Consulta', workspace: 'Consulta' },
  dental: { practitioner: 'Odontólogo', appointment: 'Cita', workspace: 'Gabinete / Sillón' },
  physiotherapy: { practitioner: 'Fisioterapeuta', appointment: 'Sesión', workspace: 'Gabinete' },
  aesthetic: { practitioner: 'Especialista', appointment: 'Tratamiento', workspace: 'Gabinete' },
  psychology: { practitioner: 'Profesional de salud mental', appointment: 'Sesión', workspace: 'Consulta' },
  podiatry: { practitioner: 'Podólogo', appointment: 'Consulta', workspace: 'Gabinete' },
  ophthalmology: { practitioner: 'Oftalmólogo / Optometrista', appointment: 'Consulta', workspace: 'Gabinete' },
  polyclinic: { practitioner: 'Profesional sanitario', appointment: 'Cita', workspace: 'Consulta / Gabinete' },
}

export const MODULE_LABELS: Record<string, string> = {
  agenda_by_practitioner: 'Agenda por profesional', agenda_by_chair: 'Agenda por gabinete/sillón',
  clinical_notes: 'Notas clínicas', prescriptions: 'Prescripciones', standard_billing: 'Facturación estándar',
  whatsapp_reminders: 'Recordatorios WhatsApp', digital_consents: 'Consentimientos digitales', multi_site: 'Varias sedes',
  odontogram: 'Odontograma', periodontogram: 'Periodontograma', dental_treatment_plans: 'Planes de tratamiento dental',
  installment_billing: 'Facturación fraccionada', session_bonos: 'Bonos de sesiones', body_map: 'Mapa corporal',
  evolution_notes: 'Notas de evolución', before_after_photos: 'Fotos de antes y después', treatment_packages: 'Paquetes de tratamientos',
  batch_traceability: 'Trazabilidad de lotes', therapy_notes_encrypted: 'Notas terapéuticas cifradas',
  podogram_biomechanics: 'Podograma y biomecánica', refraction_optometry: 'Refracción y optometría',
}

export const normalizeClinicType = (value?: string | null): ClinicType =>
  value && value in CLINIC_TERMINOLOGY ? value as ClinicType : 'general_medicine'

export function isModuleEnabled(
  enabledModules: string[] | undefined,
  clinicType: string | undefined,
  module: string | string[],
): boolean {
  const enabled = new Set(enabledModules ?? DEFAULT_MODULES_BY_CLINIC_TYPE[normalizeClinicType(clinicType)])
  return [module].flat().some((key) => enabled.has(key))
}