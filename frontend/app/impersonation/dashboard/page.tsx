"use client"

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'

interface ImpersonationInfo {
    impersonator_email: string
    target_user_id: number
    target_user_email: string
    started_at: string
}

export default function ImpersonationDashboard() {
    const router = useRouter()
    const [info, setInfo] = useState<ImpersonationInfo | null>(null)
    const [loading, setLoading] = useState(true)

    useEffect(() => {
        // Check if we have impersonation info
        const impersonationInfo = localStorage.getItem('impersonation_info')
        if (!impersonationInfo) {
            router.push('/superadmin')
            return
        }

        setInfo(JSON.parse(impersonationInfo))
        setLoading(false)
    }, [router])

    const handleStopImpersonation = async () => {
        try {
            const token = localStorage.getItem('impersonation_token')
            if (!token) return

            await fetch('/api/v1/impersonation/stop-impersonation', {
                method: 'POST',
                headers: { 'Authorization': `Bearer ${token}` },
            })

            // Clear impersonation data
            localStorage.removeItem('impersonation_token')
            localStorage.removeItem('impersonation_info')

            router.push('/superadmin')
        } catch (err) {
            console.error('Error stopping impersonation:', err)
        }
    }

    if (loading) {
        return (
            <div className="min-h-screen bg-gray-50 flex items-center justify-center">
                <div className="text-gray-500">Cargando...</div>
            </div>
        )
    }

    if (!info) {
        return null
    }

    return (
        <div className="min-h-screen bg-surface-50">
            {/* Impersonation Banner */}
            <div className="bg-warning-100 border-b border-warning-200 px-6 py-4">
                <div className="max-w-7xl mx-auto flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <div className="w-8 h-8 rounded-full bg-warning-200 flex items-center justify-center">
                            <svg className="w-4 h-4 text-warning-700" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                                <path d="M2 18a1 1 0 0 0 1 1h3l1.2-3.6a2 2 0 0 1 1.8-1.4h5.4a2 2 0 0 1 1.8 1.4L21 19h3a1 1 0 0 0 1-1v-4.6a2 2 0 0 0-.6-1.4L18 4a2 2 0 0 0-1.4-.6H7A2 2 0 0 0 5.6 4L2 13a2 2 0 0 0-.6 1.4V18z" />
                            </svg>
                        </div>
                        <div className="text-sm">
                            <span className="font-medium text-warning-800">Emulación activa</span>
                            <span className="text-warning-600 mx-2">·</span>
                            <span className="text-warning-700">
                                Actúas como <strong>{info.target_user_email}</strong> (ID: {info.target_user_id})
                            </span>
                            <span className="text-warning-600 mx-2">·</span>
                            <span className="text-warning-600">
                                Superadmin: <strong>{info.impersonator_email}</strong>
                            </span>
                        </div>
                    </div>
                    <button
                        onClick={handleStopImpersonation}
                        className="px-4 py-2 bg-warning-600 text-white rounded-lg text-sm font-medium hover:bg-warning-700 transition-colors"
                    >
                        Detener emulación
                    </button>
                </div>
            </div>

            <main className="max-w-7xl mx-auto px-6 py-12">
                <div className="bg-white rounded-xl border border-surface-200 shadow-sm p-10 text-center max-w-2xl mx-auto">
                    <div className="w-16 h-16 mx-auto mb-6 rounded-full bg-warning-50 flex items-center justify-center">
                        <svg className="w-8 h-8 text-warning-600" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
                            <path d="M2 18a1 1 0 0 0 1 1h3l1.2-3.6a2 2 0 0 1 1.8-1.4h5.4a2 2 0 0 1 1.8 1.4L21 19h3a1 1 0 0 0 1-1v-4.6a2 2 0 0 0-.6-1.4L18 4a2 2 0 0 0-1.4-.6H7A2 2 0 0 0 5.6 4L2 13a2 2 0 0 0-.6 1.4V18z" />
                        </svg>
                    </div>
                    <h1 className="text-xl font-semibold text-surface-900 mb-3">
                        Sesión de emulación activa
                    </h1>
                    <p className="text-sm text-surface-600 mb-8 max-w-md mx-auto">
                        Ahora tienes acceso como <strong>{info.target_user_email}</strong>.
                        Puedes navegar por la aplicación con los permisos de este usuario.
                    </p>
                    <div className="flex flex-col sm:flex-row justify-center gap-3">
                        <button
                            onClick={() => router.push('/doctor')}
                            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
                        >
                            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><path d="M4 4v6a8 8 0 0 0 16 0V4" /><circle cx="20" cy="16" r="2" /></svg>
                            Dashboard del doctor
                        </button>
                        <button
                            onClick={() => router.push('/admin')}
                            className="inline-flex items-center justify-center gap-2 px-6 py-2.5 bg-white text-surface-700 text-sm font-medium rounded-lg border border-surface-300 hover:bg-surface-50 transition-colors"
                        >
                            <svg className="w-4 h-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5"><rect x="4" y="2" width="16" height="20" rx="2" /><path d="M9 22v-4h6v4" /></svg>
                            Panel admin
                        </button>
                    </div>
                    <p className="text-xs text-surface-400 mt-8">
                        Inicio: {new Date(info.started_at).toLocaleString('es-ES')}
                    </p>
                </div>
            </main>
        </div>
    )
}
