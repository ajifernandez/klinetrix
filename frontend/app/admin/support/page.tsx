'use client';

import { useState, useEffect } from 'react';
import { useSession } from '@/lib/session';
import { api, getIntlLocale } from '@/lib/api';
import SidebarLayout from '@/components/ui/layout';
import { Card, Button, Badge, Input, Textarea, Spinner } from '@/components/ui/components';
import { APP_BRAND_NAME } from '@/lib/brand';
import { useI18n } from '@/lib/i18n';

type Ticket = {
  id: number;
  subject: string;
  category: string;
  status: ClinicTicketStatus;
  priority: string;
  created_at: string;
  updated_at: string;
};

type ClinicTicketStatus = 'open' | 'in_progress' | 'closed';

type Message = {
  id: number;
  body: string;
  is_internal: boolean;
  created_at: string;
  user_id: number;
};

type TicketDetail = Ticket & {
  body: string;
  messages: Message[];
};

const STATUS_COLORS: Record<ClinicTicketStatus, string> = {
  open: 'bg-red-100 text-red-800',
  in_progress: 'bg-blue-100 text-blue-800',
  closed: 'bg-gray-100 text-gray-800',
};

const PRIORITY_COLORS: Record<string, string> = {
  low: 'bg-gray-100 text-gray-800',
  medium: 'bg-blue-100 text-blue-800',
  high: 'bg-orange-100 text-orange-800',
  critical: 'bg-red-100 text-red-800',
};

function clinicStatus(status: string): ClinicTicketStatus {
  if (status === 'in_progress') return 'in_progress';
  if (status === 'resolved' || status === 'closed') return 'closed';
  return 'open';
}

function statusLabel(status: ClinicTicketStatus) {
  const labels: Record<ClinicTicketStatus, string> = { open: 'Abierto', in_progress: 'En progreso', closed: 'Cerrado' };
  return labels[status];
}

function priorityLabel(p: string) {
  const labels: Record<string, string> = { low: 'Baja', medium: 'Media', high: 'Alta', critical: 'Crítica' };
  return labels[p] || p;
}

function NewTicketForm({ onCreated }: { onCreated: () => void }) {
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');
  const [category, setCategory] = useState('general');
  const [priority, setPriority] = useState('medium');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError('');
    try {
      await api('/support/tickets', { method: 'POST', json: { subject, body, category, priority } });
      setSubject(''); setBody(''); setCategory('general'); setPriority('medium');
      onCreated();
    } catch (err: any) {
      setError(err.message || 'Error al crear ticket');
    } finally { setLoading(false); }
  }

  return (
    <Card>
      <h3 className="text-lg font-semibold mb-4">Nuevo ticket de soporte</h3>
      <form onSubmit={handleSubmit} className="space-y-4">
        <Input label="Asunto" value={subject} onChange={(e) => setSubject(e.target.value)} required placeholder="Describe brevemente tu consulta" />
        <div>
          <label className="block text-sm font-medium text-surface-700 mb-1">Categoría</label>
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
            <option value="general">General</option>
            <option value="billing">Facturación</option>
            <option value="technical">Técnico</option>
            <option value="bug">Bug</option>
            <option value="feature_request">Solicitud de función</option>
          </select>
        </div>
        <div>
          <label className="block text-sm font-medium text-surface-700 mb-1">Prioridad</label>
          <select value={priority} onChange={(e) => setPriority(e.target.value)} className="w-full px-3 py-2 border border-surface-300 rounded-lg">
            <option value="low">Baja</option>
            <option value="medium">Media</option>
            <option value="high">Alta</option>
            <option value="critical">Crítica</option>
          </select>
        </div>
        <Textarea label="Descripción" value={body} onChange={(e) => setBody(e.target.value)} required rows={5} placeholder="Describe tu consulta o problema en detalle..." />
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <Button type="submit" disabled={loading}>{loading ? 'Enviando...' : 'Enviar ticket'}</Button>
      </form>
    </Card>
  );
}

function TicketDetail({ ticket, onBack }: { ticket: TicketDetail; onBack: () => void }) {
  const [message, setMessage] = useState('');
  const [sending, setSending] = useState(false);
  const [messages, setMessages] = useState<Message[]>(ticket.messages || []);

  async function sendMessage(e: React.FormEvent) {
    e.preventDefault();
    if (!message.trim()) return;
    setSending(true);
    try {
      const m = await api<Message>(`/support/tickets/${ticket.id}/messages`, { method: 'POST', json: { body: message } });
      setMessages([...messages, m]);
      setMessage('');
    } catch (err) { console.error(err); }
    finally { setSending(false); }
  }

  return (
    <div>
      <Button variant="ghost" onClick={onBack} className="mb-4">← Volver a tickets</Button>
      <Card className="mb-4">
        <div className="flex items-start justify-between mb-2">
          <h2 className="text-xl font-bold">{ticket.subject}</h2>
          <div className="flex gap-2">
            <Badge className={STATUS_COLORS[clinicStatus(ticket.status)]}>{statusLabel(clinicStatus(ticket.status))}</Badge>
            <Badge className={PRIORITY_COLORS[ticket.priority] || ''}>{priorityLabel(ticket.priority)}</Badge>
          </div>
        </div>
        <p className="text-sm text-surface-500 mb-3">Creado el {new Date(ticket.created_at).toLocaleString(getIntlLocale())}</p>
        <div className="bg-surface-50 p-4 rounded-lg whitespace-pre-wrap">{ticket.body}</div>
      </Card>
      <div className="space-y-3 mb-4">
        {messages.map((m) => (
          <div key={m.id} className="bg-surface-50 p-4 rounded-lg">
            <div className="flex justify-between text-xs text-surface-500 mb-2">
              <span>{m.is_internal ? '🔒 Nota interna' : 'Respuesta'}</span>
              <span>{new Date(m.created_at).toLocaleString(getIntlLocale())}</span>
            </div>
            <p className="whitespace-pre-wrap">{m.body}</p>
          </div>
        ))}
        {messages.length === 0 && <p className="text-surface-500 text-center py-4">Aún no hay respuestas</p>}
      </div>
      <Card>
        <h3 className="text-lg font-semibold mb-3">Responder</h3>
        <form onSubmit={sendMessage} className="space-y-3">
          <Textarea value={message} onChange={(e) => setMessage(e.target.value)} rows={3} placeholder="Escribe tu respuesta..." required />
          <Button type="submit" disabled={sending}>{sending ? 'Enviando...' : 'Enviar respuesta'}</Button>
        </form>
      </Card>
    </div>
  );
}

export default function SupportPage() {
  useI18n()
  const session = useSession();
  const [tickets, setTickets] = useState<Ticket[]>([]);
  const [selectedTicket, setSelectedTicket] = useState<TicketDetail | null>(null);
  const [loading, setLoading] = useState(true);

  async function load() {
    try { setTickets(await api<Ticket[]>('/support/tickets')); }
    catch (err) { console.error(err); }
    finally { setLoading(false); }
  }

  useEffect(() => { load(); }, []);

  async function openTicket(id: number) {
    try { setSelectedTicket(await api<TicketDetail>(`/support/tickets/${id}`)); }
    catch (err) { console.error(err); }
  }

  if (!session) return <Spinner />;
  if (loading) return <SidebarLayout title="Soporte"><Spinner /></SidebarLayout>;

  return (
    <SidebarLayout title="Soporte" subtitle={`Contacta con el equipo de ${APP_BRAND_NAME}`}>
      {selectedTicket ? (
        <TicketDetail ticket={selectedTicket} onBack={() => setSelectedTicket(null)} />
      ) : (
        <div className="space-y-6">
          <NewTicketForm onCreated={load} />
          <Card>
            <h3 className="text-lg font-semibold mb-4">Mis tickets ({tickets.length})</h3>
            {tickets.length === 0 ? (
              <p className="text-surface-500 text-center py-8">No tienes tickets. Crea uno arriba.</p>
            ) : (
              <div className="space-y-2">
                {tickets.map((t) => (
                  <button key={t.id} onClick={() => openTicket(t.id)} className="w-full text-left p-3 border border-surface-200 rounded-lg hover:bg-surface-50 transition">
                    <div className="flex items-center justify-between">
                      <div className="flex-1">
                        <p className="font-medium">{t.subject}</p>
                        <p className="text-sm text-surface-500">{new Date(t.created_at).toLocaleDateString(getIntlLocale())}</p>
                      </div>
                      <div className="flex gap-2 ml-4">
                        <Badge className={STATUS_COLORS[clinicStatus(t.status)]}>{statusLabel(clinicStatus(t.status))}</Badge>
                        <Badge className={PRIORITY_COLORS[t.priority] || ''}>{priorityLabel(t.priority)}</Badge>
                      </div>
                    </div>
                  </button>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </SidebarLayout>
  );
}
