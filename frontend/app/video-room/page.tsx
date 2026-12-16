'use client'

import { Suspense, useCallback, useEffect, useRef, useState } from 'react'
import Link from 'next/link'
import { useSearchParams } from 'next/navigation'
import { LiveKitRoom, VideoConference } from '@livekit/components-react'
import '@livekit/components-styles'
import { api } from '@/lib/api'
import { useSession } from '@/lib/session'
import { LocalizedTree, useI18n } from '@/lib/i18n'

declare global {
  interface Window {
    JitsiMeetExternalAPI: any;
  }
}

function VideoRoom() {
  const jitsiContainerRef = useRef<HTMLDivElement>(null)
  const params = useSearchParams()
  const { session, loading: sessionLoading } = useSession()
  const { syncLanguage } = useI18n()
  const internalVideoAccess = !!session?.is_superuser || !!session?.support_access
  const room = params.get('room')
  const consultationId = params.get('consultation_id')
  const participant = params.get('participant') === 'patient' ? 'patient' : 'doctor'
  const domain = process.env.NEXT_PUBLIC_JITSI_DOMAIN || params.get('domain') || 'meet.jit.si'
  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'ended'>('loading')
  const [credentials, setCredentials] = useState<{ url: string; token: string } | null>(null)
  const [jitsiRoom, setJitsiRoom] = useState(room)
  const [jitsiDomain, setJitsiDomain] = useState(domain)
  const [errorMessage, setErrorMessage] = useState('')
  const [ending, setEnding] = useState(false)
  const finalizing = useRef(false)

  useEffect(() => {
    if (session?.preferred_language) syncLanguage(session.preferred_language)
  }, [session?.preferred_language, syncLanguage])

  useEffect(() => {
    if (sessionLoading) return
    if (!internalVideoAccess) {
      setState('error')
      setErrorMessage('Acceso reservado al equipo interno.')
      return
    }
    if (!consultationId) return
    let cancelled = false
    const start = async () => {
      try {
        const result = await api<{
          provider: string; url?: string; token?: string; room_name?: string; jitsi_domain?: string
        }>(`/video/consultations/${encodeURIComponent(consultationId)}/start-video?participant=${participant}`, { method: 'POST' })
        if (!cancelled) {
          setState('loading')
          if (result.provider === 'livekit' && result.url && result.token) {
            setCredentials({ url: result.url, token: result.token })
          } else if (result.provider === 'jitsi' && result.room_name) {
            setJitsiRoom(result.room_name)
            setJitsiDomain(result.jitsi_domain || domain)
          } else {
            throw new Error('El servicio interno no está disponible.')
          }
        }
      } catch (error) {
        if (!cancelled) {
          setErrorMessage(error instanceof Error ? error.message : 'No se pudo autorizar el acceso a la sala interna.')
          setState('error')
        }
      }
    }
    void start()
    return () => { cancelled = true }
  }, [consultationId, domain, participant, sessionLoading, internalVideoAccess])

  useEffect(() => {
    if (sessionLoading || !internalVideoAccess || consultationId || room || jitsiRoom) return
    setState('error')
    setErrorMessage('Falta el identificador de la sala. Abre la sala desde la cita en el panel interno.')
  }, [consultationId, internalVideoAccess, jitsiRoom, room, sessionLoading])

  const initJitsi = useCallback(() => {
    if (jitsiContainerRef.current && window.JitsiMeetExternalAPI) {
      const options = {
        roomName: jitsiRoom!,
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
            'filmstrip', 'stats', 'shortcuts', 'tileview',
          ],
        },
      }

      try {
        const api = new window.JitsiMeetExternalAPI(jitsiDomain, options)
        api.addListener('videoConferenceJoined', () => setState('ready'))
        api.addListener('readyToClose', () => setState('ended'))
      } catch {
        setState('error')
      }
    } else {
      setState('error')
    }
  }, [jitsiDomain, jitsiRoom])

  useEffect(() => {
    if (sessionLoading || !internalVideoAccess || !jitsiRoom || credentials) return
    const script = document.createElement('script')
    script.src = `https://${jitsiDomain}/external_api.js`
    script.async = true
    script.onload = () => initJitsi()
    script.onerror = () => setState('error')
    document.body.appendChild(script)

    return () => {
      if (document.body.contains(script)) document.body.removeChild(script)
    }
  }, [jitsiRoom, jitsiDomain, credentials, sessionLoading, internalVideoAccess, initJitsi])

  const finishConsultation = async () => {
    if (!consultationId || participant === 'patient' || ending) return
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
    <LocalizedTree>
    <div className="min-h-screen bg-surface-950 flex flex-col">
      <header className="h-14 bg-surface-900 border-b border-surface-800 flex items-center px-6 flex-shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 bg-brand-600 rounded-lg flex items-center justify-center">
            <svg className="w-5 h-5 text-white" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
              <polygon points="23,7 16,12 23,17" />
              <rect x="1" y="5" width="15" height="14" rx="2" />
            </svg>
          </div>
          <h1 className="text-sm font-medium text-white">{sessionLoading ? 'Cargando…' : internalVideoAccess ? `Sala interna · ${participant === 'patient' ? 'Paciente simulado' : 'Médico'}` : 'Acceso restringido'}</h1>
          {(jitsiRoom || consultationId) && (
            <div className="ml-4 flex items-center gap-2" role="status" aria-live="polite">
              <span className={`w-2 h-2 rounded-full ${state === 'ready' ? 'bg-success-500 animate-pulse' : state === 'error' ? 'bg-danger-500' : 'bg-surface-500'}`} />
              <span className="text-xs text-surface-400">
                {state === 'ready' ? 'Conectado' : state === 'error' ? 'Sin conexión' : state === 'ended' ? 'Finalizada' : 'Conectando…'}
              </span>
            </div>
          )}
        </div>
        {consultationId && participant === 'doctor' && (credentials || jitsiRoom) && state !== 'ended' && (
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
        {state === 'error' ? <p className="p-8 text-surface-300 text-sm" role="alert">{errorMessage || 'No se pudo cargar la sala. Comprueba tu conexión y recarga la página; si persiste, contacta con soporte.'}</p>
        : state === 'ended' ? <div className="p-8 text-surface-300 text-sm">Has salido de la sala interna. <Link href="/" className="underline">Volver al inicio</Link></div>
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
              setErrorMessage('La conexión se interrumpió. Vuelve a entrar desde la cita en el panel interno.')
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
        ) : jitsiRoom ? <div ref={jitsiContainerRef} className="w-full min-h-[calc(100vh-3.5rem)] bg-surface-950" /> : <p className="p-8 text-surface-300 text-sm" role="alert">{errorMessage || 'Preparando la sala…'}</p>}
      </div>
    </div>
    </LocalizedTree>
  )
}

export default function VideoRoomPage() {
  return <Suspense fallback={null}><VideoRoom /></Suspense>
}
