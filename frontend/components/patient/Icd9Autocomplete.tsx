'use client'

import { useState, useRef, useEffect, KeyboardEvent } from 'react'
import { ICD9_CODES, Icd9Code } from '@/lib/icd9'
import { IconSearch } from '@/components/ui/icons'

interface Icd9AutocompleteProps {
  value: string
  onChange: (value: string) => void
  placeholder?: string
  required?: boolean
}

export default function Icd9Autocomplete({
  value,
  onChange,
  placeholder = 'Buscar código ICD-9...',
  required = false,
}: Icd9AutocompleteProps) {
  const [query, setQuery] = useState(value)
  const [isOpen, setIsOpen] = useState(false)
  const [highlightedIndex, setHighlightedIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement>(null)
  const listRef = useRef<HTMLUListElement>(null)

  // Filter codes based on query
  const filtered = query.length >= 1
    ? ICD9_CODES.filter(
        (c) =>
          c.code.toLowerCase().includes(query.toLowerCase()) ||
          c.description.toLowerCase().includes(query.toLowerCase()) ||
          c.category.toLowerCase().includes(query.toLowerCase())
      ).slice(0, 20)
    : []

  // Reset highlighted index when results change
  useEffect(() => {
    setHighlightedIndex(0)
  }, [query])

  // Close dropdown when clicking outside
  useEffect(() => {
    function handleClickOutside(e: MouseEvent) {
      if (
        listRef.current &&
        !listRef.current.contains(e.target as Node) &&
        inputRef.current &&
        !inputRef.current.contains(e.target as Node)
      ) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  const handleSelect = (code: Icd9Code) => {
    const display = `${code.code} ${code.description}`
    setQuery(display)
    onChange(code.code)
    setIsOpen(false)
    inputRef.current?.focus()
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (!isOpen || filtered.length === 0) return

    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setHighlightedIndex((i) => Math.min(i + 1, filtered.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setHighlightedIndex((i) => Math.max(i - 1, 0))
    } else if (e.key === 'Enter') {
      e.preventDefault()
      if (filtered[highlightedIndex]) {
        handleSelect(filtered[highlightedIndex])
      }
    } else if (e.key === 'Escape') {
      setIsOpen(false)
    }
  }

  // Scroll highlighted item into view
  useEffect(() => {
    if (listRef.current) {
      const item = listRef.current.children[highlightedIndex] as HTMLElement
      item?.scrollIntoView({ block: 'nearest' })
    }
  }, [highlightedIndex])

  return (
    <div className="relative">
      <div className="relative">
        <IconSearch className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-surface-500 dark:text-surface-400" />
        <input
          ref={inputRef}
          type="text"
          value={query}
          onChange={(e) => {
            setQuery(e.target.value)
            setIsOpen(true)
          }}
          onFocus={() => setIsOpen(true)}
          onKeyDown={handleKeyDown}
          placeholder={placeholder}
          required={required}
          className="w-full pl-10 pr-4 py-2.5 border border-surface-200 rounded-lg bg-white text-sm text-surface-900 placeholder:text-surface-400 focus:outline-none focus:ring-2 focus:ring-brand-500 focus:border-transparent"
        />
      </div>

      {isOpen && filtered.length > 0 && (
        <ul
          ref={listRef}
          className="absolute z-50 w-full mt-1 bg-white border border-surface-200 rounded-lg shadow-lg max-h-60 overflow-y-auto"
        >
          {filtered.map((code, index) => (
            <li
              key={`${code.code}-${index}`}
              onClick={() => handleSelect(code)}
              className={`px-4 py-2.5 cursor-pointer text-sm transition-colors ${
                index === highlightedIndex
                  ? 'bg-brand-50 text-brand-700'
                  : 'text-surface-700 hover:bg-surface-50'
              }`}
            >
              <div className="flex items-start gap-2">
                <span className="font-mono font-semibold text-brand-600 shrink-0">
                  {code.code}
                </span>
                <span className="flex-1">{code.description}</span>
                <span className="text-xs text-surface-500 dark:text-surface-400 shrink-0 ml-2">
                  {code.category}
                </span>
              </div>
            </li>
          ))}
        </ul>
      )}

      {isOpen && query.length >= 1 && filtered.length === 0 && (
        <div className="absolute z-50 w-full mt-1 bg-white border border-surface-200 rounded-lg shadow-lg px-4 py-3 text-sm text-surface-500 dark:text-surface-400">
          No se encontraron códigos para "{query}"
        </div>
      )}
    </div>
  )
}
