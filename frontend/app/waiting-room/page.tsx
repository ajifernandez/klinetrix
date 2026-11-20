'use client'

import { useEffect, useState } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8080/api/v1'

export default function WaitingRoomPage() {
  const searchParams = useSearchParams()
  const router = useRouter()
  const consultationId = searchParams.get('id')

  const [status, setStatus] = useState('checking')
  const [position, setPosition] = useState(0)
  const [waitedSeconds, setWaitedSeconds] = useState(0)
  const [estimatedMinutes, setEstimatedMinutes] = useState(0)
  const [message, setMessage] = useState('Verificando tu posición en la sala de espera...')
  const [jitsiUrl, setJitsiUrl] = useState('')

  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null

  const checkStatus = async () => {
    if (!consultationId || !token) return
    try {
      const res = await fetch(
        `${API_BASE}/waiting-room/patient/${consultationId}`,
        {
          headers: { Authorization: `Bearer ${token}` },
        }
      )
      if (!res.ok) return
      const data = await res.json()
      setStatus(data.status)
      setJitsiUrl(data.jitsi_room_url || '')

      if (data.status === 'waiting') {
        setPosition(data.position_in_queue || 0)
        setWaitedSeconds(data.waited_seconds || 0)
        setEstimatedMinutes(data.estimated_wait_minutes || 0)
        setMessage(`Eres el número ${data.position_in_queue} en la cola. Tiempo estimado de espera: ${data.estimated_wait_minutes} minutos.`)
      } else if (data.status === 'in_progress') {
        setMessage('¡Tu consulta ha comenzado! El doctor te ha aceptado.')
      } else {
        setMessage(data.message || 'Tu consulta no está en la sala de espera.')
      }
    } catch {
      // silent fail, will retry
    }
  }

  useEffect(() => {
    checkStatus()
    const interval = setInterval(checkStatus, 10000)
    return () => clearInterval(interval)
  }, [consultationId, token])

  const handleLeave = async () => {
    if (!consultationId || !token) return
    try {
      await fetch(
        `${API_BASE}/waiting-room/${consultationId}/leave`,
        {
          method: 'POST',
          headers: { Authorization: `Bearer ${token}` },
        }
      )
      router.push('/')
    } catch {
      alert('Error al salir de la sala de espera.')
    }
  }

  const handleJoinVideo = () => {
    if (jitsiUrl) {
      window.open(jitsiUrl, '_blank')
    }
  }

  const formatWaited = (seconds: number) => {
    const m = Math.floor(seconds / 60)
    const s = seconds % 60
    return `${m}:${s.toString().padStart(2, '0')}`
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-blue-50 to-indigo-100 flex items-center justify-center">
      <div className="bg-white rounded-2xl shadow-xl p-8 max-w-md w-full mx-4 text-center">
        {/* Icon */}
        {status === 'waiting' && (
          <div className="text-6xl mb-4 animate-pulse">⏳</div>
        )}
        {status === 'in_progress' && (
          <div className="text-6xl mb-4">🎥</div>
        )}
        {status === 'cancelled' && (
          <div className="text-6xl mb-4">❌</div>
        )}

        <h1 className="text-2xl font-bold text-gray-900 mb-2">
          {status === 'waiting' && 'Sala de Espera'}
          {status === 'in_progress' && '¡Consulta en Curso!'}
          {status === 'cancelled' && 'Consulta Cancelada'}
          {!status && 'Sala de Espera'}
        </h1>

        <p className="text-gray-600 mb-6">{message}</p>

        {status === 'waiting' && (
          <div className="bg-blue-50 rounded-lg p-4 mb-6 space-y-2">
            <p className="text-lg font-semibold text-blue-700">
              Posición: #{position}
            </p>
            <p className="text-sm text-gray-600">
              Llevas esperando: {formatWaited(waitedSeconds)}
            </p>
            <p className="text-sm text-gray-600">
              Tiempo estimado restante: ~{estimatedMinutes} min
            </p>
          </div>
        )}

        {status === 'in_progress' && jitsiUrl && (
          <button
            onClick={handleJoinVideo}
            className="w-full bg-green-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-green-700 transition mb-3"
          >
            Entrar a la Videoconsulta
          </button>
        )}

        {status === 'waiting' && (
          <button
            onClick={handleLeave}
            className="w-full bg-red-500 text-white px-6 py-3 rounded-lg font-semibold hover:bg-red-600 transition"
          >
            Salir de la Sala de Espera
          </button>
        )}

        {status === 'cancelled' && (
          <button
            onClick={() => router.push('/')}
            className="w-full bg-blue-600 text-white px-6 py-3 rounded-lg font-semibold hover:bg-blue-700 transition"
          >
            Volver al Inicio
          </button>
        )}

        <p className="text-xs text-gray-400 mt-6">
          La página se actualiza automáticamente cada 10 segundos.
        </p>
      </div>
    </div>
  )
}
