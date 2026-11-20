'use client'

import { useEffect, useRef, useState } from 'react'
import { Button } from './components'

/** Draw-with-finger/mouse signature. onChange gets a PNG data URL (or null when cleared). */
export default function SignaturePad({ onChange, height = 140 }: { onChange: (dataUrl: string | null) => void; height?: number }) {
  const ref = useRef<HTMLCanvasElement>(null)
  const drawing = useRef(false)
  const [empty, setEmpty] = useState(true)

  useEffect(() => {
    const c = ref.current!
    c.width = c.offsetWidth * 2
    c.height = height * 2
    const ctx = c.getContext('2d')!
    ctx.scale(2, 2)
    ctx.lineWidth = 2
    ctx.lineCap = 'round'
    ctx.strokeStyle = '#0f172a'
  }, [height])

  const pos = (e: React.PointerEvent) => {
    const r = ref.current!.getBoundingClientRect()
    return { x: e.clientX - r.left, y: e.clientY - r.top }
  }
  const down = (e: React.PointerEvent) => {
    drawing.current = true
    ref.current!.setPointerCapture(e.pointerId)
    const ctx = ref.current!.getContext('2d')!
    const { x, y } = pos(e)
    ctx.beginPath()
    ctx.moveTo(x, y)
  }
  const move = (e: React.PointerEvent) => {
    if (!drawing.current) return
    const ctx = ref.current!.getContext('2d')!
    const { x, y } = pos(e)
    ctx.lineTo(x, y)
    ctx.stroke()
    if (empty) setEmpty(false)
  }
  const up = () => {
    if (!drawing.current) return
    drawing.current = false
    onChange(ref.current!.toDataURL('image/png'))
  }
  const clear = () => {
    const c = ref.current!
    c.getContext('2d')!.clearRect(0, 0, c.width, c.height)
    setEmpty(true)
    onChange(null)
  }

  return (
    <div>
      <canvas ref={ref} style={{ height, touchAction: 'none' }} className="w-full border border-dashed border-surface-300 rounded-lg bg-surface-50 cursor-crosshair"
        onPointerDown={down} onPointerMove={move} onPointerUp={up} onPointerLeave={up} />
      <div className="flex justify-between items-center mt-1">
        <span className="text-xs text-surface-500">{empty ? 'Firma del paciente aquí (opcional)' : 'Firma capturada'}</span>
        <Button type="button" size="sm" variant="ghost" onClick={clear}>Borrar</Button>
      </div>
    </div>
  )
}
