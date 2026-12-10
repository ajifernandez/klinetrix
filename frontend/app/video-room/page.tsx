'use client'

import { Suspense, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'next/navigation'
import { LiveKitRoom, VideoConference } from '@livekit/components-react'
import { api, getApiBase } from '@/lib/api'

declare global {
  interface Window {
    JitsiMeetExternalAPI: any;
  }
}

function VideoRoom() {
  const jitsiContainerRef = useRef<HTMLDivElement>(null)
  const params = useSearchParams()
  // doctor and patient must land in the SAME room: it comes from the consultation (?room=)
  const room = params.get('room')
  const consultationId = params.get('consultation_id')
  const patientJoin = params.get('participant') === 'patient'
  // a configured Jitsi domain wins over ?domain= (the script from that host runs in our origin)
  const domain = process.env.NEXT_PUBLIC_JITSI_DOMAIN || params.get('domain') || 'meet.jit.si'
  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'ended'>('loading')
  const [credentials, setCredentials] = useState<{ url: string; token: string } | null>(null)
  const [errorMessage, setErrorMessage] = useState('')
  const [ending, setEnding] = useState(false)
  const finalizing = useRef(false)

  useEffect(() => {
    if (consultationId) {
      let cancelled = false
      const join = async () => {
        try {
          const capability = patientJoin ? sessionStorage.getItem(`telemed_video_capability:${consultationId}`) : null
          if (patientJoin && !capability) throw new Error('El enlace seguro no está disponible. Vuelve a la sala de espera desde el correo de tu cita.')
          const result = patientJoin
            ? await fetch(`${getApiBase()}/video/public/consultations/${encodeURIComponent(consultationId)}/join-token`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ capability_token: capability }),
              }).then(async (response) => {
                sessionStorage.removeItem(`telemed_video_capability:${consultationId}`)
                if (!response.ok) throw new Error('El enlace de videoconsulta no es válido o ha caducado.')
                return response.json()
              })
            : await api<{ url: string; token: string }>(`/video/consultations/${encodeURIComponent(consultationId)}/join-token`, { method: 'POST' })
          if (!cancelled) {
            setCredentials({ url: result.url, token: result.token })
            setState('loading')
          }
        } catch (error) {
          if (!cancelled) {
            setErrorMessage(error instanceof Error ? error.message : 'No se pudo autorizar la videoconsulta.')
            setState('error')
          }
        }
      }
      void join()
      return () => { cancelled = true }
    }
    if (!room) {
      setState('error')
      setErrorMessage('Falta el identificador de la sala. Abre la videoconsulta desde tu cita o desde el enlace seguro de la sala de espera.')
      return
    }
    // Load Jitsi External API script from the same (self-hosted) Jitsi domain
    const script = document.createElement('script')
    script.src = `https://${domain}/external_api.js`
    script.async = true
    script.onload = () => initJitsi()
    script.onerror = () => setState('error')
    document.body.appendChild(script)

    return () => {
      document.body.removeChild(script)
    }
  }, [room, domain, consultationId, patientJoin])

  const initJitsi = () => {
    if (jitsiContainerRef.current && window.JitsiMeetExternalAPI) {
      const options = {
        roomName: room!,
        width: '100%',
        height: '100%',
        parentNode: jitsiContainerRef.current,
        configOverwrite: {
          prejoinPageEnabled: true,  // lets the user check camera/mic before entering
        },
        interfaceConfigOverwrite: {
          TOOLBAR_BUTTONS: [
            'microphone', 'camera', 'closedcaptions', 'desktop', 
            'fullscreen', 'fodeviceselection', 'hangup', 'chat', 
            'recording', 'settings', 'raisehand', 'videoquality', 
            'filmstrip', 'stats', 'shortcuts', 'tileview'
          ],
        },
      }

      try {
        const api = new window.JitsiMeetExternalAPI(domain, options)
        api.addListener('videoConferenceJoined', () => setState('ready'))
        api.addListener('readyToClose', () => setState('ended'))
      } catch {
        setState('error')
      }
    } else {
      setState('error')
    }
  }

  const finishConsultation = async () => {
    if (!consultationId || patientJoin || ending) return
    setEnding(true)
    setErrorMessage('')
    try {
      await api(`/video/consultations/${encodeURIComponent(consultationId)}/end-video`, { method: 'POST' })
      finalizing.current = true
      setCredentials(null)
      setState('ended')
    } catch (error) {
      setErrorMessage(error instanceof Error ? error.message : 'No se pudo finalizar la consulta. Inténtalo de nuevo.')
    } finally {
      setEnding(false)
    }
  }

  return (
    <div className="min-h-screen bg-surface-950 flex flex-col">
      <header className="h-14 bg-surface-900 border-b border-surface-800 flex items-center px-6 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
            <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <polygon points="23,7 16,12 23,17" />
              <rect x="1" y="5" width="15" height="14" rx="2" />
            </svg>
          </div>
          <h1 className="text-sm font-medium text-white">Sala de Videoconsulta</h1>
          {(room || consultationId) && (
            <div className="ml-4 flex items-center gap-2" role="status" aria-live="polite">
              <span className={`w-2 h-2 rounded-full ${state === 'ready' ? 'bg-success-500 animate-pulse' : state === 'error' ? 'bg-danger-500' : 'bg-surface-500'}`} />
              <span className="text-xs text-surface-400">
                {state === 'ready' ? 'Conectado' : state === 'error' ? 'Sin conexión' : state === 'ended' ? 'Finalizada' : 'Conectando…'}
              </span>
            </div>
          )}
        </div>
        {consultationId && !patientJoin && credentials && state !== 'ended' && (
          <button
            type="button"
            onClick={() => void finishConsultation()}
            disabled={ending}
            className="ml-auto rounded-lg bg-danger-600 px-4 py-2 text-xs font-semibold text-white hover:bg-danger-700 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {ending ? 'Finalizando…' : 'Finalizar consulta'}
          </button>
        )}
      </header>
      <div className="flex-1 p-0">
        {errorMessage && state === 'ready' && <p className="bg-danger-50 px-6 py-3 text-sm text-danger-800" role="alert">{errorMessage}</p>}
        {state === 'error' ? <p className="p-8 text-surface-300 text-sm" role="alert">{errorMessage || 'No se pudo cargar la videoconsulta. Comprueba tu conexión y recarga la página; si persiste, contacta con la clínica.'}</p>
        : state === 'ended' ? <div className="p-8 text-surface-300 text-sm">Has salido de la videoconsulta. <a href="/" className="underline">Volver al inicio</a></div>
        : credentials ? (
          <LiveKitRoom
            serverUrl={credentials.url}
            token={credentials.token}
            connect
            audio
            video
            options={{ adaptiveStream: true, dynacast: true }}
            onConnected={() => {
              if (!finalizing.current) setState('ready')
            }}
            onDisconnected={() => {
              if (finalizing.current) {
                setState('ended')
                return
              }
              setErrorMessage('La conexión se interrumpió. Vuelve a entrar desde tu cita o desde el enlace de la sala de espera.')
              setState('error')
            }}
            onError={() => {
              if (finalizing.current) return
              setErrorMessage('No se pudo conectar al servicio de vídeo. Comprueba tu red, cámara y micrófono.')
              setState('error')
            }}
            data-lk-theme="default"
            className="w-full min-h-[calc(100vh-3.5rem)]"
          >
            <VideoConference />
          </LiveKitRoom>
        ) : room ? <div ref={jitsiContainerRef} className="w-full min-h-[calc(100vh-3.5rem)] bg-surface-950" /> : <p className="p-8 text-surface-300 text-sm" role="alert">{errorMessage || 'Preparando la videoconsulta…'}</p>}
      </div>
    </div>
  )
}

export default function VideoRoomPage() {
  return <Suspense fallback={null}><VideoRoom /></Suspense>
}
