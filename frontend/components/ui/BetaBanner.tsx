'use client'

import { useI18n } from '@/lib/i18n'

export default function BetaBanner() {
  const { t } = useI18n()

  return (
    <div
      role="note"
      className="border-b border-amber-300 bg-amber-50 px-4 py-2 text-center text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-100"
    >
      {t('Klinetrix está en fase beta. Utiliza únicamente datos sintéticos; no introduzcas datos reales de pacientes.')}
    </div>
  )
}