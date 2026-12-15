'use client'

import { useI18n } from '@/lib/i18n'

export default function LanguageSelector({ className = '' }: { className?: string }) {
  const { language, setLanguage, t } = useI18n()

  return (
    <select
      aria-label={t('Idioma')}
      value={language}
      onChange={(event) => setLanguage(event.target.value === 'en' ? 'en' : 'es')}
      className={`rounded-lg border border-surface-300 dark:border-surface-700 bg-white dark:bg-surface-800 px-2 py-2 text-xs text-surface-700 dark:text-surface-200 ${className}`}
    >
      <option value="es">{t('Español')}</option>
      <option value="en">{t('English')}</option>
    </select>
  )
}