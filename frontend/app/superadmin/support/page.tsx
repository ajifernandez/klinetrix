'use client';

import { useState, useEffect } from 'react';
import { useSession } from '@/lib/session';
import { api, getIntlLocale } from '@/lib/api';
import SidebarLayout from '@/components/ui/layout';
import { Alert, Card, Button, Badge, Spinner, Textarea } from '@/components/ui/components';
import { APP_BRAND_NAME } from '@/lib/brand';
import { useI18n } from '@/lib/i18n';

type Ticket = {
  id: number;
  subject: string;
  category: string;
  status: string;
  priority: string;
  created_at: string;
  updated_at: string;
};

type TicketMessage = {
  id: number;
  user_id: number;
  body: string;
  is_internal: boolean;
  created_at: string;
};

type TicketDetail = Ticket & {
  clinic_id: number;
  user_id: number;
  body: string;
  messages: TicketMessage[];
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

function TicketReplyForm({ ticketId, onSent }: { ticketId: number; onSent: (message: TicketMessage) => void }) {
  const [body, setBody] = useState('');
  const [isInternal, setIsInternal] = useState(false);
  const [sending, setSending] = useState(false);
  const [error, setError] = useState('');

  async function sendMessage(event: React.FormEvent) {
    event.preventDefault();
    if (!body.trim()) return;

    setSending(true);
    setError('');
    try {
      const message = await api<TicketMessage>(`/support/tickets/${ticketId}/messages`, {
        method: 'POST',
        json: { body: body.trim(), is_internal: isInternal },
      });
      onSent(message);
      setBody('');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo enviar la respuesta. Inténtalo de nuevo.');
    } finally {
      setSending(false);
    }
  }

  return (
    <form onSubmit={sendMessage} className="space-y-3 rounded-lg border border-surface-200 p-4 dark:border-surface-700" data-testid={`support-reply-form-${ticketId}`}>
      <h4 className="text-sm font-semibold text-surface-900 dark:text-surface-100">Responder al creador del ticket</h4>
      <Textarea
        label="Mensaje"
        aria-label="Respuesta al ticket"
        data-testid="support-reply-input"
        value={body}
        onChange={(event) => setBody(event.target.value)}
        rows={3}
        placeholder="Escribe una respuesta para la clínica..."
        required
      />
      <label className="flex items-center gap-2 text-sm text-surface-700 dark:text-surface-300">
        <input
          type="checkbox"
          checked={isInternal}
          onChange={(event) => setIsInternal(event.target.checked)}
          data-testid="support-reply-internal"
        />
        Nota interna (solo visible para {APP_BRAND_NAME})
      </label>
      {error && <Alert variant="error">{error}</Alert>}
      <Button type="submit" disabled={sending || !body.trim()} data-testid="support-reply-submit">
        {sending ? 'Enviando…' : isInternal ? 'Añadir nota interna' : 'Enviar respuesta'}
      </Button>
    </form>
  );
}

export default function SuperadminSupportPage() {
  useI18n()
  const session = useSession();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [stats, setStats] = useState<Stats | null>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [priorityFilter, setPriorityFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [expanded, setExpanded] = useState<number | null>(null);
  const [ticketDetails, setTicketDetails] = useState<Record<number, TicketDetail>>({});
  const [detailLoading, setDetailLoading] = useState<Record<number, boolean>>({});
  const [detailErrors, setDetailErrors] = useState<Record<number, string>>({});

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

  async function loadTicketDetail(ticketId: number) {
    setDetailLoading((current) => ({ ...current, [ticketId]: true }));
    setDetailErrors((current) => ({ ...current, [ticketId]: '' }));
    try {
      const detail = await api<TicketDetail>(`/support/tickets/${ticketId}`);
      setTicketDetails((current) => ({ ...current, [ticketId]: detail }));
    } catch (err) {
      const message = err instanceof Error ? err.message : 'No se pudo cargar el detalle del ticket.';
      setDetailErrors((current) => ({ ...current, [ticketId]: message }));
    } finally {
      setDetailLoading((current) => ({ ...current, [ticketId]: false }));
    }
  }

  function appendTicketMessage(ticketId: number, message: TicketMessage) {
    const detail = ticketDetails[ticketId];
    if (!detail) return;

    const shouldMoveToProgress = detail.status === 'open' || detail.status === 'waiting_customer';
    const nextStatus = shouldMoveToProgress ? 'in_progress' : detail.status;
    setTicketDetails((current) => ({
      ...current,
      [ticketId]: { ...current[ticketId], status: nextStatus, messages: [...current[ticketId].messages, message] },
    }));
    setTickets((current) => current.map((ticket) => ticket.id === ticketId ? { ...ticket, status: nextStatus } : ticket));
    if (shouldMoveToProgress) {
      setStats((current) => {
        if (!current) return current;
        const byStatus = { ...current.by_status };
        byStatus[detail.status] = Math.max(0, (byStatus[detail.status] || 0) - 1);
        byStatus.in_progress = (byStatus.in_progress || 0) + 1;
        return { ...current, by_status: byStatus };
      });
    }
  }

  function toggleTicket(ticketId: number) {
    if (expanded === ticketId) {
      setExpanded(null);
      return;
    }
    setExpanded(ticketId);
    if (!ticketDetails[ticketId] && !detailLoading[ticketId]) {
      loadTicketDetail(ticketId);
    }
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
                  <button
                    type="button"
                    data-testid={`support-ticket-toggle-${t.id}`}
                    aria-expanded={expanded === t.id}
                    aria-controls={expanded === t.id ? `support-ticket-detail-${t.id}` : undefined}
                    onClick={() => toggleTicket(t.id)}
                    className="flex w-full items-center justify-between gap-4 text-left"
                  >
                    <div className="min-w-0 flex-1">
                      <p className="font-medium text-surface-900 dark:text-surface-100">{t.subject}</p>
                      <p className="text-sm text-surface-500">#{t.id} · {t.category} · {new Date(t.created_at).toLocaleDateString(getIntlLocale())}</p>
                      {ticketDetails[t.id] && (
                        <p className="mt-1 line-clamp-2 text-sm text-surface-600 dark:text-surface-300">
                          {ticketDetails[t.id].body}
                        </p>
                      )}
                    </div>
                    <div className="flex shrink-0 items-center gap-2">
                      <Badge className={STATUS_COLORS[t.status] || ''}>{statusLabel(t.status)}</Badge>
                      <Badge className={PRIORITY_COLORS[t.priority] || ''}>{priorityLabel(t.priority)}</Badge>
                      <span className="text-xs font-medium text-brand-700 dark:text-brand-300">
                        {expanded === t.id ? 'Ocultar detalle' : 'Ver detalle'}
                      </span>
                    </div>
                  </button>
                  {expanded === t.id && (
                    <section id={`support-ticket-detail-${t.id}`} aria-label={`Detalle del ticket ${t.id}`} className="mt-4 border-t border-surface-200 pt-4 dark:border-surface-700">
                      {detailLoading[t.id] && (
                        <p role="status" className="flex items-center gap-2 text-sm text-surface-500">
                          <Spinner /> Cargando descripción y conversación…
                        </p>
                      )}
                      {detailErrors[t.id] && (
                        <Alert variant="error" className="mb-4">
                          <div className="flex flex-wrap items-center justify-between gap-3">
                            <span>{detailErrors[t.id]}</span>
                            <Button size="sm" variant="secondary" onClick={() => loadTicketDetail(t.id)}>Reintentar</Button>
                          </div>
                        </Alert>
                      )}
                      {ticketDetails[t.id] && (
                        <div className="space-y-4">
                          <div className="rounded-lg bg-surface-50 p-4 dark:bg-surface-900/60">
                            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                              <h4 className="text-sm font-semibold text-surface-900 dark:text-surface-100">Descripción</h4>
                              <span className="text-xs text-surface-500">
                                Clínica #{ticketDetails[t.id].clinic_id} · Usuario #{ticketDetails[t.id].user_id}
                              </span>
                            </div>
                            <p className="whitespace-pre-wrap break-words text-sm text-surface-700 dark:text-surface-300">
                              {ticketDetails[t.id].body || 'El ticket no incluye una descripción.'}
                            </p>
                          </div>
                          <div>
                            <h4 className="mb-3 text-sm font-semibold text-surface-900 dark:text-surface-100">
                              Conversación ({ticketDetails[t.id].messages?.length || 0})
                            </h4>
                            {ticketDetails[t.id].messages?.length ? (
                              <div className="space-y-3">
                                {[...ticketDetails[t.id].messages]
                                  .sort((a, b) => new Date(a.created_at).getTime() - new Date(b.created_at).getTime())
                                  .map((message) => (
                                    <article
                                      key={message.id}
                                      className={`rounded-lg border p-3 ${message.is_internal
                                        ? 'border-warning-200 bg-warning-50/70 dark:border-warning-800 dark:bg-warning-900/20'
                                        : 'border-surface-200 bg-white dark:border-surface-700 dark:bg-surface-800'}`}
                                    >
                                      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                                        <span className={`text-xs font-semibold ${message.is_internal ? 'text-warning-800 dark:text-warning-300' : 'text-surface-600 dark:text-surface-300'}`}>
                                          {message.is_internal ? 'Nota interna' : 'Respuesta'} · Usuario #{message.user_id}
                                        </span>
                                        <time className="text-xs text-surface-500" dateTime={message.created_at}>
                                          {new Date(message.created_at).toLocaleString(getIntlLocale())}
                                        </time>
                                      </div>
                                      <p className="whitespace-pre-wrap break-words text-sm text-surface-700 dark:text-surface-300">{message.body}</p>
                                    </article>
                                  ))}
                              </div>
                            ) : (
                              <p className="rounded-lg bg-surface-50 px-4 py-3 text-sm text-surface-500 dark:bg-surface-900/60 dark:text-surface-400">
                                Aún no hay respuestas ni notas internas.
                              </p>
                            )}
                          </div>
                          <TicketReplyForm ticketId={t.id} onSent={(message) => appendTicketMessage(t.id, message)} />
                        </div>
                      )}
                      <div className="mt-4 flex flex-wrap gap-2 border-t border-surface-200 pt-4 dark:border-surface-700">
                        <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'in_progress')}>En progreso</Button>
                        <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'waiting_customer')}>Esperando cliente</Button>
                        <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'resolved')}>Resuelto</Button>
                        <Button variant="secondary" size="sm" onClick={() => updateStatus(t.id, 'closed')}>Cerrar</Button>
                      </div>
                    </section>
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
