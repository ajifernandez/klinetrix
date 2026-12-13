'use client'

import { useMemo } from 'react'
import {
  CLINIC_TERMINOLOGY,
  DEFAULT_MODULES_BY_CLINIC_TYPE,
  isModuleEnabled,
  normalizeClinicType,
} from './clinic-config'
import { useSession } from './session'

export function useClinicConfig() {
  const { session, loading } = useSession()
  return useMemo(() => {
    const clinicType = normalizeClinicType(session?.clinic?.clinic_type)
    const enabledModules = session?.clinic?.enabled_modules ?? DEFAULT_MODULES_BY_CLINIC_TYPE[clinicType]
    return {
      loading,
      clinicType,
      enabledModules,
      terminology: CLINIC_TERMINOLOGY[clinicType],
      isEnabled: (module: string | string[]) =>
        isModuleEnabled(enabledModules, clinicType, module),
    }
  }, [loading, session?.clinic?.clinic_type, session?.clinic?.enabled_modules])
}