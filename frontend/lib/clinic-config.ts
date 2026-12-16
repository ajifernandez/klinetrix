export type ClinicType = string

export type ClinicAvailability = 'available' | 'pilot' | 'planned' | 'retired'

export type ClinicTerminology = {
  practitioner: string
  appointment: string
  workspace: string
}

export type ClinicProfile = {
  code: ClinicType
  label: string
  short_label: string
  description: string
  specialties: string[]
  availability: ClinicAvailability
  default_modules: string[]
  terminology: ClinicTerminology
}

export type ClinicProfileCatalog = {
  profiles: ClinicProfile[]
  module_catalog: Record<string, { code: string; label: string; availability: ClinicAvailability }>
}

export const normalizeClinicType = (value?: string | null): ClinicType =>
  value || 'general_medicine'

export function toggleClinicProfile(
  selected: ClinicType[],
  profile: ClinicType,
  checked: boolean,
): ClinicType[] {
  if (profile === 'polyclinic') {
    return checked ? ['polyclinic'] : selected.filter((item) => item !== 'polyclinic')
  }
  const disciplines = selected.filter((item) => item !== 'polyclinic' && item !== profile)
  return checked ? [...disciplines, profile] : disciplines
}

export const clinicTypeForSelection = (selected: ClinicType[]): ClinicType =>
  selected.length > 1 ? 'polyclinic' : selected[0] || 'general_medicine'

export function isModuleEnabled(
  enabledModules: string[] | undefined,
  module: string | string[],
): boolean {
  const enabled = new Set(enabledModules ?? [])
  return [module].flat().some((key) => enabled.has(key))
}