export type PreferredLanguage = 'es' | 'en'

export const PREFERRED_LANGUAGE_KEY = 'preferred_language'
export const EXPLICIT_LANGUAGE_SELECTION_KEY = 'preferred_language_selected'
export const DEFAULT_LANGUAGE: PreferredLanguage = 'es'

export function normalizeLanguage(value: unknown): PreferredLanguage {
  return value === 'en' ? 'en' : DEFAULT_LANGUAGE
}

export function getStoredLanguage(): PreferredLanguage {
  if (typeof window === 'undefined') return DEFAULT_LANGUAGE
  return normalizeLanguage(window.localStorage.getItem(PREFERRED_LANGUAGE_KEY))
}

export function hasExplicitLanguageSelection(): boolean {
  return typeof window !== 'undefined' && window.localStorage.getItem(EXPLICIT_LANGUAGE_SELECTION_KEY) === '1'
}

export function markExplicitLanguageSelection(): void {
  if (typeof window !== 'undefined') window.localStorage.setItem(EXPLICIT_LANGUAGE_SELECTION_KEY, '1')
}

export function clearExplicitLanguageSelection(): void {
  if (typeof window !== 'undefined') window.localStorage.removeItem(EXPLICIT_LANGUAGE_SELECTION_KEY)
}

export function getIntlLocale(language: PreferredLanguage = getStoredLanguage()): string {
  return language === 'en' ? 'en-GB' : 'es-ES'
}

export function formatRelativeTime(value: string | number | Date, language: PreferredLanguage = getStoredLanguage()): string {
  const timestamp = new Date(value).getTime()
  if (!Number.isFinite(timestamp)) return '—'
  const elapsedSeconds = Math.round((timestamp - Date.now()) / 1000)
  const relative = new Intl.RelativeTimeFormat(getIntlLocale(language), { numeric: 'auto', style: 'short' })
  if (Math.abs(elapsedSeconds) < 60) return relative.format(0, 'second')
  const elapsedMinutes = Math.round(elapsedSeconds / 60)
  if (Math.abs(elapsedMinutes) < 60) return relative.format(elapsedMinutes, 'minute')
  const elapsedHours = Math.round(elapsedMinutes / 60)
  if (Math.abs(elapsedHours) < 24) return relative.format(elapsedHours, 'hour')
  return relative.format(Math.round(elapsedHours / 24), 'day')
}