'use client'

import { useEffect, useState } from 'react'
import { getApiBase } from './api'
import { useI18n } from './i18n'
import type { ClinicProfile, ClinicProfileCatalog } from './clinic-config'

export function useClinicProfiles() {
  useI18n()
  const [profiles, setProfiles] = useState<ClinicProfile[]>([])
  const [moduleCatalog, setModuleCatalog] = useState<ClinicProfileCatalog['module_catalog']>({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetch(`${getApiBase()}/public/clinic-profiles`)
      .then((response) => {
        if (!response.ok) throw new Error('No se pudo cargar el catálogo de clínicas.')
        return response.json() as Promise<ClinicProfileCatalog>
      })
      .then((catalog) => {
        if (active) {
          setProfiles(catalog.profiles || [])
          setModuleCatalog(catalog.module_catalog || {})
        }
      })
      .catch((cause) => {
        if (active) setError(cause instanceof Error ? cause.message : 'No se pudo cargar el catálogo de clínicas.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [])

  return {
    profiles,
    moduleCatalog,
    availableProfiles: profiles.filter((profile) => profile.availability === 'available'),
    loading,
    error,
  }
}