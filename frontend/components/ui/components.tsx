'use client'

import React, { useEffect, useId, useRef } from 'react'
import { localizeNode, useI18n } from '@/lib/i18n'

// ─── Button ────────────────────────────────────────────────────────────────

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'success'

interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant
  size?: 'sm' | 'md' | 'lg'
  children: React.ReactNode
}

export function Button({
  variant = 'primary',
  size = 'md',
  className = '',
  children,
  ...props
}: ButtonProps) {
  const { t } = useI18n()
  const base = 'inline-flex items-center justify-center gap-2 font-medium rounded-lg transition-colors focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed'

  const variantClasses: Record<ButtonVariant, string> = {
    primary: 'bg-brand-600 text-white hover:bg-brand-700 focus:ring-brand-500',
    secondary: 'bg-white dark:bg-surface-800 text-surface-700 dark:text-surface-200 border border-surface-300 dark:border-surface-600 hover:bg-surface-50 dark:hover:bg-surface-700 focus:ring-brand-500',
    ghost: 'text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-700 hover:text-surface-900 dark:hover:text-surface-100 focus:ring-surface-500',
    danger: 'bg-danger-600 text-white hover:bg-danger-700 focus:ring-danger-500',
    success: 'bg-success-600 text-white hover:bg-success-700 focus:ring-success-500',
  }

  const sizeClasses: Record<string, string> = {
    sm: 'px-3 py-1.5 text-xs',
    md: 'px-4 py-2 text-sm',
    lg: 'px-6 py-3 text-sm',
  }

  return (
    <button
      className={`${base} ${variantClasses[variant]} ${sizeClasses[size]} ${className}`}
      {...props}
    >
      {localizeNode(children, t)}
    </button>
  )
}

// ─── Badge ─────────────────────────────────────────────────────────────────

type BadgeVariant = 'success' | 'warning' | 'danger' | 'info' | 'neutral'

interface BadgeProps {
  variant?: BadgeVariant
  children: React.ReactNode
  className?: string
}

export function Badge({ variant = 'neutral', children, className = '' }: BadgeProps) {
  const { t } = useI18n()
  const variantClasses: Record<BadgeVariant, string> = {
    success: 'bg-success-50 dark:bg-success-900/30 text-success-700 dark:text-success-300 ring-success-600/20 dark:ring-success-500/20',
    warning: 'bg-warning-50 dark:bg-warning-900/30 text-warning-700 dark:text-warning-300 ring-warning-600/20 dark:ring-warning-500/20',
    danger: 'bg-danger-50 dark:bg-danger-900/30 text-danger-700 dark:text-danger-300 ring-danger-600/20 dark:ring-danger-500/20',
    info: 'bg-brand-50 dark:bg-brand-900/30 text-brand-700 dark:text-brand-300 ring-brand-600/20 dark:ring-brand-500/20',
    neutral: 'bg-surface-100 dark:bg-surface-700 text-surface-700 dark:text-surface-300 ring-surface-500/10 dark:ring-surface-500/20',
  }

  return (
    <span
      className={`inline-flex items-center rounded-md px-2 py-1 text-xs font-medium ring-1 ring-inset ${variantClasses[variant]} ${className}`}
    >
      {localizeNode(children, t)}
    </span>
  )
}

// ─── Card ──────────────────────────────────────────────────────────────────

interface CardProps {
  children: React.ReactNode
  className?: string
  padding?: boolean
}

export function Card({ children, className = '', padding = true }: CardProps) {
  const { t } = useI18n()
  return (
    <div className={`bg-white dark:bg-surface-800 rounded-xl border border-surface-200 dark:border-surface-700 shadow-sm ${padding ? 'p-6' : ''} ${className}`}>
      {localizeNode(children, t)}
    </div>
  )
}

// ─── StatCard ──────────────────────────────────────────────────────────────

interface StatCardProps {
  label: string
  value: string | number
  icon?: React.ReactNode
  trend?: { value: number; label: string }
  color?: 'brand' | 'success' | 'warning' | 'danger'
}

export function StatCard({ label, value, icon, trend, color = 'brand' }: StatCardProps) {
  const { t } = useI18n()
  const colorMap: Record<string, { icon: string; trend: string; bg: string }> = {
    brand: { icon: 'text-brand-600', trend: 'text-brand-600', bg: 'bg-brand-50' },
    success: { icon: 'text-success-600', trend: 'text-success-600', bg: 'bg-success-50' },
    warning: { icon: 'text-warning-600', trend: 'text-warning-600', bg: 'bg-warning-50' },
    danger: { icon: 'text-danger-600', trend: 'text-danger-600', bg: 'bg-danger-50' },
  }

  return (
    <Card>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-surface-500 dark:text-surface-400">{t(label)}</p>
          <p className="text-2xl font-semibold text-surface-900 dark:text-surface-100 mt-1">{value}</p>
          {trend && (
            <p className={`text-xs mt-2 ${colorMap[color].trend}`}>
              {trend.value > 0 ? '↑ ' : trend.value < 0 ? '↓ ' : ''}{t(trend.label)}
            </p>
          )}
        </div>
        {icon && (
          <div className={`w-10 h-10 rounded-lg ${colorMap[color].bg} flex items-center justify-center ${colorMap[color].icon}`}>
            {icon}
          </div>
        )}
      </div>
    </Card>
  )
}

// ─── Alert ─────────────────────────────────────────────────────────────────

type AlertVariant = 'info' | 'success' | 'warning' | 'error'

interface AlertProps {
  variant?: AlertVariant
  children: React.ReactNode
  className?: string
}

export function Alert({ variant = 'info', children, className = '' }: AlertProps) {
  const { t } = useI18n()
  const variantClasses: Record<AlertVariant, string> = {
    info: 'bg-brand-50 dark:bg-brand-900/30 border-brand-200 dark:border-brand-800 text-brand-800 dark:text-brand-200',
    success: 'bg-success-50 dark:bg-success-900/30 border-success-200 dark:border-success-800 text-success-800 dark:text-success-200',
    warning: 'bg-warning-50 dark:bg-warning-900/30 border-warning-200 dark:border-warning-800 text-warning-800 dark:text-warning-200',
    error: 'bg-danger-50 dark:bg-danger-900/30 border-danger-200 dark:border-danger-800 text-danger-800 dark:text-danger-200',
  }

  return (
    <div className={`border rounded-lg px-4 py-3 text-sm ${variantClasses[variant]} ${className}`}>
      {localizeNode(children, t)}
    </div>
  )
}

// ─── Input ─────────────────────────────────────────────────────────────────

interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: string
  error?: string
}

export function Input({ label, error, className = '', ...props }: InputProps) {
  const { t } = useI18n()
  const autoId = useId()
  const id = props.id ?? autoId
  const errId = error ? `${id}-error` : undefined
  return (
    <div className="w-full">
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
          {t(label)}
        </label>
      )}
      <input
        {...props}
        id={id}
        placeholder={props.placeholder ? t(props.placeholder) : undefined}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={[props['aria-describedby'], errId].filter(Boolean).join(' ') || undefined}
        className={`w-full px-3 py-2 border rounded-lg text-sm bg-white dark:bg-surface-900 text-surface-900 dark:text-surface-100 transition-colors focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 ${
          error ? 'border-danger-300 dark:border-danger-700' : 'border-surface-300 dark:border-surface-600'
        } ${className}`}
      />
      {error && (
        <p id={errId} role="alert" className="mt-1 text-xs text-danger-600 dark:text-danger-400">{t(error)}</p>
      )}
    </div>
  )
}

// ─── Select ────────────────────────────────────────────────────────────────

interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: string
  options: { value: string; label: string }[]
  error?: string
}

export function Select({ label, options, error, className = '', ...props }: SelectProps) {
  const { t } = useI18n()
  const autoId = useId()
  const id = props.id ?? autoId
  const errId = error ? `${id}-error` : undefined
  return (
    <div className="w-full">
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
          {t(label)}
        </label>
      )}
      <select
        {...props}
        id={id}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={[props['aria-describedby'], errId].filter(Boolean).join(' ') || undefined}
        className={`w-full px-3 py-2 border rounded-lg text-sm bg-white dark:bg-surface-900 text-surface-900 dark:text-surface-100 transition-colors focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 ${
          error ? 'border-danger-300 dark:border-danger-700' : 'border-surface-300 dark:border-surface-600'
        } ${className}`}
      >
        {options.map((opt) => (
          <option key={opt.value} value={opt.value}>
            {t(opt.label)}
          </option>
        ))}
      </select>
      {error && (
        <p id={errId} role="alert" className="mt-1 text-xs text-danger-600">{t(error)}</p>
      )}
    </div>
  )
}

// ─── Textarea ──────────────────────────────────────────────────────────────

interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: string
  error?: string
}

export function Textarea({ label, error, className = '', ...props }: TextareaProps) {
  const { t } = useI18n()
  const autoId = useId()
  const id = props.id ?? autoId
  const errId = error ? `${id}-error` : undefined
  return (
    <div className="w-full">
      {label && (
        <label htmlFor={id} className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1.5">
          {t(label)}
        </label>
      )}
      <textarea
        {...props}
        id={id}
        placeholder={props.placeholder ? t(props.placeholder) : undefined}
        aria-invalid={error ? true : props['aria-invalid']}
        aria-describedby={[props['aria-describedby'], errId].filter(Boolean).join(' ') || undefined}
        className={`w-full px-3 py-2 border rounded-lg text-sm bg-white dark:bg-surface-900 text-surface-900 dark:text-surface-100 transition-colors focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500 ${
          error ? 'border-danger-300 dark:border-danger-700' : 'border-surface-300 dark:border-surface-600'
        } ${className}`}
      />
      {error && (
        <p id={errId} role="alert" className="mt-1 text-xs text-danger-600 dark:text-danger-400">{t(error)}</p>
      )}
    </div>
  )
}

// ─── EmptyState ────────────────────────────────────────────────────────────

interface EmptyStateProps {
  title: string
  description?: string
  action?: React.ReactNode
}

export function EmptyState({ title, description, action }: EmptyStateProps) {
  const { t } = useI18n()
  return (
    <div className="flex flex-col items-center justify-center py-12 text-center">
      <div className="w-12 h-12 rounded-full bg-surface-100 dark:bg-surface-700 flex items-center justify-center mb-4">
        <svg className="w-6 h-6 text-surface-400 dark:text-surface-500" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <circle cx="12" cy="12" r="10" />
          <line x1="8" y1="12" x2="16" y2="12" />
        </svg>
      </div>
      <h3 className="text-sm font-medium text-surface-900 dark:text-surface-100">{t(title)}</h3>
      {description && <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">{t(description)}</p>}
      {action && <div className="mt-4">{localizeNode(action, t)}</div>}
    </div>
  )
}

// ─── ProgressBar ───────────────────────────────────────────────────────────

interface ProgressBarProps {
  value: number
  max: number
  color?: 'success' | 'warning' | 'danger'
  showLabel?: boolean
}

export function ProgressBar({ value, max, color = 'success', showLabel = true }: ProgressBarProps) {
  const percentage = max === 0 ? 0 : Math.min(100, (value / max) * 100)

  const colorClasses: Record<string, string> = {
    success: 'bg-success-500',
    warning: 'bg-warning-500',
    danger: 'bg-danger-500',
  }

  return (
    <div className="w-full">
      {showLabel && (
        <div className="flex justify-between text-xs text-surface-500 dark:text-surface-400 mb-1">
          <span>{value} / {max}</span>
          <span>{Math.round(percentage)}%</span>
        </div>
      )}
      <div className="w-full bg-surface-200 dark:bg-surface-700 rounded-full h-2">
        <div
          className={`h-2 rounded-full transition-all ${colorClasses[color]}`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  )
}

// ─── Modal ─────────────────────────────────────────────────────────────────

interface ModalProps {
  open: boolean
  onClose: () => void
  title: string
  children: React.ReactNode
  size?: 'sm' | 'md' | 'lg' | 'xl'
}

const MODAL_SIZES = { sm: 'max-w-sm', md: 'max-w-lg', lg: 'max-w-2xl', xl: 'max-w-4xl' }

const FOCUSABLE = 'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])'

export function Modal({ open, onClose, title, children, size = 'md' }: ModalProps) {
  const { t } = useI18n()
  const titleId = useId()
  const panelRef = useRef<HTMLDivElement>(null)
  const onCloseRef = useRef(onClose)

  useEffect(() => {
    onCloseRef.current = onClose
  }, [onClose])

  useEffect(() => {
    if (!open) return
    const previous = document.activeElement as HTMLElement | null
    const panel = panelRef.current
    // focus the first control inside the body (falls back to the panel) and trap Tab within the dialog
    const first = panel?.querySelector<HTMLElement>('[data-autofocus],input,select,textarea') || panel?.querySelector<HTMLElement>(FOCUSABLE)
    ;(first || panel)?.focus()
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') { onCloseRef.current(); return }
      if (e.key !== 'Tab' || !panel) return
      const items = Array.from(panel.querySelectorAll<HTMLElement>(FOCUSABLE))
      if (!items.length) { e.preventDefault(); return }
      const firstEl = items[0], lastEl = items[items.length - 1]
      if (e.shiftKey && document.activeElement === firstEl) { e.preventDefault(); lastEl.focus() }
      else if (!e.shiftKey && document.activeElement === lastEl) { e.preventDefault(); firstEl.focus() }
    }
    window.addEventListener('keydown', handler)
    return () => {
      window.removeEventListener('keydown', handler)
      previous?.focus?.()  // give focus back to whatever opened the dialog
    }
  }, [open])

  if (!open) return null

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center" role="dialog" aria-modal="true" aria-labelledby={titleId}>
      <div
        className="fixed inset-0 bg-surface-900/60 dark:bg-black/70 backdrop-blur-sm transition-opacity"
        onClick={onClose}
      />
      <div ref={panelRef} tabIndex={-1} className={`relative bg-white dark:bg-surface-800 rounded-xl shadow-2xl border border-surface-200 dark:border-surface-700 w-full ${MODAL_SIZES[size]} mx-4 max-h-[90vh] flex flex-col outline-none`}>
        <div className="flex items-center justify-between px-6 py-4 border-b border-surface-200 dark:border-surface-700">
          <h2 id={titleId} className="text-base font-semibold text-surface-900 dark:text-surface-100">{t(title)}</h2>
          <button
            onClick={onClose}
            aria-label={t('Cerrar')}
            className="text-surface-500 hover:text-surface-700 dark:hover:text-surface-200 transition-colors p-1 rounded-md hover:bg-surface-100 dark:hover:bg-surface-700"
          >
            <svg className="w-5 h-5" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <line x1="18" y1="6" x2="6" y2="18" />
              <line x1="6" y1="6" x2="18" y2="18" />
            </svg>
          </button>
        </div>
        <div className="px-6 py-4 overflow-y-auto">{localizeNode(children, t)}</div>
      </div>
    </div>
  )
}

// ─── Spinner ───────────────────────────────────────────────────────────────

export function Spinner({ label }: { label?: string }) {
  const { t } = useI18n()
  return (
    <div className="flex items-center justify-center gap-3 py-12 text-sm text-surface-500 dark:text-surface-400">
      <div className="animate-spin rounded-full h-5 w-5 border-2 border-brand-600 border-t-transparent" />
      {label ? t(label) : null}
    </div>
  )
}

// ─── Toggle ────────────────────────────────────────────────────────────────

export function Toggle({ checked, onChange, disabled, label }: { checked: boolean; onChange: (v: boolean) => void; disabled?: boolean; label?: string }) {
  const { t } = useI18n()
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label ? t(label) : undefined}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={`relative inline-flex h-6 w-11 flex-shrink-0 rounded-full transition-colors focus:outline-none focus:ring-2 focus:ring-brand-500 focus:ring-offset-2 dark:focus:ring-offset-surface-800 disabled:opacity-50 ${checked ? 'bg-brand-600' : 'bg-surface-300 dark:bg-surface-600'}`}
    >
      <span className={`inline-block h-5 w-5 mt-0.5 rounded-full bg-white shadow transition-transform ${checked ? 'translate-x-[22px]' : 'translate-x-0.5'}`} />
    </button>
  )
}

// ─── Table ─────────────────────────────────────────────────────────────────

export function Table({ head, children, empty }: { head: (string | { label: string; right?: boolean; center?: boolean })[]; children: React.ReactNode; empty?: React.ReactNode }) {
  const { t } = useI18n()
  const rows = React.Children.count(children)
  if (!rows && empty) return <>{empty}</>
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-surface-200 dark:border-surface-700">
            {head.map((h, i) => {
              const o = typeof h === 'string' ? { label: h } : h
              return (
                <th key={i} className={`py-3 px-4 font-medium text-surface-500 dark:text-surface-400 ${(o as any).right ? 'text-right' : (o as any).center ? 'text-center' : 'text-left'}`}>
                  {t(o.label)}
                </th>
              )
            })}
          </tr>
        </thead>
        <tbody>{localizeNode(children, t)}</tbody>
      </table>
    </div>
  )
}

export const Tr = ({ children, onClick }: { children: React.ReactNode; onClick?: () => void }) => {
  const { t } = useI18n()
  return <tr onClick={onClick} className={`border-b border-surface-100 dark:border-surface-700 hover:bg-surface-50 dark:hover:bg-surface-700/50 ${onClick ? 'cursor-pointer' : ''}`}>{localizeNode(children, t)}</tr>
}
export const Td = ({ children, right, center, className = '' }: { children?: React.ReactNode; right?: boolean; center?: boolean; className?: string }) => {
  const { t } = useI18n()
  return <td className={`py-3 px-4 text-surface-700 dark:text-surface-300 ${right ? 'text-right' : center ? 'text-center' : ''} ${className}`}>{localizeNode(children, t)}</td>
}

// ─── Status badges (shared vocabulary across all screens) ──────────────────

const STATUS: Record<string, [BadgeVariant, string]> = {
  paid: ['success', 'Cobrada'], issued: ['warning', 'Pendiente'], cancelled: ['neutral', 'Anulada'],
  completed: ['success', 'Completado'], pending: ['warning', 'Pendiente'], processing: ['info', 'Procesando'],
  failed: ['danger', 'Fallido'], refunded: ['neutral', 'Reembolsado'],
  confirmed: ['info', 'Confirmada'], waiting: ['warning', 'En espera'], in_progress: ['info', 'En curso'],
  no_show: ['danger', 'No asistió'], active: ['success', 'Activa'], suspended: ['danger', 'Suspendida'],
  trial: ['warning', 'Prueba'], lost: ['danger', 'Impagada'], draft: ['neutral', 'Borrador'], sent: ['info', 'Enviada'], overdue: ['danger', 'Vencida'],
  scheduled: ['info', 'Programada'],
}

const CONSULTATION_TYPE_LABELS: Record<string, string> = {
  in_person: 'Presencial',
  phone: 'Teléfono',
  video: 'Cita interna',
}

export function consultationTypeLabel(type: string | undefined) {
  return type ? (CONSULTATION_TYPE_LABELS[type] || type) : 'Consulta médica'
}

export function StatusBadge({ status }: { status: string }) {
  const { t } = useI18n()
  const [variant, label] = STATUS[status] || ['neutral', status]
  return <Badge variant={variant}>{t(label)}</Badge>
}

// ─── Field helpers ─────────────────────────────────────────────────────────

export function Field({ label, children, hint }: { label: string; children: React.ReactNode; hint?: string }) {
  const { t } = useI18n()
  return (
    <label className="block">
      <span className="block text-sm font-medium text-surface-700 mb-1.5">{t(label)}</span>
      {localizeNode(children, t)}
      {hint && <span className="block mt-1 text-xs text-surface-500">{t(hint)}</span>}
    </label>
  )
}

export const inputCls = 'w-full px-3 py-2 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500'
