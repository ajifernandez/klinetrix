'use client'

import { useState } from 'react'
import Link from 'next/link'
import SidebarLayout from '@/components/ui/layout'
import { Alert, Button, Card } from '@/components/ui/components'
import { getApiBase } from '@/lib/api'
import { useAction } from '@/lib/hooks'
import { can, useSession } from '@/lib/session'

export default function ImportPage() {
  const { session } = useSession()
  const act = useAction()
  const owner = can(session, 'settings.manage')
  const [importType, setImportType] = useState<'patients' | 'consultations'>('patients')
  const [result, setResult] = useState<any>(null)

  const handleFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const formData = new FormData()
    formData.append('file', file)
    setResult(null)
    act.run(async () => {
      const r = await fetch(`${getApiBase()}/clinic/import/${importType}`, { method: 'POST', body: formData })
      const d = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'Error al importar')
      setResult(d)
    })
    e.target.value = ''
  }

  return (
    <SidebarLayout title="Importar datos" subtitle="Migra pacientes y consultas desde otro sistema (CSV)">
      {!owner && <Alert variant="warning">Solo el propietario de la clínica puede importar datos.</Alert>}
      <div className="space-y-6">
        {act.error && <Alert variant="error">{act.error}</Alert>}

        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => { setImportType('patients'); setResult(null) }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${importType === 'patients' ? 'bg-brand-600 text-white' : 'bg-surface-100 text-surface-700 hover:bg-surface-200'}`}
          >
            Pacientes
          </button>
          <button
            type="button"
            onClick={() => { setImportType('consultations'); setResult(null) }}
            className={`px-4 py-2 rounded-lg text-sm font-medium transition-colors ${importType === 'consultations' ? 'bg-brand-600 text-white' : 'bg-surface-100 text-surface-700 hover:bg-surface-200'}`}
          >
            Consultas
          </button>
        </div>

        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-2">
            {importType === 'patients' ? 'Importar pacientes' : 'Importar consultas'}
          </h2>
          <p className="text-sm text-surface-600 mb-4">
            {importType === 'patients'
              ? 'Sube un archivo CSV con las columnas: <code>nombre</code>, <code>email</code>, <code>telefono</code>, <code>dni</code>, <code>direccion</code>.'
              : 'Sube un archivo CSV con las columnas: <code>email_paciente</code>, <code>doctor</code>, <code>fecha</code>, <code>tipo</code>, <code>motivo</code>, <code>observaciones</code>.'}
          </p>

          <div className="flex items-center gap-3 mb-4">
            <a
              href={`${getApiBase()}/clinic/import/template/${importType}`}
              download
              className="text-sm text-brand-600 underline hover:text-brand-700"
            >
              ⬇ Descargar plantilla CSV
            </a>
          </div>

          <label className="block">
            <span className="sr-only">Seleccionar archivo CSV</span>
            <input
              type="file"
              accept=".csv"
              onChange={handleFile}
              disabled={act.busy || !owner}
              className="block w-full text-sm text-surface-600 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:text-sm file:font-medium file:bg-brand-50 file:text-brand-700 file:hover:bg-brand-100 file:cursor-pointer file:transition-colors"
            />
          </label>
          {act.busy && <p className="text-sm text-surface-500 mt-3">Importando...</p>}
        </Card>

        {result && (
          <Card>
            <h2 className="text-base font-semibold text-surface-900 mb-3">Resultado de la importación</h2>
            <div className="grid grid-cols-2 gap-4 mb-4">
              <div className="p-3 rounded-lg bg-success-50 border border-success-200">
                <div className="text-2xl font-bold text-success-700">{result.created}</div>
                <div className="text-sm text-success-600">
                  {importType === 'patients' ? 'Pacientes creados' : 'Consultas creadas'}
                </div>
              </div>
              <div className={`p-3 rounded-lg ${result.skipped > 0 ? 'bg-warning-50 border border-warning-200' : 'bg-surface-50 border border-surface-200'}`}>
                <div className="text-2xl font-bold text-warning-700">{result.skipped}</div>
                <div className="text-sm text-warning-600">Omitidos</div>
              </div>
            </div>
            {result.errors?.length > 0 && (
              <div>
                <h3 className="text-sm font-medium text-surface-700 mb-2">Errores ({result.errors.length}):</h3>
                <div className="max-h-48 overflow-y-auto bg-surface-50 border border-surface-200 rounded-lg p-3">
                  {result.errors.map((err: string, i: number) => (
                    <p key={i} className="text-xs text-surface-600">{err}</p>
                  ))}
                </div>
              </div>
            )}
          </Card>
        )}

        <Card>
          <h2 className="text-base font-semibold text-surface-900 mb-2">Formato esperado</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-surface-200">
                  {(importType === 'patients'
                    ? ['nombre', 'email', 'telefono', 'dni', 'direccion']
                    : ['email_paciente', 'doctor', 'fecha', 'tipo', 'motivo', 'observaciones']
                  ).map((h) => (
                    <th key={h} className="text-left py-2 px-3 font-medium text-surface-700">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                <tr className="border-b border-surface-100 text-surface-500">
                  {importType === 'patients' ? (
                    <>
                      <td className="py-2 px-3">Juan Pérez</td>
                      <td className="py-2 px-3">juan@ejemplo.com</td>
                      <td className="py-2 px-3">600111222</td>
                      <td className="py-2 px-3">12345678A</td>
                      <td className="py-2 px-3">Calle Mayor 1</td>
                    </>
                  ) : (
                    <>
                      <td className="py-2 px-3">juan@ejemplo.com</td>
                      <td className="py-2 px-3">dr.garcia@clinica.com</td>
                      <td className="py-2 px-3">2025-01-15 10:00</td>
                      <td className="py-2 px-3">presencial</td>
                      <td className="py-2 px-3">Revisión HTA</td>
                      <td className="py-2 px-3">Tensión controlada</td>
                    </>
                  )}
                </tr>
              </tbody>
            </table>
          </div>
          <p className="text-xs text-surface-500 mt-3">
            {importType === 'patients'
              ? 'Solo "nombre" es obligatorio. El resto de campos son opcionales.'
              : 'El paciente y el doctor deben existir ya en la clínica. La fecha debe ser formato ISO (YYYY-MM-DD o YYYY-MM-DD HH:MM). Tipo: presencial o video.'}
          </p>
        </Card>
      </div>
    </SidebarLayout>
  )
}
