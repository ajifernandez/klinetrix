'use client'

import { useEffect, useRef, useState } from 'react'
import { Button, Modal } from './components'
import { useI18n } from '@/lib/i18n'

type Req = { message: string; confirmLabel: string; cancellable: boolean; resolve: (ok: boolean) => void }

let push: ((r: Req) => void) | null = null

function ask(message: string, confirmLabel: string, cancellable: boolean): Promise<boolean> {
  // <ConfirmHost/> not mounted (tests, early render): fall back to the native dialogs
  if (!push) return Promise.resolve(cancellable ? window.confirm(message) : (window.alert(message), true))
  return new Promise((resolve) => push!({ message, confirmLabel, cancellable, resolve }))
}

/** Accessible replacement for window.confirm: `if (!(await confirmDialog('¿Seguro?'))) return` */
export const confirmDialog = (message: string) => ask(message, 'Confirmar', true)
/** Accessible replacement for window.alert */
export const alertDialog = (message: string) => ask(message, 'Entendido', false).then(() => undefined)

/** Mount once (root layout). */
export function ConfirmHost() {
  const { t } = useI18n()
  const [req, setReq] = useState<Req | null>(null)
  const current = useRef<Req | null>(null)

  useEffect(() => {
    push = (r) => {
      current.current?.resolve(false)  // a newer dialog replaces the pending one
      current.current = r
      setReq(r)
    }
    return () => { push = null }
  }, [])

  const close = (ok: boolean) => {
    current.current?.resolve(ok)
    current.current = null
    setReq(null)
  }

  return (
    <Modal open={!!req} onClose={() => close(false)} title={req?.cancellable ? 'Confirmar acción' : 'Aviso'} size="sm">
      <p className="text-sm text-surface-700 dark:text-surface-300">{req ? t(req.message) : ''}</p>
      <div className="mt-5 flex justify-end gap-2">
        {req?.cancellable && <Button variant="secondary" onClick={() => close(false)}>Cancelar</Button>}
        <Button onClick={() => close(true)}>{req?.confirmLabel}</Button>
      </div>
    </Modal>
  )
}
