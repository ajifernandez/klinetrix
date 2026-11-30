'use client';

import { useState, useEffect } from 'react';
import { useSession } from '@/lib/session';
import { api } from '@/lib/api';
import SidebarLayout from '@/components/ui/layout';
import { Card, Badge, Input, Spinner } from '@/components/ui/components';

type AuditLog = {
  id: number;
  user_id: number | null;
  user_email: string;
  action: string;
  resource_type: string;
  resource_id: number | string | null;
  patient_id: number | null;
  clinic_id: number | null;
  ip_address: string | null;
  created_at: string;
  details: string | null;
  support_access_session_id: number | null;
};

function actionBadge(action: string) {
  const lower = action.toLowerCase();
  if (lower.includes('create') || lower.includes('add')) return <Badge variant="success">{action}</Badge>;
  if (lower.includes('update') || lower.includes('edit')) return <Badge variant="info">{action}</Badge>;
  if (lower.includes('delete') || lower.includes('cancel')) return <Badge variant="danger">{action}</Badge>;
  if (lower.includes('impersonat') || lower.includes('support_access')) return <Badge variant="warning">{action}</Badge>;
  return <Badge variant="neutral">{action}</Badge>;
}

export default function AdminAuditLogsPage() {
  const session = useSession();
  const [logs, setLogs] = useState<AuditLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState('');
  const [actionFilter, setActionFilter] = useState('');
  const [resourceFilter, setResourceFilter] = useState('');

  async function load() {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      qs.set('limit', '200');
      if (actionFilter) qs.set('action', actionFilter);
      if (resourceFilter) qs.set('resource_type', resourceFilter);
      const path = '/rgpd/audit/logs?' + qs.toString();
      setLogs(await api<AuditLog[]>(path));
    } catch (err) { console.error(err); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, [actionFilter, resourceFilter]);

  const filtered = logs.filter((log) => {
    if (!search) return true;
    const s = search.toLowerCase();
    return (
      (log.user_email || '').toLowerCase().includes(s) ||
      log.action.toLowerCase().includes(s) ||
      (log.resource_type || '').toLowerCase().includes(s) ||
      (log.details || '').toLowerCase().includes(s) ||
      String(log.support_access_session_id || '').includes(s)
    );
  });

  // Collect unique actions and resource types for filter dropdowns
  const actions = Array.from(new Set(logs.map((l) => l.action))).sort();
  const resources = Array.from(new Set(logs.map((l) => l.resource_type).filter(Boolean))).sort();

  if (!session) return <Spinner />;

  return (
    <SidebarLayout title="Auditoría RGPD" subtitle="Registro de accesos a datos clínicos">
      <div className="space-y-6">
        {/* Filters */}
        <Card>
          <div className="flex flex-col md:flex-row gap-3">
            <div className="flex-1">
              <label className="block text-sm font-medium text-surface-700 mb-1">Buscar</label>
              <Input placeholder="Usuario, acción, recurso..." value={search} onChange={(e) => setSearch(e.target.value)} />
            </div>
            <div className="w-full md:w-48">
              <label className="block text-sm font-medium text-surface-700 mb-1">Acción</label>
              <select value={actionFilter} onChange={(e) => setActionFilter(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
                <option value="">Todas</option>
                {actions.map((a) => <option key={a} value={a}>{a}</option>)}
              </select>
            </div>
            <div className="w-full md:w-48">
              <label className="block text-sm font-medium text-surface-700 mb-1">Recurso</label>
              <select value={resourceFilter} onChange={(e) => setResourceFilter(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
                <option value="">Todos</option>
                {resources.map((r) => <option key={r} value={r}>{r}</option>)}
              </select>
            </div>
          </div>
        </Card>

        {/* Stats */}
        <div className="grid grid-cols-3 gap-4">
          <Card><p className="text-2xl font-bold">{logs.length}</p><p className="text-sm text-surface-500">Total registros</p></Card>
          <Card><p className="text-2xl font-bold">{actions.length}</p><p className="text-sm text-surface-500">Tipos de acción</p></Card>
          <Card><p className="text-2xl font-bold">{resources.length}</p><p className="text-sm text-surface-500">Tipos de recurso</p></Card>
        </div>

        {/* Table */}
        {loading ? (
          <Spinner />
        ) : filtered.length === 0 ? (
          <Card><p className="text-surface-500 text-center py-8">No hay registros de auditoría</p></Card>
        ) : (
          <Card>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-surface-200">
                    <th className="text-left py-3 px-4 font-medium text-surface-500">Fecha/Hora</th>
                    <th className="text-left py-3 px-4 font-medium text-surface-500">Usuario</th>
                    <th className="text-left py-3 px-4 font-medium text-surface-500">Acción</th>
                    <th className="text-left py-3 px-4 font-medium text-surface-500">Recurso</th>
                    <th className="text-left py-3 px-4 font-medium text-surface-500">Contexto / detalle</th>
                    <th className="text-left py-3 px-4 font-medium text-surface-500">IP</th>
                  </tr>
                </thead>
                <tbody>
                  {filtered.map((log) => (
                    <tr key={log.id} className="border-b border-surface-100 hover:bg-surface-50">
                      <td className="py-3 px-4 text-surface-600 whitespace-nowrap">
                        {new Date(log.created_at).toLocaleString('es-ES')}
                      </td>
                      <td className="py-3 px-4">
                        <div className="flex items-center gap-2">
                          <div className="w-7 h-7 rounded-full bg-brand-100 flex items-center justify-center text-brand-700 text-xs font-medium">
                            {(log.user_email || '?')[0].toUpperCase()}
                          </div>
                          <span className="text-surface-900">{log.user_email || 'Usuario eliminado'}</span>
                        </div>
                      </td>
                      <td className="py-3 px-4">{actionBadge(log.action)}</td>
                      <td className="py-3 px-4 text-surface-600">
                        {log.resource_type && <span>{log.resource_type}{log.resource_id && ` #${log.resource_id}`}</span>}
                      </td>
                      <td className="py-3 px-4 text-surface-600 min-w-64">
                        {log.support_access_session_id && (
                          <div className="mb-1"><Badge variant="warning">Acceso de soporte · sesión #{log.support_access_session_id}</Badge></div>
                        )}
                        {log.details || '—'}
                      </td>
                      <td className="py-3 px-4 text-surface-500 font-mono text-xs">{log.ip_address || '-'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}
      </div>
    </SidebarLayout>
  );
}
