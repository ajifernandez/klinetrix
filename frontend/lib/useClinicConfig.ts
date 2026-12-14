'use client'

import { useMemo } from 'react'
import { isModuleEnabled, normalizeClinicType } from './clinic-config'
import type { Session } from './session'
import { useSession } from './session'
import { useClinicProfiles } from './useClinicProfiles'

function useClinicConfigValue(session: Session | null, loading: boolean) {
  const { profiles } = useClinicProfiles()
  return useMemo(() => {
    const clinicType = normalizeClinicType(session?.clinic?.clinic_type)
    const enabledModules = session?.clinic?.enabled_modules ?? []
    const profile = profiles.find((candidate) => candidate.code === clinicType)
    return {
      loading,
      clinicType,
      clinicSpecialties: session?.clinic?.clinic_specialties ?? [],
      enabledModules,
      profile,
      terminology: profile?.terminology ?? {
        practitioner: 'Profesional sanitario',
        appointment: 'Cita',
        workspace: 'Espacio clínico',
      },
      isEnabled: (module: string | string[]) =>
        isModuleEnabled(enabledModules, module),
    }
  }, [loading, profiles, session?.clinic?.clinic_type, session?.clinic?.clinic_specialties, session?.clinic?.enabled_modules])
}

export function useClinicConfig() {
  const { session, loading } = useSession()
  return useClinicConfigValue(session, loading)
}

export function useClinicConfigForSession(session: Session | null, loading: boolean) {
  return useClinicConfigValue(session, loading)
}