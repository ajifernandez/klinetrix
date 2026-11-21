'use client'

import { useEffect, useMemo, useRef, useState } from 'react'

export type ComboOption = { value: string; label: string; sub?: string }

// strips combining accents (U+0300..U+036F) so «maria» finds «María»
const ACCENTS = new RegExp('[' + String.fromCharCode(0x300) + '-' + String.fromCharCode(0x36f) + ']', 'g')
const norm = (s: string) => s.normalize('NFD').replace(ACCENTS, '').toLowerCase()

/** Searchable select (type to filter, arrows + Enter, accent-insensitive). */
export default function Combobox({ label, options, value, onChange, placeholder = 'Buscar…', emptyLabel, className = '' }: {
  label?: string; options: ComboOption[]; value: string; onChange: (v: string) => void; placeholder?: string; emptyLabel?: string; className?: string
}) {
  const [open, setOpen] = useState(false)
  const [q, setQ] = useState('')
  const [hi, setHi] = useState(0)
  const box = useRef<HTMLDivElement>(null)
  const selected = options.find((o) => o.value === value)

  useEffect(() => {
    const close = (e: MouseEvent) => { if (!box.current?.contains(e.target as Node)) { setOpen(false); setQ('') } }
    document.addEventListener('mousedown', close)
    return () => document.removeEventListener('mousedown', close)
  }, [])

  const list = useMemo(() => {
    const t = norm(q.trim())
    const base = t ? options.filter((o) => norm(`${o.label} ${o.sub || ''}`).includes(t)) : options
    return base.slice(0, 50)
  }, [options, q])
  const all: ComboOption[] = emptyLabel ? [{ value: '', label: emptyLabel }, ...list] : list

  const pick = (v: string) => { onChange(v); setOpen(false); setQ('') }
  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === 'ArrowDown') { e.preventDefault(); setOpen(true); setHi((h) => Math.min(h + 1, all.length - 1)) }
    else if (e.key === 'ArrowUp') { e.preventDefault(); setHi((h) => Math.max(h - 1, 0)) }
    else if (e.key === 'Enter' && open && all[hi]) { e.preventDefault(); pick(all[hi].value) }
    else if (e.key === 'Escape') { setOpen(false); setQ('') }
  }

  return (
    <div className={`relative ${className}`} ref={box}>
      {label && <span className="block text-sm font-medium text-surface-700 mb-1.5">{label}</span>}
      <input
        value={open ? q : selected?.label || ''}
        placeholder={selected?.label || placeholder}
        onFocus={() => { setOpen(true); setHi(0) }}
        onChange={(e) => { setQ(e.target.value); setOpen(true); setHi(0) }}
        onKeyDown={onKey}
        className="w-full px-3 py-2 border border-surface-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-brand-500"
      />
      {value && (
        <button type="button" aria-label="Limpiar" onClick={() => pick('')} className="absolute right-2 bottom-2 text-surface-400 hover:text-surface-700 text-lg leading-none">×</button>
      )}
      {open && (
        <ul className="absolute z-50 mt-1 w-full max-h-64 overflow-auto bg-white border border-surface-200 rounded-lg shadow-lg text-sm">
          {all.length === 0 && <li className="px-3 py-2 text-surface-500">Sin resultados</li>}
          {all.map((o, i) => (
            <li key={o.value || '_all'} onMouseDown={(e) => { e.preventDefault(); pick(o.value) }} onMouseEnter={() => setHi(i)}
              className={`px-3 py-2 cursor-pointer ${i === hi ? 'bg-brand-50' : ''} ${o.value === value ? 'font-medium text-brand-700' : 'text-surface-800'}`}>
              {o.label}{o.sub && <span className="block text-xs text-surface-500">{o.sub}</span>}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
