'use client'

import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import { useI18n } from './i18n'

/** GET a JSON endpoint; `reload()` refetches. Pass null to skip. */
export function useLoad<T = any>(path: string | null) {
  useI18n()
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(!!path)

  const reload = useCallback(async () => {
    if (!path) return
    setLoading(true)
    try {
      setData(await api<T>(path))
      setError('')
    } catch (e: any) {
      setError(e.message || 'Error al cargar')
    } finally {
      setLoading(false)
    }
  }, [path])

  useEffect(() => {
    reload()
  }, [reload])

  return { data, error, loading, reload, setData }
}

/** Run a mutation with shared busy/error state. */
export function useAction() {
  useI18n()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const run = async <T,>(fn: () => Promise<T>): Promise<T | undefined> => {
    setBusy(true)
    setError('')
    try {
      return await fn()
    } catch (e: any) {
      setError(e.message || 'Error')
    } finally {
      setBusy(false)
    }
  }
  return { busy, error, run, setError }
}
