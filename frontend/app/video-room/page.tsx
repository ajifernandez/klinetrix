'use client'

import { useEffect, useRef } from 'react'

declare global {
  interface Window {
    JitsiMeetExternalAPI: any;
  }
}

export default function VideoRoom() {
  const jitsiContainerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Load Jitsi External API script
    const script = document.createElement('script')
    script.src = 'https://meet.jit.si/external_api.js'
    script.async = true
    script.onload = () => initJitsi()
    document.body.appendChild(script)

    return () => {
      document.body.removeChild(script)
    }
  }, [])

  const initJitsi = () => {
    if (jitsiContainerRef.current && window.JitsiMeetExternalAPI) {
      // Use self-hosted Jitsi domain from environment variable
      const domain = process.env.NEXT_PUBLIC_JITSI_DOMAIN || 'meet.yourdomain.com'
      const options = {
        roomName: `TelemedRoom_${Date.now()}`,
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
        <div ref={jitsiContainerRef} className="w-full h-full bg-surface-950" />
      </div>
    </div>
  )
}
