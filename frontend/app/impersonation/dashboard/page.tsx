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
        <div className="min-h-screen bg-gray-50">
            {/* Impersonation Banner */}
            <div className="bg-amber-500 text-white px-4 py-3">
                <div className="max-w-7xl mx-auto flex items-center justify-between">
                    <div className="flex items-center gap-3">
                        <span className="text-xl">🎭</span>
                        <div>
                            <span className="font-semibold">Modo emulación activo</span>
                            <span className="mx-2">|</span>
                            <span>
                                Emulas a <strong>{info.target_user_email}</strong>
                                {' '}(ID: {info.target_user_id})
                            </span>
                            <span className="mx-2">|</span>
                            <span>
                                Superadmin: <strong>{info.impersonator_email}</strong>
                            </span>
                        </div>
                    </div>
                    <button
                        onClick={handleStopImpersonation}
                        className="bg-white text-amber-600 px-4 py-2 rounded-lg text-sm font-medium hover:bg-amber-50"
                    >
                        Detener emulación
                    </button>
                </div>
            </div>

            <main className="max-w-7xl mx-auto px-4 py-8">
                <div className="bg-white rounded-lg shadow p-8 text-center">
                    <h1 className="text-2xl font-bold text-gray-900 mb-4">
                        Sesión de emulación activa
                    </h1>
                    <p className="text-gray-600 mb-6">
                        Ahora tienes acceso como <strong>{info.target_user_email}</strong>.
                        Puedes navegar por la aplicación con los permisos de este usuario.
                    </p>
                    <div className="flex justify-center gap-4">
                        <button
                            onClick={() => router.push('/doctor')}
                            className="px-6 py-3 bg-blue-600 text-white rounded-lg hover:bg-blue-700"
                        >
                            Ir al dashboard del doctor
                        </button>
                        <button
                            onClick={() => router.push('/admin')}
                            className="px-6 py-3 bg-gray-600 text-white rounded-lg hover:bg-gray-700"
                        >
                            Ir al panel admin
                        </button>
                    </div>
                    <p className="text-xs text-gray-400 mt-6">
                        Inicio: {new Date(info.started_at).toLocaleString('es-ES')}
                    </p>
                </div>
            </main>
        </div>
    )
}
