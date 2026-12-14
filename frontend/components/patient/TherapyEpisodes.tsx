'use client'

import { useEffect, useState, type FormEvent } from 'react'
import { Alert, Badge, Button, Card, EmptyState, Input, Select, Spinner, Textarea } from '@/components/ui/components'
import { api, fmtDateTime } from '@/lib/api'
import { useAction, useLoad } from '@/lib/hooks'
import { useClinicProfiles } from '@/lib/useClinicProfiles'
import { ConsentCard } from '@/components/patient/PatientAdmin'

type TherapyGoal = {
  id: number
  description: string
  status: 'active' | 'achieved' | 'deferred'
  target_date: string | null
}

type TherapySession = {
  id: number
  performed_at: string
  duration_minutes: number
  session_notes: string | null
  home_program: string | null
  goals_addressed: number[]
  consultation_id: number | null
}

type TherapyEpisode = {
  id: number
  discipline: string
  title: string
  status: 'active' | 'paused' | 'completed'
  started_at: string
  ended_at: string | null
  referral_reason: string | null
  goals: TherapyGoal[]
  sessions: TherapySession[]
}

function localDateTime() {
  const now = new Date()
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export default function TherapyEpisodes({
  patientId,
  clinicSpecialties,
  canRead,
  canWrite,
  hasDataProcessingConsent,
  onDataProcessingConsentChange,
}: {
  patientId: number
  clinicSpecialties: string[]
  canRead: boolean
  canWrite: boolean
  hasDataProcessingConsent: boolean
  onDataProcessingConsentChange: (consented: boolean) => void
}) {
  const episodes = useLoad<TherapyEpisode[]>(
    canRead ? `/doctor/patients/${patientId}/therapy/episodes` : null,
  )
  const { profiles } = useClinicProfiles()
  const actions = useAction()
  const disciplines = profiles.filter((profile) =>
    clinicSpecialties.includes(profile.code)
    && profile.default_modules.includes('therapy_management'),
  )
  const [discipline, setDiscipline] = useState(disciplines[0]?.code || '')
  const [title, setTitle] = useState('')
  const [startedAt, setStartedAt] = useState(localDateTime())
  const [referralReason, setReferralReason] = useState('')
  const [goalEpisodeId, setGoalEpisodeId] = useState<number | null>(null)
  const [goalDescription, setGoalDescription] = useState('')
  const [goalTargetDate, setGoalTargetDate] = useState('')
  const [sessionEpisodeId, setSessionEpisodeId] = useState<number | null>(null)
  const [sessionAt, setSessionAt] = useState(localDateTime())
  const [sessionDuration, setSessionDuration] = useState(45)
  const [sessionNotes, setSessionNotes] = useState('')
  const [homeProgram, setHomeProgram] = useState('')
  const [consultationId, setConsultationId] = useState('')
  const [goalsAddressed, setGoalsAddressed] = useState<number[]>([])

  useEffect(() => {
    if (!discipline && disciplines.length) setDiscipline(disciplines[0].code)
  }, [discipline, disciplines])

  const reload = () => episodes.reload()

  const createEpisode = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const saved = await actions.run(() => api(
      `/doctor/patients/${patientId}/therapy/episodes`,
      {
        method: 'POST',
        json: {
          discipline,
          title: title.trim(),
          started_at: new Date(startedAt).toISOString(),
          referral_reason: referralReason.trim() || null,
        },
      },
    ))
    if (!saved) return
    setTitle('')
    setReferralReason('')
    setStartedAt(localDateTime())
    await reload()
  }

  const createGoal = async (event: FormEvent<HTMLFormElement>, episodeId: number) => {
    event.preventDefault()
    const saved = await actions.run(() => api(
      `/doctor/patients/${patientId}/therapy/episodes/${episodeId}/goals`,
      {
        method: 'POST',
        json: {
          description: goalDescription.trim(),
          target_date: goalTargetDate ? new Date(goalTargetDate).toISOString() : null,
        },
      },
    ))
    if (!saved) return
    setGoalEpisodeId(null)
    setGoalDescription('')
    setGoalTargetDate('')
    await reload()
  }

  const changeGoalStatus = async (episodeId: number, goal: TherapyGoal) => {
    const nextStatus = goal.status === 'active' ? 'achieved' : 'active'
    const saved = await actions.run(() => api(
      `/doctor/patients/${patientId}/therapy/episodes/${episodeId}/goals/${goal.id}`,
      { method: 'PATCH', json: { status: nextStatus } },
    ))
    if (saved) await reload()
  }

  const changeEpisodeStatus = async (episode: TherapyEpisode, nextStatus: string) => {
    const saved = await actions.run(() => api(
      `/doctor/patients/${patientId}/therapy/episodes/${episode.id}`,
      { method: 'PATCH', json: { status: nextStatus } },
    ))
    if (saved) await reload()
  }

  const createSession = async (event: FormEvent<HTMLFormElement>, episodeId: number) => {
    event.preventDefault()
    const saved = await actions.run(() => api(
      `/doctor/patients/${patientId}/therapy/episodes/${episodeId}/sessions`,
      {
        method: 'POST',
        json: {
          performed_at: new Date(sessionAt).toISOString(),
          duration_minutes: sessionDuration,
          session_notes: sessionNotes.trim() || null,
          home_program: homeProgram.trim() || null,
          goals_addressed: goalsAddressed,
          consultation_id: consultationId ? Number(consultationId) : null,
        },
      },
    ))
    if (!saved) return
    setSessionEpisodeId(null)
    setSessionAt(localDateTime())
    setSessionDuration(45)
    setSessionNotes('')
    setHomeProgram('')
    setConsultationId('')
    setGoalsAddressed([])
    await reload()
  }

  const toggleGoal = (goalId: number, checked: boolean) => {
    setGoalsAddressed((current) => checked
      ? [...new Set([...current, goalId])]
      : current.filter((id) => id !== goalId))
  }

  return (
    <div className="space-y-5" data-testid="therapy-episodes">
      <div>
        <h2 className="text-xl font-semibold text-surface-900 dark:text-surface-100">Terapias y rehabilitación</h2>
        <p className="mt-1 text-sm text-surface-500 dark:text-surface-400">Organiza episodios, objetivos, sesiones y notas de evolución por disciplina. Las notas documentan la atención profesional y no generan diagnósticos automáticos.</p>
      </div>

      {!hasDataProcessingConsent && (
        <>
          <Alert variant="warning">Solicita y registra el consentimiento activo de tratamiento de datos antes de crear episodios, objetivos o sesiones.</Alert>
          <ConsentCard patientId={patientId} onDataProcessingConsentChange={onDataProcessingConsentChange} />
        </>
      )}
      {actions.error && <Alert variant="error">{actions.error}</Alert>}

      {canWrite && hasDataProcessingConsent && disciplines.length > 0 && (
        <Card>
          <h3 className="mb-4 text-base font-semibold text-surface-900 dark:text-surface-100">Nuevo episodio</h3>
          <form onSubmit={createEpisode} className="space-y-3">
            <div className="grid gap-3 sm:grid-cols-2">
              <Select
                label="Disciplina"
                value={discipline}
                onChange={(event) => setDiscipline(event.target.value)}
                options={disciplines.map((profile) => ({
                  value: profile.code,
                  label: profile.short_label,
                }))}
              />
              <Input
                label="Título del episodio"
                required
                minLength={2}
                maxLength={160}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
              />
              <Input
                label="Fecha de inicio"
                type="datetime-local"
                required
                value={startedAt}
                onChange={(event) => setStartedAt(event.target.value)}
              />
            </div>
            <Textarea
              label="Motivo o contexto de derivación"
              rows={2}
              maxLength={5000}
              value={referralReason}
              onChange={(event) => setReferralReason(event.target.value)}
            />
            <Button type="submit" disabled={actions.busy || !discipline}>Crear episodio</Button>
          </form>
        </Card>
      )}

      <div>
        <h3 className="mb-3 text-base font-semibold text-surface-900 dark:text-surface-100">Episodios</h3>
        {episodes.loading ? <Spinner /> : episodes.error ? <Alert variant="error">{episodes.error}</Alert> : !episodes.data?.length ? (
          <EmptyState title="Sin episodios terapéuticos" description="Los episodios, objetivos y sesiones aparecerán aquí con su disciplina y fechas." />
        ) : (
          <div className="space-y-4">
            {episodes.data.map((episode) => {
              const profile = profiles.find((candidate) => candidate.code === episode.discipline)
              return (
                <Card key={episode.id} data-testid={`therapy-episode-${episode.id}`}>
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <h4 className="font-semibold text-surface-900 dark:text-surface-100">{episode.title}</h4>
                        <Badge variant={episode.status === 'active' ? 'success' : episode.status === 'paused' ? 'warning' : 'neutral'}>
                          {episode.status === 'active' ? 'Activo' : episode.status === 'paused' ? 'Pausado' : 'Completado'}
                        </Badge>
                      </div>
                      <p className="mt-1 text-xs text-surface-500">
                        {profile?.short_label || episode.discipline} · Inicio {fmtDateTime(episode.started_at)}
                        {episode.ended_at ? ` · Fin ${fmtDateTime(episode.ended_at)}` : ''}
                      </p>
                      {episode.referral_reason && <p className="mt-2 whitespace-pre-wrap text-sm text-surface-600 dark:text-surface-300">{episode.referral_reason}</p>}
                    </div>
                    {canWrite && hasDataProcessingConsent && (
                      <Select
                        label="Estado del episodio"
                        value={episode.status}
                        onChange={(event) => changeEpisodeStatus(episode, event.target.value)}
                        options={[
                          { value: 'active', label: 'Activo' },
                          { value: 'paused', label: 'Pausado' },
                          { value: 'completed', label: 'Completado' },
                        ]}
                      />
                    )}
                  </div>

                  <div className="mt-5 grid gap-5 lg:grid-cols-2">
                    <div>
                      <div className="mb-2 flex items-center justify-between gap-2">
                        <h5 className="text-sm font-semibold text-surface-800 dark:text-surface-200">Objetivos</h5>
                        {canWrite && hasDataProcessingConsent && episode.status === 'active' && (
                          <Button size="sm" variant="secondary" onClick={() => setGoalEpisodeId(goalEpisodeId === episode.id ? null : episode.id)}>
                            {goalEpisodeId === episode.id ? 'Cancelar' : 'Añadir objetivo'}
                          </Button>
                        )}
                      </div>
                      {episode.goals.length ? (
                        <ul className="space-y-2">
                          {episode.goals.map((goal) => (
                            <li key={goal.id} className="flex items-start justify-between gap-3 rounded-lg bg-surface-50 p-3 dark:bg-surface-900/50">
                              <div>
                                <p className={`text-sm ${goal.status === 'achieved' ? 'text-surface-500 line-through' : 'text-surface-800 dark:text-surface-200'}`}>{goal.description}</p>
                                {goal.target_date && <p className="mt-1 text-xs text-surface-500">Objetivo: {fmtDateTime(goal.target_date)}</p>}
                              </div>
                              {canWrite && hasDataProcessingConsent && (
                                <Button size="sm" variant="secondary" onClick={() => changeGoalStatus(episode.id, goal)}>
                                  {goal.status === 'active' ? 'Alcanzado' : 'Reactivar'}
                                </Button>
                              )}
                            </li>
                          ))}
                        </ul>
                      ) : <p className="text-sm text-surface-500">Sin objetivos registrados.</p>}
                      {goalEpisodeId === episode.id && (
                        <form className="mt-3 space-y-3 rounded-lg border border-surface-200 p-3" onSubmit={(event) => createGoal(event, episode.id)}>
                          <Textarea label="Objetivo acordado" rows={2} required minLength={2} maxLength={500} value={goalDescription} onChange={(event) => setGoalDescription(event.target.value)} />
                          <Input label="Fecha objetivo (opcional)" type="date" value={goalTargetDate} onChange={(event) => setGoalTargetDate(event.target.value)} />
                          <Button size="sm" type="submit" disabled={actions.busy}>Guardar objetivo</Button>
                        </form>
                      )}
                    </div>

                    <div>
                      <div className="mb-2 flex items-center justify-between gap-2">
                        <h5 className="text-sm font-semibold text-surface-800 dark:text-surface-200">Sesiones y evolución</h5>
                        {canWrite && hasDataProcessingConsent && episode.status === 'active' && (
                          <Button size="sm" variant="secondary" onClick={() => setSessionEpisodeId(sessionEpisodeId === episode.id ? null : episode.id)}>
                            {sessionEpisodeId === episode.id ? 'Cancelar' : 'Añadir sesión'}
                          </Button>
                        )}
                      </div>
                      {episode.sessions.length ? (
                        <div className="space-y-2">
                          {episode.sessions.map((session) => (
                            <div key={session.id} className="rounded-lg bg-surface-50 p-3 dark:bg-surface-900/50">
                              <p className="text-xs text-surface-500">{fmtDateTime(session.performed_at)} · {session.duration_minutes} min{session.consultation_id ? ` · Cita #${session.consultation_id}` : ''}</p>
                              {session.session_notes && <p className="mt-2 whitespace-pre-wrap text-sm text-surface-700 dark:text-surface-300">{session.session_notes}</p>}
                              {session.home_program && <p className="mt-2 whitespace-pre-wrap text-sm text-surface-600 dark:text-surface-400">Programa acordado: {session.home_program}</p>}
                            </div>
                          ))}
                        </div>
                      ) : <p className="text-sm text-surface-500">Sin sesiones registradas.</p>}
                      {sessionEpisodeId === episode.id && (
                        <form className="mt-3 space-y-3 rounded-lg border border-surface-200 p-3" onSubmit={(event) => createSession(event, episode.id)}>
                          <div className="grid gap-3 sm:grid-cols-2">
                            <Input label="Fecha y hora" type="datetime-local" required value={sessionAt} onChange={(event) => setSessionAt(event.target.value)} />
                            <Input label="Duración (minutos)" type="number" min={5} max={480} required value={sessionDuration} onChange={(event) => setSessionDuration(Number(event.target.value))} />
                          </div>
                          {episode.goals.filter((goal) => goal.status === 'active').length > 0 && (
                            <fieldset>
                              <legend className="mb-1 text-xs font-medium text-surface-600">Objetivos trabajados</legend>
                              <div className="space-y-1">
                                {episode.goals.filter((goal) => goal.status === 'active').map((goal) => (
                                  <label key={goal.id} className="flex items-start gap-2 text-sm text-surface-700 dark:text-surface-300">
                                    <input type="checkbox" checked={goalsAddressed.includes(goal.id)} onChange={(event) => toggleGoal(goal.id, event.target.checked)} />
                                    {goal.description}
                                  </label>
                                ))}
                              </div>
                            </fieldset>
                          )}
                          <Textarea label="Nota de evolución" rows={3} maxLength={5000} value={sessionNotes} onChange={(event) => setSessionNotes(event.target.value)} />
                          <Textarea label="Programa domiciliario acordado (opcional)" rows={2} maxLength={5000} value={homeProgram} onChange={(event) => setHomeProgram(event.target.value)} />
                          <Input label="ID de cita completada (opcional)" type="number" min={1} value={consultationId} onChange={(event) => setConsultationId(event.target.value)} />
                          <Button size="sm" type="submit" disabled={actions.busy}>Guardar sesión</Button>
                        </form>
                      )}
                    </div>
                  </div>
                </Card>
              )
            })}
          </div>
        )}
      </div>
      {!disciplines.length && <p className="text-xs text-surface-500">Selecciona una disciplina terapéutica disponible para habilitar nuevos episodios.</p>}
    </div>
  )
}