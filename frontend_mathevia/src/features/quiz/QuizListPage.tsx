import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Select } from '@/shared/ui/Field'
import { ApiError } from '@/shared/api/client'
import { nombre } from '@/shared/api/types'
import type { ModeQuiz } from '@/shared/api/types'
import { points } from '@/shared/lib/libelles'
import { CURRENT_ATTEMPT_KEY, QUIZ_LIST_KEY, TENTATIVES_KEY, quizApi, useCurrentAttempt } from './api'

/** Liste des quiz et choix du mode (US-40, US-44). */
export function QuizListPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: quizzes, isLoading } = useQuery({ queryKey: QUIZ_LIST_KEY, queryFn: quizApi.list })
  const { data: tentatives } = useQuery({ queryKey: TENTATIVES_KEY, queryFn: () => quizApi.tentatives() })
  const { data: attempt } = useCurrentAttempt()
  const start = useMutation({
    mutationFn: ({ id, mode }: { id: string; mode: ModeQuiz }) => quizApi.start(id, mode),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
      navigate('/app/quiz/jouer')
    },
    // 409 : une tentative est déjà en cours pour ce quiz, on la reprend.
    onError: async (e) => {
      if (e instanceof ApiError && e.status === 409) {
        await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
        navigate('/app/quiz/jouer')
      }
    },
  })

  // L'API range d'abord les quiz du niveau de l'élève : c'est celui qu'on ouvre.
  const [niveau, setNiveau] = useState<string>()
  const niveaux = [...new Map(quizzes?.map((q) => [q.niveau.code, q.niveau.libelle]))]
  const choisi = niveau ?? niveaux[0]?.[0] ?? ''
  const visibles = quizzes?.filter((q) => !choisi || q.niveau.code === choisi)

  const terminees = tentatives?.filter((t) => t.statut === 'TERMINEE') ?? []

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes quiz</h1>
      <Card>
        {isLoading && <p className="text-muted" role="status">Chargement…</p>}
        {quizzes?.length === 0 && <p className="text-muted">Aucun quiz publié pour le moment.</p>}
        {niveaux.length > 1 && (
          <div className="mb-2 max-w-[220px]">
            <Field label="Niveau" htmlFor="quiz-niveau">
              <Select id="quiz-niveau" value={choisi} onChange={(e) => setNiveau(e.target.value)}>
                {niveaux.map(([code, libelle]) => <option key={code} value={code}>{libelle}</option>)}
                <option value="">Tous</option>
              </Select>
            </Field>
          </div>
        )}
        {visibles?.map((q, i) => (
          <div key={q.id_ressource} className={`flex flex-wrap items-center gap-3 py-3 ${i > 0 ? 'border-t border-line' : ''}`}>
            <div className="min-w-[160px] flex-1">
              <b>{q.titre}</b>
              <p className="flex flex-wrap items-center gap-2 text-sm text-muted">
                {q.nombre_questions} question{q.nombre_questions > 1 ? 's' : ''} · {q.niveau.libelle}
                {q.duree_minutes ? ` · ${q.duree_minutes} min` : ''}
                <Chip tone={q.mention === 'GRATUIT' ? 'ok' : 'danger'}>{q.mention === 'GRATUIT' ? 'Gratuit' : 'Abonnés'}</Chip>
              </p>
            </div>
            {!q.accessible ? (
              <span className="text-sm text-muted">Accès réservé aux abonnés</span>
            ) : attempt?.id_ressource === q.id_ressource ? (
              <>
                <ButtonLink to="/app/quiz/jouer" size="sm">Reprendre</ButtonLink>
                <span className="text-sm text-muted">Tentative en cours</span>
              </>
            ) : (
              <>
                <Button variant="secondary" size="sm" disabled={start.isPending} onClick={() => start.mutate({ id: q.id_ressource, mode: 'ENTRAINEMENT' })}>Entraînement</Button>
                <Button size="sm" disabled={start.isPending} onClick={() => start.mutate({ id: q.id_ressource, mode: 'EVALUATION' })}>Évaluation</Button>
              </>
            )}
          </div>
        ))}
        {start.isError && !(start.error instanceof ApiError && start.error.status === 409) && (
          <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">
            {start.error instanceof Error ? start.error.message : 'Le quiz n’a pas pu démarrer.'}
          </p>
        )}
      </Card>
      <p className="mt-3.5 max-w-[640px] text-muted">
        En entraînement, l'assistant IA reste disponible. En évaluation, il est désactivé et la correction n'apparaît qu'à la fin du quiz.
      </p>

      {terminees.length > 0 && (
        <Card title="Mes derniers résultats" className="mt-5">
          <ul className="flex flex-col gap-2.5">
            {terminees.slice(0, 8).map((t) => (
              <li key={t.id_tentative} className="flex flex-wrap items-center gap-2">
                <span className="flex-1 font-semibold">{t.titre}</span>
                <Chip tone="plain">{t.mode === 'EVALUATION' ? 'Évaluation' : 'Entraînement'}</Chip>
                <span className="text-sm text-muted">{t.score !== null ? points(nombre(t.score), nombre(t.score_max)) : '—'}</span>
                <ButtonLink to={`/app/quiz/resultat/${t.id_tentative}`} variant="secondary" size="sm">Voir</ButtonLink>
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  )
}
