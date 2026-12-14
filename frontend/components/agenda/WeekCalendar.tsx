'use client'

import { useMemo, useRef, useState } from 'react'

export type AgendaItem = {
  id: number; doctor_id: number; doctor_name: string | null; patient_id: number; patient_name: string | null
  patient_phone: string | null; start: string; end: string; duration: number; status: string; type: string
  specialty: string; reason: string | null; price: number | null; service_id: number | null
  payment_method: string | null; payment_reference: string | null; payment_status: string | null
  invoice_count?: number; invoice_collected_amount?: number; invoice_balance_due?: number
  chair_id?: number | null; location_id?: number | null
  remind_whatsapp: boolean; invoiced: boolean; room_url: string | null
}

const HOUR_PX = 64
const DAYS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom']
const PALETTE = [
  'bg-brand-100 border-brand-500 text-brand-900', 'bg-success-100 border-success-500 text-success-900',
  'bg-warning-100 border-warning-500 text-warning-900', 'bg-danger-100 border-danger-400 text-danger-900',
  'bg-surface-200 border-surface-500 text-surface-900',
]
const STATUS_RING: Record<string, string> = {
  cancelled: 'opacity-40 line-through', no_show: 'opacity-50', completed: 'opacity-70',
  waiting: 'ring-2 ring-warning-500', in_progress: 'ring-2 ring-success-500',
}

export const startOfWeek = (d: Date) => {
  const x = new Date(d)
  x.setHours(0, 0, 0, 0)
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7))
  return x
}
export const iso = (d: Date) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10)
const minutesOf = (s: string) => { const d = new Date(s); return d.getHours() * 60 + d.getMinutes() }
/** Extract the local date (YYYY-MM-DD) from a UTC-aware ISO string. */
const localDateOf = (s: string) => {
  const d = new Date(s)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** Lay overlapping appointments of one day side by side. */
function layout(items: AgendaItem[]) {
  const sorted = [...items].sort((a, b) => a.start.localeCompare(b.start))
  const out: { item: AgendaItem; col: number; cols: number }[] = []
  let group: typeof out = []
  let groupEnd = -1
  const flush = () => { const n = Math.max(1, ...group.map((g) => g.col + 1)); group.forEach((g) => (g.cols = n)); out.push(...group); group = [] }
  for (const it of sorted) {
    const s = minutesOf(it.start)
    if (s >= groupEnd) { flush(); groupEnd = -1 }
    const used = new Set(group.filter((g) => minutesOf(g.item.start) + g.item.duration > s).map((g) => g.col))
    let col = 0
    while (used.has(col)) col++
    group.push({ item: it, col, cols: 1 })
    groupEnd = Math.max(groupEnd, s + it.duration)
  }
  flush()
  return out
}

export type AgendaBlock = { id: number; doctor_id: number | null; start: string; end: string; reason: string | null }

type Props = {
  blocks?: AgendaBlock[]
  onBlock?: (b: AgendaBlock) => void
  weekStart: Date
  days?: number                       // 7 = week, 1 = day
  items: AgendaItem[]
  startHour: number
  endHour: number
  slotMinutes: number
  colorByDoctor?: boolean
  doctorIndex?: Record<number, number>
  onSlot: (date: string, time: string) => void
  onSelect: (item: AgendaItem) => void
  onMove: (item: AgendaItem, date: string, time: string) => void
}

export default function WeekCalendar({ blocks = [], onBlock, weekStart, days = 7, items, startHour, endHour, slotMinutes, colorByDoctor, doctorIndex = {}, onSlot, onSelect, onMove }: Props) {
  const hours = Array.from({ length: endHour - startHour }, (_, i) => startHour + i)
  const dayList = Array.from({ length: days }, (_, i) => { const d = new Date(weekStart); d.setDate(d.getDate() + i); return d })
  const todayIso = iso(new Date())
  const byDay = useMemo(() => {
    const m: Record<string, AgendaItem[]> = {}
    items.forEach((it) => { (m[localDateOf(it.start)] ||= []).push(it) })
    return m
  }, [items])
  const dragging = useRef<AgendaItem | null>(null)
  const [over, setOver] = useState<string | null>(null)
  const now = new Date()
  const nowTop = ((now.getHours() * 60 + now.getMinutes()) - startHour * 60) / 60 * HOUR_PX

  const timeAt = (e: React.MouseEvent | React.DragEvent, el: HTMLElement) => {
    const y = e.clientY - el.getBoundingClientRect().top
    const mins = Math.max(0, Math.floor(((y / HOUR_PX) * 60) / slotMinutes) * slotMinutes) + startHour * 60
    return `${String(Math.floor(mins / 60)).padStart(2, '0')}:${String(mins % 60).padStart(2, '0')}`
  }

  return (
    <div className="bg-white rounded-xl border border-surface-200 overflow-hidden">
      <div className="overflow-auto max-h-[calc(100vh-14rem)]">
        <div style={{ minWidth: days === 1 ? 360 : 860 }}>
          {/* header */}
          <div className="grid sticky top-0 z-20 bg-white border-b border-surface-200" style={{ gridTemplateColumns: `56px repeat(${days}, 1fr)` }}>
            <div />
            {dayList.map((d) => {
              const isToday = iso(d) === todayIso
              return (
                <div key={iso(d)} className="py-2 text-center border-l border-surface-100">
                  <div className="text-xs text-surface-500">{DAYS[(d.getDay() + 6) % 7]}</div>
                  <div className={`mx-auto mt-0.5 w-8 h-8 rounded-full flex items-center justify-center text-sm font-semibold ${isToday ? 'bg-brand-600 text-white' : 'text-surface-900'}`}>{d.getDate()}</div>
                </div>
              )
            })}
          </div>
          {/* body */}
          <div className="grid relative" style={{ gridTemplateColumns: `56px repeat(${days}, 1fr)` }}>
            <div>
              {hours.map((h) => (
                <div key={h} style={{ height: HOUR_PX }} className="flex items-start justify-end pr-2 text-[11px] text-surface-500 dark:text-surface-400">
                  <span className="-translate-y-1/2">{String(h).padStart(2, '0')}:00</span>
                </div>
              ))}
            </div>
            {dayList.map((d) => {
              const key = iso(d)
              const laid = layout(byDay[key] || [])
              return (
                <div
                  key={key}
                  className={`relative border-l border-surface-100 ${over === key ? 'bg-brand-50' : ''}`}
                  style={{ height: hours.length * HOUR_PX }}
                  onClick={(e) => { if (e.target === e.currentTarget || (e.target as HTMLElement).dataset.grid) onSlot(key, timeAt(e, e.currentTarget as HTMLElement)) }}
                  onDragOver={(e) => { e.preventDefault(); setOver(key) }}
                  onDragLeave={() => setOver(null)}
                  onDrop={(e) => { e.preventDefault(); setOver(null); if (dragging.current) onMove(dragging.current, key, timeAt(e, e.currentTarget as HTMLElement)); dragging.current = null }}
                >
                  {hours.map((h, i) => (
                    <div key={h} data-grid="1" style={{ top: i * HOUR_PX, height: HOUR_PX }} className="absolute inset-x-0 border-t border-surface-100">
                      <div data-grid="1" className="absolute inset-x-0 top-1/2 border-t border-dashed border-surface-100" />
                    </div>
                  ))}
                  {key === todayIso && nowTop > 0 && nowTop < hours.length * HOUR_PX && (
                    <div className="absolute inset-x-0 z-10 border-t-2 border-danger-500 pointer-events-none" style={{ top: nowTop }}>
                      <span className="absolute -left-1 -top-1.5 w-2.5 h-2.5 rounded-full bg-danger-500" />
                    </div>
                  )}
                  {blocks.filter((b) => localDateOf(b.start) <= key && localDateOf(b.end) >= key).map((b) => {
                    const dayStart = new Date(key + 'T00:00:00').getTime(), s = Math.max(new Date(b.start).getTime(), dayStart + startHour * 3600e3), e = Math.min(new Date(b.end).getTime(), dayStart + endHour * 3600e3)
                    if (e <= s) return null
                    return (
                      <div key={'b' + b.id} onClick={(ev) => { ev.stopPropagation(); onBlock?.(b) }} title={b.reason || 'Bloqueado'}
                        className="absolute inset-x-0 z-[5] cursor-pointer text-[10px] text-surface-500 px-1 overflow-hidden border-y border-surface-300"
                        style={{ top: ((s - dayStart) / 3600e3 - startHour) * HOUR_PX, height: ((e - s) / 3600e3) * HOUR_PX, background: 'repeating-linear-gradient(135deg,#f1f5f9,#f1f5f9 6px,#e2e8f0 6px,#e2e8f0 12px)' }}>
                        🔒 {b.reason || 'Bloqueado'}{b.doctor_id ? '' : ' (clínica)'}
                      </div>
                    )
                  })}
                  {laid.map(({ item, col, cols }) => {
                    const top = ((minutesOf(item.start) - startHour * 60) / 60) * HOUR_PX
                    const height = Math.max(22, (item.duration / 60) * HOUR_PX - 2)
                    const color = colorByDoctor ? PALETTE[(doctorIndex[item.doctor_id] ?? 0) % PALETTE.length] : PALETTE[item.type === 'phone' ? 2 : 1]
                    return (
                      <button
                        key={item.id}
                        draggable={item.status !== 'completed'}
                        onDragStart={() => { dragging.current = item }}
                        onClick={(e) => { e.stopPropagation(); onSelect(item) }}
                        className={`absolute z-10 text-left rounded-md border-l-4 px-1.5 py-0.5 overflow-hidden text-[11px] leading-tight shadow-sm hover:shadow-md cursor-pointer ${color} ${STATUS_RING[item.status] || ''}`}
                        style={{ top, height, left: `calc(${(col / cols) * 100}% + 2px)`, width: `calc(${100 / cols}% - 4px)` }}
                        title={`${item.patient_name} · ${item.doctor_name}`}
                      >
                        <div className="font-semibold truncate flex items-center gap-1">
                          {new Date(item.start).toTimeString().slice(0, 5)} {item.patient_name}
                          {item.remind_whatsapp && <span title="Recordatorio WhatsApp">💬</span>}
                          {item.invoiced && <span title="Facturada">€</span>}
                        </div>
                        {height > 36 && <div className="truncate opacity-80">{item.reason || item.specialty}</div>}
                      </button>
                    )
                  })}
                </div>
              )
            })}
          </div>
        </div>
      </div>
    </div>
  )
}
