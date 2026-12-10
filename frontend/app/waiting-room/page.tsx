'use client'

import { Suspense, useEffect, useRef, useState } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'

import { getApiBase } from '@/lib/api'
import { videoRoomHref } from '@/lib/video'
import { confirmDialog } from '@/components/ui/confirm'

const API_BASE = getApiBase()

function WaitingRoomContent() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const consultationId = searchParams.get('id')
  const linkToken = searchParams.get('t')  // patient capability link; no account/login needed

  const [status, setStatus] = useState('checking')
  const [position, setPosition] = useState(0)
  const [waitedSeconds, setWaitedSeconds] = useState(0)
  const [estimatedMinutes, setEstimatedMinutes] = useState(0)
  const [message, setMessage] = useState('Verificando tu posición en la sala de espera...')
  const [jitsiUrl, setJitsiUrl] = useState('')
  const [videoProvider, setVideoProvider] = useState<string | null>(null)

  const q = `?t=${encodeURIComponent(linkToken || '')}`
  const base = `${API_BASE}/waiting-room/public/${consultationId}`

  const stopped = useRef(false)  // expired/invalid link: stop polling

  const checkStatus = async () => {
    if (stopped.current) return
    if (!consultationId || !linkToken) {
      setStatus('error')
      setMessage('No hemos podido identificarte. Abre la sala de espera desde el enlace del email de tu cita.')
      return
    }
    try {
      const res = await fetch(`${base}${q}`)
      if (!res.ok) {
        // 401/403/404: retrying will not help, tell the user instead of spinning forever
        if (res.status === 410 || res.status === 404) stopped.current = true
        if (res.status === 410) {
          setStatus('error')
          setMessage('Esta consulta ha finalizado y el enlace ha caducado.')
        } else if (res.status === 401 || res.status === 403 || res.status === 404) {
          setStatus('error')
          setMessage('Este enlace no es válido. Abre la sala desde el email de tu cita.')
        } else {
          setMessage('El servidor no responde por ahora. Reintentando…')  // 5xx: keep polling
        }
        return
      }
      const data = await res.json()
      setStatus(data.status)
      setJitsiUrl(data.jitsi_room_url || '')
      setVideoProvider(data.video_provider || null)

      if (data.status === 'waiting') {
        setPosition(data.position_in_queue || 0)
        setWaitedSeconds(data.waited_seconds || 0)
        setEstimatedMinutes(data.estimated_wait_minutes || 0)
        setMessage(`Eres el número ${data.position_in_queue} en la cola. Tiempo estimado de espera: ${data.estimated_wait_minutes} minutos.`)
      } else if (data.status === 'in_progress') {
        setMessage(data.video_provider || data.jitsi_room_url
          ? '¡Tu consulta ha comenzado! El doctor te ha aceptado.'
          : data.message || 'La videoconsulta no está disponible en este momento. Contacta con la clínica.')
      } else if (data.status === 'confirmed' || data.status === 'pending') {
        setMessage('Cuando estés listo para la consulta, entra en la sala de espera.')
      } else {
        setMessage(data.message || 'Tu consulta no está en la sala de espera.')
      }
    } catch {
      setMessage('Sin conexión con el servidor. Reintentando…')  // keeps polling
    }
  }

  useEffect(() => {
    checkStatus()
    const interval = setInterval(checkStatus, 10000)
    return () => clearInterval(interval)
  }, [consultationId, linkToken])

  const handleLeave = async () => {
    if (!consultationId || !linkToken) return
    if (!(await confirmDialog('¿Seguro que quieres salir de la sala de espera? Perderás tu turno.'))) return
    try {
      await fetch(`${base}/leave${q}`, { method: 'POST' })
      router.push('/')
    } catch {
      setMessage('No se pudo salir de la sala de espera. Inténtalo de nuevo.')
    }
  }

  const handleCheckIn = async () => {
    try {
      await fetch(`${base}/join${q}`, { method: 'POST' })
      await checkStatus()
    } catch {
      setMessage('No se pudo entrar en la sala de espera. Inténtalo de nuevo.')
    }
  }

  const handleJoinVideo = () => {
    if (videoProvider === 'livekit' && consultationId && linkToken) {
      sessionStorage.setItem(`telemed_video_capability:${consultationId}`, linkToken)
      window.location.href = `/video-room?consultation_id=${encodeURIComponent(consultationId)}&participant=patient`
    } else if (jitsiUrl) {
      window.location.href = videoRoomHref(jitsiUrl)
    }
  }

  const formatWaited = (seconds: number) => {
    const m = Math.floor(seconds / 60)
    const s = seconds % 60
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="min-h-screen bg-surface-50 flex items-center justify-center px-4">
      <div className="w-full max-w-lg">
        {/* Card */}
        <div className="bg-white rounded-xl border border-surface-200 shadow-sm p-8 text-center">
          {/* Status Icon */}
          {status === 'waiting' && (
            <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-brand-50 flex items-center justify-center">
              <svg className="w-8 h-8 text-brand-600 animate-pulse" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <circle cx="12" cy="12" r="10" />
                <polyline points="12,6 12,12 16,14" />
              </svg>
            </div>
          )}
          {status === 'in_progress' && (
            <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-success-50 flex items-center justify-center">
              <svg className="w-8 h-8 text-success-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <polygon points="23,7 16,12 23,17" />
                <rect x="1" y="5" width="15" height="14" rx="2" />
              </svg>
            </div>
          )}
          {status === 'cancelled' && (
            <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-danger-50 flex items-center justify-center">
              <svg className="w-8 h-8 text-danger-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                <line x1="18" y1="6" x2="6" y2="18" />
                <line x1="6" y1="6" x2="18" y2="18" />
              </svg>
            </div>
          )}

          <h1 className="text-xl font-semibold text-surface-900 mb-2">
            {(status === 'waiting' || status === 'confirmed' || status === 'pending') && 'Sala de Espera'}
            {status === 'in_progress' && 'Consulta en Curso'}
            {status === 'cancelled' && 'Consulta Cancelada'}
            {(status === 'checking' || status === 'error') && (status === 'error' ? 'No se pudo cargar la sala' : 'Sala de Espera')}
          </h1>

          <p role="status" aria-live="polite" className="text-sm text-surface-600 mb-6">{message}</p>

          {status === 'waiting' && (
            <div className="bg-surface-50 rounded-lg p-4 mb-6 space-y-3 border border-surface-100">
              <div className="flex items-center justify-center gap-2">
                <span className="text-sm text-surface-500">Tu posición en la cola:</span>
                <span className="text-lg font-semibold text-brand-600">#{position}</span>
              </div>
              <div className="h-px bg-surface-200" />
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-surface-500">Tiempo esperado</p>
                  <p className="font-medium text-surface-900">{formatWaited(waitedSeconds)}</p>
                </div>
                <div>
                  <p className="text-surface-500">Tiempo estimado</p>
                  <p className="font-medium text-surface-900">~{estimatedMinutes} min</p>
                </div>
              </div>
            </div>
          )}

          {(status === 'confirmed' || status === 'pending') && (
            <button
              onClick={handleCheckIn}
              className="w-full bg-brand-600 text-white px-6 py-3 rounded-lg text-sm font-medium hover:bg-brand-700 transition-colors mb-3"
            >
              Estoy listo: entrar en la sala de espera
            </button>
          )}

          {status === 'in_progress' && (jitsiUrl || videoProvider === 'livekit') && (
            <button
              onClick={handleJoinVideo}
              className="w-full bg-success-600 text-white px-6 py-3 rounded-lg text-sm font-medium hover:bg-success-700 transition-colors mb-3"
            >
              Entrar a la Videoconsulta
            </button>
          )}

          {status === 'waiting' && (
            <button
              onClick={handleLeave}
              className="w-full border border-danger-300 text-danger-700 bg-white px-6 py-3 rounded-lg text-sm font-medium hover:bg-danger-50 transition-colors"
            >
              Salir de la Sala de Espera
            </button>
          )}

          {(status === 'cancelled' || status === 'error') && (
            <button
              onClick={() => router.push('/')}
              className="w-full bg-brand-600 text-white px-6 py-3 rounded-lg text-sm font-medium hover:bg-brand-700 transition-colors"
            >
              Volver al Inicio
            </button>
          )}
        </div>

        <p className="text-xs text-surface-500 text-center mt-6">
          La página se actualiza automáticamente cada 10 segundos.
        </p>
      </div>
    </div>
  )
}

export default function WaitingRoomPage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-surface-50" />}>
      <WaitingRoomContent />
    </Suspense>
  )
}
