'use client'

import { Suspense, useEffect, useRef } from 'react'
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
  const domain = params.get('domain') || process.env.NEXT_PUBLIC_JITSI_DOMAIN || 'meet.jit.si'

  useEffect(() => {
    if (!room) return
    // Load Jitsi External API script from the same (self-hosted) Jitsi domain
    const script = document.createElement('script')
    script.src = `https://${domain}/external_api.js`
    script.async = true
    script.onload = () => initJitsi()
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
        height: 600,
        parentNode: jitsiContainerRef.current,
        configOverwrite: {
          prejoinPageEnabled: false,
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

      new window.JitsiMeetExternalAPI(domain, options)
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
          <div className="ml-4 flex items-center gap-2">
            <span className="w-2 h-2 rounded-full bg-success-500 animate-pulse" />
            <span className="text-xs text-surface-400">Conectado</span>
          </div>
        </div>
      </header>
      <div className="flex-1 p-0">
        {room ? <div ref={jitsiContainerRef} className="w-full h-full bg-surface-950" /> : <p className="p-8 text-surface-300 text-sm">Falta el identificador de la sala. Abre la videoconsulta desde tu cita.</p>}
      </div>
    </div>
  )
}

export default function VideoRoomPage() {
  return <Suspense fallback={null}><VideoRoom /></Suspense>
}
