'use client'

import { Suspense, useEffect, useRef, useState } from 'react'
import { useSearchParams } from 'next/navigation'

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
  // a configured Jitsi domain wins over ?domain= (the script from that host runs in our origin)
  const domain = process.env.NEXT_PUBLIC_JITSI_DOMAIN || params.get('domain') || 'meet.jit.si'
  const [state, setState] = useState<'loading' | 'ready' | 'error' | 'ended'>('loading')

  useEffect(() => {
    if (!room) return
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
  }, [room, domain])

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
          {room && (
            <div className="ml-4 flex items-center gap-2" role="status" aria-live="polite">
              <span className={`w-2 h-2 rounded-full ${state === 'ready' ? 'bg-success-500 animate-pulse' : state === 'error' ? 'bg-danger-500' : 'bg-surface-500'}`} />
              <span className="text-xs text-surface-400">
                {state === 'ready' ? 'Conectado' : state === 'error' ? 'Sin conexión' : state === 'ended' ? 'Finalizada' : 'Conectando…'}
              </span>
            </div>
          )}
        </div>
      </header>
      <div className="flex-1 p-0">
        {state === 'error' ? <p className="p-8 text-surface-300 text-sm" role="alert">No se pudo cargar la videoconsulta. Comprueba tu conexión y recarga la página; si persiste, contacta con la clínica.</p>
        : state === 'ended' ? <div className="p-8 text-surface-300 text-sm">Has salido de la videoconsulta. <a href="/" className="underline">Volver al inicio</a></div>
        : room ? <div ref={jitsiContainerRef} className="w-full min-h-[calc(100vh-3.5rem)] bg-surface-950" /> : <p className="p-8 text-surface-300 text-sm">Falta el identificador de la sala. Abre la videoconsulta desde tu cita.</p>}
      </div>
    </div>
  )
}

export default function VideoRoomPage() {
  return <Suspense fallback={null}><VideoRoom /></Suspense>
}
