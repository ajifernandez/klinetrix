'use client'

import SidebarLayout from '@/components/ui/layout'
import { useState, useEffect, useCallback } from 'react'
import { getApiBase, getIntlLocale, getToken } from '@/lib/api'
import { useI18n } from '@/lib/i18n'
import { confirmDialog } from '@/components/ui/confirm'

const API_BASE = getApiBase()

const DEFAULT_ENTRY = {
  processing_name: '',
  purpose: '',
  data_categories: '',
  recipients: '',
  transfers_outside_eu: false,
  transfer_mechanism: '',
  retention_period: '',
  security_measures: '',
  dpo_name: '',
  dpo_email: '',
  dpo_address: '',
}

export default function DPORegisterPage() {
  useI18n()
  const [entries, setEntries] = useState<any[]>([])
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [editingId, setEditingId] = useState<number | null>(null)
  const [form, setForm] = useState(DEFAULT_ENTRY)
  const [expandedId, setExpandedId] = useState<number | null>(null)
  const [saving, setSaving] = useState(false)

  const token = getToken()

  const fetchEntries = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/rgpd/dpo/register`, {
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        const data = await res.json()
        setEntries(data)
      }
    } catch (e) {
      console.error('Failed to fetch DPO register', e)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    fetchEntries()
  }, [fetchEntries])

  const resetForm = () => {
    setForm(DEFAULT_ENTRY)
    setEditingId(null)
    setShowForm(false)
  }

  const startEdit = (entry: any) => {
    setForm({
      processing_name: entry.processing_name || '',
      purpose: entry.purpose || '',
      data_categories: entry.data_categories || '',
      recipients: entry.recipients || '',
      transfers_outside_eu: entry.transfers_outside_eu || false,
      transfer_mechanism: entry.transfer_mechanism || '',
      retention_period: entry.retention_period || '',
      security_measures: entry.security_measures || '',
      dpo_name: entry.dpo_name || '',
      dpo_email: entry.dpo_email || '',
      dpo_address: entry.dpo_address || '',
    })
    setEditingId(entry.id)
    setShowForm(true)
    setExpandedId(null)
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    try {
      const url = editingId
        ? `${API_BASE}/rgpd/dpo/register/${editingId}`
        : `${API_BASE}/rgpd/dpo/register`
      const method = editingId ? 'PUT' : 'POST'

      const res = await fetch(url, {
        method,
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(form),
      })

      if (res.ok || res.status === 201) {
        resetForm()
        await fetchEntries()
      }
    } catch (e) {
      console.error('Failed to save DPO entry', e)
    } finally {
      setSaving(false)
    }
  }

  const handleDelete = async (id: number) => {
    if (!(await confirmDialog('¿Estás seguro de que quieres eliminar esta entrada del registro?'))) return
    try {
      const res = await fetch(`${API_BASE}/rgpd/dpo/register/${id}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` },
      })
      if (res.ok) {
        await fetchEntries()
      }
    } catch (e) {
      console.error('Failed to delete DPO entry', e)
    }
  }

  const handleReview = async (id: number) => {
    const now = new Date().toISOString()
    const nextReview = new Date(Date.now() + 365 * 24 * 60 * 60 * 1000).toISOString()
    try {
      const res = await fetch(`${API_BASE}/rgpd/dpo/register/${id}`, {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ last_reviewed_at: now, next_review_at: nextReview }),
      })
      if (res.ok) {
        await fetchEntries()
      }
    } catch (e) {
      console.error('Failed to mark as reviewed', e)
    }
  }

  const toggleExpand = (id: number) => {
    setExpandedId(expandedId === id ? null : id)
  }

  if (loading) {
    return (
      <SidebarLayout title="Registro de Procesamiento de Datos" subtitle="Art. 30 RGPD — Registro de actividades de tratamiento">
        <div className="flex items-center justify-center py-20">
          <div className="w-8 h-8 border-2 border-brand-600 border-t-transparent rounded-full animate-spin" />
        </div>
      </SidebarLayout>
    )
  }

  return (
    <SidebarLayout
      title="Registro de Procesamiento de Datos"
      subtitle="Art. 30 RGPD — Registro de actividades de tratamiento"
      rightActions={(
        <button
          onClick={() => setShowForm(true)}
          className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors"
        >
          + Nueva entrada
        </button>
      )}
    >
      <div className="space-y-6">

      {/* Summary Stats */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
          <p className="text-sm text-surface-500 dark:text-surface-400">Total entradas</p>
          <p className="text-2xl font-bold text-surface-900 dark:text-white mt-1">{entries.length}</p>
        </div>
        <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
          <p className="text-sm text-surface-500 dark:text-surface-400">Activas</p>
          <p className="text-2xl font-bold text-success-600 dark:text-success-400 mt-1">
            {entries.filter((e) => e.is_active).length}
          </p>
        </div>
        <div className="p-4 rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800">
          <p className="text-sm text-surface-500 dark:text-surface-400">Transferencias fuera UE</p>
          <p className="text-2xl font-bold text-warning-600 dark:text-warning-400 mt-1">
            {entries.filter((e) => e.transfers_outside_eu).length}
          </p>
        </div>
      </div>

      {/* Form Modal */}
      {showForm && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 p-4">
          <div className="bg-white dark:bg-surface-800 rounded-xl shadow-xl w-full max-w-2xl max-h-[90vh] overflow-y-auto">
            <div className="sticky top-0 bg-white dark:bg-surface-800 border-b border-surface-200 dark:border-surface-700 px-6 py-4 flex items-center justify-between">
              <h2 className="text-lg font-semibold text-surface-900 dark:text-white">
                {editingId ? 'Editar entrada' : 'Nueva entrada'}
              </h2>
              <button
                onClick={resetForm}
                className="text-surface-500 dark:text-surface-400 hover:text-surface-600 dark:hover:text-surface-200"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleSubmit} className="p-6 space-y-4">
              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Nombre del tratamiento *
                </label>
                <input
                  type="text"
                  required
                  value={form.processing_name}
                  onChange={(e) => setForm({ ...form, processing_name: e.target.value })}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: Gestión de pacientes"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Finalidad del tratamiento *
                </label>
                <textarea
                  required
                  value={form.purpose}
                  onChange={(e) => setForm({ ...form, purpose: e.target.value })}
                  rows={2}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: Prestación de servicios médicos y gestión clínica"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Categorías de datos *
                </label>
                <input
                  type="text"
                  required
                  value={form.data_categories}
                  onChange={(e) => setForm({ ...form, data_categories: e.target.value })}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: Identificación, salud, navegación, facturación"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Destinatarios
                </label>
                <input
                  type="text"
                  value={form.recipients}
                  onChange={(e) => setForm({ ...form, recipients: e.target.value })}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: Pacientes, personal médico, autoridades sanitarias"
                />
              </div>

              <div className="flex items-center gap-3">
                <input
                  type="checkbox"
                  id="transfers"
                  checked={form.transfers_outside_eu}
                  onChange={(e) => setForm({ ...form, transfers_outside_eu: e.target.checked })}
                  className="w-4 h-4 text-brand-600 rounded border-surface-300"
                />
                <label htmlFor="transfers" className="text-sm font-medium text-surface-700 dark:text-surface-300">
                  Transferencias fuera de la UE
                </label>
              </div>

              {form.transfers_outside_eu && (
                <div>
                  <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                    Mecanismo de transferencia
                  </label>
                  <select
                    value={form.transfer_mechanism}
                    onChange={(e) => setForm({ ...form, transfer_mechanism: e.target.value })}
                    className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  >
                    <option value="">Seleccionar...</option>
                    <option value="SCC">Cláusulas Contractuales Tipo (SCC)</option>
                    <option value="adequacy">Decisión de adecuación</option>
                    <option value="BCR">Reglas corporativas vinculantes (BCR)</option>
                  </select>
                </div>
              )}

              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Período de retención
                </label>
                <input
                  type="text"
                  value={form.retention_period}
                  onChange={(e) => setForm({ ...form, retention_period: e.target.value })}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: 25 años desde la última consulta"
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-surface-700 dark:text-surface-300 mb-1">
                  Medidas de seguridad
                </label>
                <textarea
                  value={form.security_measures}
                  onChange={(e) => setForm({ ...form, security_measures: e.target.value })}
                  rows={2}
                  className="w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  placeholder="Ej: Cifrado AES-256, TLS 1.2+, RBAC, audit log"
                />
              </div>

              <div className="border-t border-surface-200 dark:border-surface-700 pt-4">
                <h3 className="text-sm font-medium text-surface-700 dark:text-surface-300 mb-3">Contacto DPO</h3>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <input
                    type="text"
                    placeholder="Nombre del DPO"
                    value={form.dpo_name}
                    onChange={(e) => setForm({ ...form, dpo_name: e.target.value })}
                    className="px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  />
                  <input
                    type="email"
                    placeholder="Email del DPO"
                    value={form.dpo_email}
                    onChange={(e) => setForm({ ...form, dpo_email: e.target.value })}
                    className="px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                  />
                </div>
                <input
                  type="text"
                  placeholder="Dirección del DPO"
                  value={form.dpo_address}
                  onChange={(e) => setForm({ ...form, dpo_address: e.target.value })}
                  className="mt-3 w-full px-3 py-2 border border-surface-300 dark:border-surface-600 rounded-lg bg-white dark:bg-surface-700 text-surface-900 dark:text-white text-sm"
                />
              </div>

              <div className="flex justify-end gap-3 pt-4">
                <button
                  type="button"
                  onClick={resetForm}
                  className="px-4 py-2 text-sm text-surface-600 dark:text-surface-300 hover:text-surface-900 dark:hover:text-white transition-colors"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-lg hover:bg-brand-700 transition-colors disabled:opacity-50"
                >
                  {saving ? 'Guardando...' : (editingId ? 'Actualizar' : 'Crear entrada')}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Entries List */}
      {entries.length === 0 ? (
        <div className="p-12 rounded-lg border border-surface-200 dark:border-surface-700 text-center bg-white dark:bg-surface-800">
          <svg className="w-12 h-12 mx-auto text-surface-300 dark:text-surface-600 mb-3" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
          </svg>
          <p className="text-surface-600 dark:text-surface-300 font-medium">Sin entradas en el registro</p>
          <p className="text-sm text-surface-500 dark:text-surface-400 mt-1">
            Crea la primera entrada para cumplir con el Art. 30 RGPD
          </p>
        </div>
      ) : (
        <div className="space-y-3">
          {entries.map((entry) => (
            <div
              key={entry.id}
              className="rounded-lg border border-surface-200 dark:border-surface-700 bg-white dark:bg-surface-800 overflow-hidden"
            >
              <div
                className="px-5 py-4 flex items-center justify-between cursor-pointer hover:bg-surface-50 dark:hover:bg-surface-750"
                onClick={() => toggleExpand(entry.id)}
              >
                <div className="flex items-center gap-3">
                  <div className={`w-2.5 h-2.5 rounded-full ${entry.is_active ? 'bg-success-500' : 'bg-surface-300 dark:bg-surface-600'}`} />
                  <div>
                    <h3 className="font-medium text-surface-900 dark:text-white text-sm">{entry.processing_name}</h3>
                    <p className="text-xs text-surface-500 dark:text-surface-400 truncate max-w-md">
                      {entry.purpose}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {entry.transfers_outside_eu && (
                    <span className="px-2 py-0.5 text-xs font-medium rounded-full bg-warning-100 dark:bg-warning-900/30 text-warning-700 dark:text-warning-300">
                      Fuera UE
                    </span>
                  )}
                  <span className="text-surface-500 dark:text-surface-400">{expandedId === entry.id ? '▲' : '▼'}</span>
                </div>
              </div>

              {expandedId === entry.id && (
                <div className="px-5 py-4 border-t border-surface-200 dark:border-surface-700 space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                    <div>
                      <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Finalidad</p>
                      <p className="text-surface-700 dark:text-surface-200">{entry.purpose}</p>
                    </div>
                    <div>
                      <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Categorías de datos</p>
                      <p className="text-surface-700 dark:text-surface-200">{entry.data_categories}</p>
                    </div>
                    {entry.recipients && (
                      <div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Destinatarios</p>
                        <p className="text-surface-700 dark:text-surface-200">{entry.recipients}</p>
                      </div>
                    )}
                    {entry.retention_period && (
                      <div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Período de retención</p>
                        <p className="text-surface-700 dark:text-surface-200">{entry.retention_period}</p>
                      </div>
                    )}
                    {entry.security_measures && (
                      <div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Medidas de seguridad</p>
                        <p className="text-surface-700 dark:text-surface-200">{entry.security_measures}</p>
                      </div>
                    )}
                    {entry.transfer_mechanism && (
                      <div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Mecanismo de transferencia</p>
                        <p className="text-surface-700 dark:text-surface-200">{entry.transfer_mechanism}</p>
                      </div>
                    )}
                    {entry.dpo_email && (
                      <div>
                        <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">DPO</p>
                        <p className="text-surface-700 dark:text-surface-200">
                          {entry.dpo_name && <>{entry.dpo_name} · </>}
                          {entry.dpo_email}
                        </p>
                      </div>
                    )}
                    <div>
                      <p className="text-xs text-surface-500 dark:text-surface-400 mb-1">Última revisión</p>
                      <p className="text-surface-700 dark:text-surface-200">
                        {entry.last_reviewed_at ? new Date(entry.last_reviewed_at).toLocaleDateString(getIntlLocale()) : 'Sin revisar'}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 pt-3 border-t border-surface-200 dark:border-surface-700">
                    <button
                      onClick={() => startEdit(entry)}
                      className="px-3 py-1.5 text-xs font-medium text-brand-600 dark:text-brand-400 hover:bg-brand-50 dark:hover:bg-brand-900/20 rounded transition-colors"
                    >
                      Editar
                    </button>
                    <button
                      onClick={() => handleReview(entry.id)}
                      className="px-3 py-1.5 text-xs font-medium text-surface-600 dark:text-surface-300 hover:bg-surface-100 dark:hover:bg-surface-700 rounded transition-colors"
                    >
                      Marcar como revisada
                    </button>
                    <button
                      onClick={() => handleDelete(entry.id)}
                      className="px-3 py-1.5 text-xs font-medium text-danger-600 dark:text-danger-400 hover:bg-danger-50 dark:hover:bg-danger-900/20 rounded transition-colors"
                    >
                      Eliminar
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {/* Info Box */}
      <div className="p-4 rounded-lg border border-brand-200 dark:border-brand-800 bg-brand-50 dark:bg-brand-900/10">
        <div className="flex gap-3">
          <svg className="w-5 h-5 text-brand-600 dark:text-brand-400 flex-shrink-0 mt-0.5" fill="none" viewBox="0 0 24 24" stroke="currentColor">
            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
          </svg>
          <div>
            <p className="text-sm font-medium text-brand-900 dark:text-brand-200">Art. 30 RGPD — Registro de actividades de tratamiento</p>
            <p className="text-xs text-brand-700 dark:text-brand-300 mt-1">
              El responsable del tratamiento debe mantener un registro de las actividades de tratamiento que realiza, 
              incluyendo: finalidad, categorías de datos, destinatarios, transferencias internacionales, plazos de 
              eliminación y medidas de seguridad. Este registro debe poder presentarse a la autoridad de control 
              (AEPD) si se le solicita.
            </p>
          </div>
        </div>
      </div>
      </div>
    </SidebarLayout>
  )
}
