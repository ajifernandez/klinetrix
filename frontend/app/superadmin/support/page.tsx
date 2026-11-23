'use client';

import { useState, useEffect } from 'react';
import { useSession } from '@/lib/session';
import { api } from '@/lib/api';
import SidebarLayout from '@/components/ui/layout';
import { Card, Button, Badge, Spinner } from '@/components/ui/components';

type Ticket = {
  id: number;
  subject: string;
  category: string;
  status: string;
  priority: string;
  created_at: string;
  updated_at: string;
};

type Stats = {
  total: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_priority: Record<string, number>;
};

const STATUS_COLORS: Record<string, string> = {
  open: 'bg-red-100 text-red-800',
  in_progress: 'bg-blue-100 text-blue-800',
  waiting_customer: 'bg-yellow-100 text-yellow-800',
  resolved: 'bg-green-100 text-green-800',
  closed: 'bg-gray-100 text-gray-800',
};

const PRIORITY_COLORS: Record<string, string> = {
  low: 'bg-gray-100 text-gray-800',
  medium: 'bg-blue-100 text-blue-800',
  high: 'bg-orange-100 text-orange-800',
  critical: 'bg-red-100 text-red-800',
};

function statusLabel(s: string) {
  const labels: Record<string, string> = { open: 'Abierto', in_progress: 'En progreso', waiting_customer: 'Esperando cliente', resolved: 'Resuelto', closed: 'Cerrado' };
  return labels[s] || s;
}

function priorityLabel(p: string) {
  const labels: Record<string, string> = { low: 'Baja', medium: 'Media', high: 'Alta', critical: 'Crítica' };
  return labels[p] || p;
}

export default function SuperadminSupportPage() {
  const session = useSession();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<number | null>(null);

  async function load() {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (statusFilter) qs.set('status_filter', statusFilter);
      if (priorityFilter) qs.set('priority_filter', priorityFilter);
      const q = qs.toString();
      const ticketsPath = '/support/admin/tickets' + (q ? '?' + q : '');
      const [t, s] = await Promise.all([
        api<Ticket[]>(ticketsPath),
        api<Stats>('/support/admin/stats'),
      ]);
      setTickets(t);
      setStats(s);
    } catch (err) { console.error(err); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, [statusFilter, priorityFilter]);

  async function updateStatus(ticketId: number, status: string) {
    try {
      await api(`/support/tickets/${ticketId}`, { method: 'PATCH', json: { status } });
      load();
    } catch (err) { console.error(err); }
  }

  if (!session) return <Spinner />;
  if (loading) return <SidebarLayout title="Tickets soporte"><Spinner /></SidebarLayout>;

  return (
    <SidebarLayout title="Tickets soporte" subtitle="Gestiona los tickets de todas las clínicas">
      <div className="space-y-6">
        {stats && (
          <div className="grid grid-cols-4 gap-4">
            <Card><p className="text-2xl font-bold">{stats.total}</p><p className="text-sm text-surface-500">Total</p></Card>
            <Card><p className="text-2xl font-bold text-red-600">{stats.by_status.open || 0}</p><p className="text-sm text-surface-500">Abiertos</p></Card>
            <Card><p className="text-2xl font-bold text-blue-600">{stats.by_status.in_progress || 0}</p><p className="text-sm text-surface-500">En progreso</p></Card>
            <Card><p className="text-2xl font-bold text-green-600">{stats.by_status.resolved || 0}</p><p className="text-sm text-surface-500">Resueltos</p></Card>
          </div>
        )}
        <Card>
          <div className="flex gap-4">
            <div className="flex-1">
              <label className="block text-sm font-medium text-surface-700 mb-1">Estado</label>
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
                <option value="">Todos</option>
                <option value="open">Abierto</option>
                <option value="in_progress">En progreso</option>
                <option value="waiting_customer">Esperando cliente</option>
                <option value="resolved">Resuelto</option>
                <option value="closed">Cerrado</option>
              </select>
            </div>
            <div className="flex-1">
              <label className="block text-sm font-medium text-surface-700 mb-1">Prioridad</label>
              <select value={priorityFilter} onChange={(e) => setPriorityFilter(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
                <option value="">Todas</option>
                <option value="critical">Crítica</option>
                <option value="high">Alta</option>
                <option value="medium">Media</option>
                <option value="low">Baja</option>
              </select>
            </div>
          </div>
        </Card>
        <Card>
          <h3 className="text-lg font-semibold mb-4">Tickets ({tickets.length})</h3>
          {tickets.length === 0 ? (
            <p className="text-surface-500 text-center py-8">No hay tickets</p>
          ) : (
            <div className="space-y-2">
              {tickets.map((t) => (
                <div key={t.id} className="p-4 border border-surface-200 rounded-lg">
                  <div className="flex items-center justify-between cursor-pointer" onClick={() => setExpanded(expanded === t.id ? null : t.id)}>
                    <div className="flex-1">
                      <p className="font-medium">{t.subject}</p>
                      <p className="text-sm text-surface-500">#{t.id} · {t.category} · {new Date(t.created_at).toLocaleDateString('es-ES')}</p>
                    </div>
                    <div className="flex gap-2 ml-4">
                      <Badge className={STATUS_COLORS[t.status] || ''}>{statusLabel(t.status)}</Badge>
                      <Badge className={PRIORITY_COLORS[t.priority] || ''}>{priorityLabel(t.priority)}</Badge>
                    </div>
                  </div>
                  {expanded === t.id && (
                    <div className="mt-3 pt-3 border-t border-surface-200 flex gap-2">
                      <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'in_progress')}>En progreso</Button>
                      <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'waiting_customer')}>Esperando cliente</Button>
                      <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'resolved')}>Resuelto</Button>
                      <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'closed')}>Cerrar</Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </Card>
        {stats && (
          <div className="grid grid-cols-2 gap-4">
            <Card>
              <h4 className="font-semibold mb-3">Por categoría</h4>
              <div className="space-y-2">
                {Object.entries(stats.by_category).map(([cat, count]) => (
                  <div key={cat} className="flex justify-between text-sm">
                    <span className="capitalize">{cat.replace('_', ' ')}</span>
                    <Badge>{count}</Badge>
                  </div>
                ))}
              </div>
            </Card>
            <Card>
              <h4 className="font-semibold mb-3">Por prioridad</h4>
              <div className="space-y-2">
                {Object.entries(stats.by_priority).map(([pri, count]) => (
                  <div key={pri} className="flex justify-between text-sm">
                    <span className="capitalize">{pri}</span>
                    <Badge className={PRIORITY_COLORS[pri] || ''}>{count}</Badge>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        )}
      </div>
    </SidebarLayout>
  );
}
