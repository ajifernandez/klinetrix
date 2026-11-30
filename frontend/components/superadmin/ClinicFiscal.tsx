"use client"

import { useState } from 'react'
import { Alert, Badge, Button, Card, Input, Spinner } from '@/components/ui/components'
import { IconFileText, IconCheck, IconX } from '@/components/ui/icons'
import { api } from '@/lib/api'
import { useAction } from '@/lib/hooks'

/** Check which fiscal fields are complete. */
function fiscalStatus(clinic: ClinicFiscalData | null) {
  if (!clinic) return { complete: false, missing: ['razón social', 'NIF/CIF', 'dirección fiscal'] }
  const missing: string[] = []
  if (!clinic.legal_name?.trim()) missing.push('razón social')
  if (!clinic.tax_id?.trim()) missing.push('NIF/CIF')
  if (!clinic.address?.trim()) missing.push('dirección fiscal')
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

  const save = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    act.run(async () => {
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
  }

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
      <div className="flex flex-col gap-4 border-b border-surface-200 pb-4 dark:border-surface-700 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-50 text-brand-700 dark:bg-brand-900/30 dark:text-brand-300">
            <IconFileText className="h-5 w-5" />
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-surface-900 dark:text-surface-100">Datos fiscales</h2>
              {complete ? <Badge variant="success">Completos</Badge> : <Badge variant="danger">Incompletos</Badge>}
            </div>
            <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">
              Identificación, contacto de facturación y numeración de facturas.
            </p>
          </div>
        </div>
        <div className="flex items-center gap-3 sm:justify-end">
          <span className="text-xs font-medium text-surface-500 dark:text-surface-400" data-testid="fiscal-completion">
            {3 - missing.length} de 3 datos obligatorios
          </span>
          {!editing && (
            <Button size="sm" variant="secondary" onClick={() => setEditing(true)}>
              Editar datos fiscales
            </Button>
          )}
        </div>
      </div>

      {!complete && !editing && (
        <Alert variant="warning" className="mb-4">
          <strong>No se puede pasar a un plan de pago</strong> sin datos fiscales completos.
          {' '}Faltan {missing.length} datos obligatorios: {missing.join(', ')}.
        </Alert>
      )}

      {saved && (
        <div role="status" aria-live="polite" className="mb-4">
          <Alert variant="success">✓ Datos fiscales actualizados correctamente.</Alert>
        </div>
      )}

      {editing ? (
        <form onSubmit={save} className="mt-5 space-y-4">
          <div className="grid gap-4 lg:grid-cols-2">
            <FiscalSection title="Identificación fiscal" description="Campos obligatorios para contratar un plan de pago.">
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  id="clinic-fiscal-legal-name"
                  name="legal_name"
                  label="Razón social *"
                  required
                  value={form.legal_name || ''}
                  placeholder="Ej.: Clínica San Juan S.L."
                  onChange={(e) => setForm({ ...form, legal_name: e.target.value })}
                />
                <Input
                  id="clinic-fiscal-tax-id"
                  name="tax_id"
                  label="NIF / CIF *"
                  required
                  value={form.tax_id || ''}
                  placeholder="Ej.: B12345678"
                  onChange={(e) => setForm({ ...form, tax_id: e.target.value })}
                />
                <div className="sm:col-span-2">
                  <Input
                    id="clinic-fiscal-address"
                    name="address"
                    label="Dirección fiscal *"
                    required
                    value={form.address || ''}
                    placeholder="Calle, número, código postal y localidad"
                    onChange={(e) => setForm({ ...form, address: e.target.value })}
                  />
                </div>
              </div>
            </FiscalSection>

            <FiscalSection title="Contacto de facturación" description="Dirección y teléfono de contacto para consultas administrativas.">
              <div className="space-y-4">
                <Input
                  id="clinic-fiscal-email"
                  name="email"
                  label="Email corporativo"
                  type="email"
                  value={form.email || ''}
                  placeholder="Ej.: facturacion@clinica.com"
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
                <Input
                  id="clinic-fiscal-phone"
                  name="phone"
                  label="Teléfono"
                  type="tel"
                  value={form.phone || ''}
                  placeholder="Ej.: +34 912 345 678"
                  onChange={(e) => setForm({ ...form, phone: e.target.value })}
                />
              </div>
            </FiscalSection>

            <FiscalSection title="Numeración de facturas" description="Prefijo identificativo usado en la numeración de facturas.">
              <Input
                id="clinic-fiscal-invoice-prefix"
                name="invoice_prefix"
                label="Prefijo"
                className="max-w-40"
                maxLength={12}
                value={form.invoice_prefix || ''}
                placeholder="F"
                onChange={(e) => setForm({ ...form, invoice_prefix: e.target.value })}
              />
            </FiscalSection>
          </div>

          <div className="flex items-center gap-3 pt-2">
            <Button size="sm" type="submit" disabled={act.busy}>
              {act.busy && <Spinner />}
              Guardar
            </Button>
            <Button size="sm" variant="secondary" onClick={cancel} disabled={act.busy}>
              Cancelar
            </Button>
          </div>
        </form>
      ) : (
        <div className="mt-5 grid gap-4 lg:grid-cols-2">
          <FiscalSection title="Identificación fiscal" description="Datos legales de la clínica.">
            <div className="grid gap-4 sm:grid-cols-2">
              <FiscalField label="Razón social" value={clinicDetail.legal_name} required />
              <FiscalField label="NIF / CIF" value={clinicDetail.tax_id} required />
              <div className="sm:col-span-2">
                <FiscalField label="Dirección fiscal" value={clinicDetail.address} required />
              </div>
            </div>
          </FiscalSection>
          <FiscalSection title="Contacto de facturación" description="Canales de contacto administrativo de la clínica.">
            <div className="grid gap-4 sm:grid-cols-2">
              <FiscalField label="Email corporativo" value={clinicDetail.email} />
              <FiscalField label="Teléfono" value={clinicDetail.phone} />
            </div>
          </FiscalSection>
          <FiscalSection title="Numeración de facturas" description="Identificador para las facturas de la clínica.">
            <FiscalField label="Prefijo" value={clinicDetail.invoice_prefix} />
          </FiscalSection>
        </div>
      )}
    </Card>
  )
}

function FiscalSection({ title, description, children }: { title: string; description: string; children: React.ReactNode }) {
  return (
    <section className="rounded-xl border border-surface-200 bg-surface-50/60 p-4 dark:border-surface-700 dark:bg-surface-900/40" aria-label={title}>
      <h3 className="text-sm font-semibold text-surface-900 dark:text-surface-100">{title}</h3>
      <p className="mt-1 mb-4 text-xs text-surface-500 dark:text-surface-400">{description}</p>
      {children}
    </section>
  )
}

function FiscalField({ label, value, required }: { label: string; value: string | null; required?: boolean }) {
  const isEmpty = !value?.trim()
  return (
    <div data-testid={`fiscal-field-${label.toLowerCase().replaceAll(' ', '-')}`}>
      <div className="mb-1 flex items-center gap-1.5 text-xs text-surface-500 dark:text-surface-400">
        <span>{label}</span>
        {required && <span className="text-danger-500">*</span>}
      </div>
      <div className="flex items-center gap-2">
        {isEmpty ? (
          <span className="text-sm italic text-surface-400">No especificado</span>
        ) : (
          <span className="break-words text-sm font-medium text-surface-900 dark:text-surface-100">{value}</span>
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
