"use client"

import { useState } from 'react'
import { Alert, Badge, Button, Card, Spinner } from '@/components/ui/components'
import { IconFileText, IconCheck, IconX } from '@/components/ui/icons'
import { api, getToken } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'

/** Check which fiscal fields are complete. */
function fiscalStatus(clinic: ClinicFiscalData | null) {
  if (!clinic) return { complete: false, missing: ['razón social', 'NIF/CIF', 'dirección fiscal'] }
  const missing: string[] = []
  if (!clinic.legal_name) missing.push('razón social')
  if (!clinic.tax_id) missing.push('NIF/CIF')
  if (!clinic.address) missing.push('dirección fiscal')
  return { complete: missing.length === 0, missing }
}

interface ClinicFiscalData {
  legal_name: string | null
  tax_id: string | null
  address: string | null
  phone: string | null
  email: string | null
  invoice_prefix: string | null
}

export default function ClinicFiscal({ clinicId, clinicDetail, onChange }: { clinicId: number; clinicDetail: any; onChange?: () => void }) {
  const [editing, setEditing] = useState(false)
  const [form, setForm] = useState<ClinicFiscalData>({
    legal_name: clinicDetail.legal_name || '',
    tax_id: clinicDetail.tax_id || '',
    address: clinicDetail.address || '',
    phone: clinicDetail.phone || '',
    email: clinicDetail.email || '',
    invoice_prefix: clinicDetail.invoice_prefix || 'F',
  })
  const [saved, setSaved] = useState(false)
  const act = useAction()

  const { complete, missing } = fiscalStatus(clinicDetail)

  const save = () => act.run(async () => {
    await api(`/billing/clinics/${clinicId}/fiscal-data`, {
      method: 'POST',
      json: {
        legal_name: form.legal_name || null,
        tax_id: form.tax_id || null,
        address: form.address || null,
        phone: form.phone || null,
        email: form.email || null,
        invoice_prefix: form.invoice_prefix || null,
      },
    })
    setSaved(true)
    setTimeout(() => setSaved(false), 3000)
    setEditing(false)
    onChange?.()
  })

  const cancel = () => {
    setForm({
      legal_name: clinicDetail.legal_name || '',
      tax_id: clinicDetail.tax_id || '',
      address: clinicDetail.address || '',
      phone: clinicDetail.phone || '',
      email: clinicDetail.email || '',
      invoice_prefix: clinicDetail.invoice_prefix || 'F',
    })
    setEditing(false)
  }

  return (
    <Card className="mb-6">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <IconFileText className="w-5 h-5 text-surface-400" />
          <h2 className="text-base font-semibold text-surface-900">Datos Fiscales</h2>
          {complete ? (
            <Badge variant="success">Completos</Badge>
          ) : (
            <Badge variant="danger">Incompletos</Badge>
          )}
        </div>
        {!editing && (
          <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
            Editar
          </Button>
        )}
      </div>

      {!complete && !editing && (
        <Alert variant="warning" className="mb-4">
          <strong>No se puede pasar a un plan de pago</strong> sin datos fiscales completos.
          Faltan: {missing.join(', ')}.
        </Alert>
      )}

      {saved && (
        <Alert variant="success" className="mb-4">
          ✓ Datos fiscales actualizados correctamente.
        </Alert>
      )}

      {editing ? (
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">
              Razón Social <span className="text-danger-500">*</span>
            </label>
            <input
              type="text"
              className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="Ej: Clínica San Juan S.L."
              value={form.legal_name || ''}
              onChange={(e) => setForm({ ...form, legal_name: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">
              NIF / CIF <span className="text-danger-500">*</span>
            </label>
            <input
              type="text"
              className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="Ej: B12345678"
              value={form.tax_id || ''}
              onChange={(e) => setForm({ ...form, tax_id: e.target.value })}
            />
          </div>
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">
              Dirección Fiscal <span className="text-danger-500">*</span>
            </label>
            <input
              type="text"
              className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
              placeholder="Ej: Calle Mayor 1, 28001 Madrid"
              value={form.address || ''}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">Teléfono</label>
              <input
                type="text"
                className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="Ej: +34 912 345 678"
                value={form.phone || ''}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-surface-700 mb-1">Email</label>
              <input
                type="email"
                className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500"
                placeholder="Ej: info@clinica.com"
                value={form.email || ''}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="block text-sm font-medium text-surface-700 mb-1">Prefijo de Factura</label>
            <input
              type="text"
              className="w-full px-3 py-2 border border-surface-300 rounded-md text-sm focus:outline-none focus:ring-2 focus:ring-brand-500 w-40"
              placeholder="F"
              value={form.invoice_prefix || ''}
              onChange={(e) => setForm({ ...form, invoice_prefix: e.target.value })}
            />
          </div>
          <div className="flex items-center gap-3 pt-2">
            <Button size="sm" onClick={save} disabled={act.busy}>
              {act.busy && <Spinner />}
              Guardar
            </Button>
            <Button size="sm" variant="secondary" onClick={cancel} disabled={act.busy}>
              Cancelar
            </Button>
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-3 gap-6">
          <FiscalField label="Razón Social" value={clinicDetail.legal_name} required />
          <FiscalField label="NIF / CIF" value={clinicDetail.tax_id} required />
          <FiscalField label="Dirección Fiscal" value={clinicDetail.address} required />
          <FiscalField label="Teléfono" value={clinicDetail.phone} />
          <FiscalField label="Email" value={clinicDetail.email} />
          <FiscalField label="Prefijo Factura" value={clinicDetail.invoice_prefix} />
        </div>
      )}
    </Card>
  )
}

function FiscalField({ label, value, required }: { label: string; value: string | null; required?: boolean }) {
  const isEmpty = !value
  return (
    <div>
      <div className="flex items-center gap-1.5 text-xs text-surface-500 mb-1">
        <span>{label}</span>
        {required && <span className="text-danger-500">*</span>}
      </div>
      <div className="flex items-center gap-2">
        {isEmpty ? (
          <span className="text-sm text-surface-400 italic">No especificado</span>
        ) : (
          <span className="text-sm font-medium text-surface-900">{value}</span>
        )}
        {required && (
          isEmpty ? (
            <IconX className="w-4 h-4 text-danger-500" />
          ) : (
            <IconCheck className="w-4 h-4 text-success-500" />
          )
        )}
      </div>
    </div>
  )
}
