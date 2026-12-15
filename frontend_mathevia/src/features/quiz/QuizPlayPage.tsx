import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Input, Textarea } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import { Wordmark } from '@/shared/components/Wordmark'
import type { ReponsePayload, Retour, TentativeEtat } from '@/shared/api/types'
import { CURRENT_ATTEMPT_KEY, quizApi, useCurrentAttempt } from './api'

const TYPE_LABELS = { QCM: 'Choix multiple', NUMERIQUE: 'Réponse numérique', TEXTE_LIBRE: 'Réponse rédigée' } as const

/** Passage d'un quiz : une question à la fois (C10). La correction n'est visible qu'à la fin (C9). */
export function QuizPlayPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: serveur, isLoading } = useCurrentAttempt()
  const [etat, setEtat] = useState<TentativeEtat | null>(null)
  const [retour, setRetour] = useState<Retour | null>(null)
  const [choix, setChoix] = useState<number[]>([])
  const [saisie, setSaisie] = useState('')
  const [manque, setManque] = useState(false)

  const attempt = etat ?? serveur
  const question = attempt?.question

  const answer = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: ReponsePayload }) => quizApi.repondre(id, payload),
    onSuccess: async (r) => {
      setEtat(r)
      setRetour(r.retour)
      setChoix([])
      setSaisie('')
      setManque(false)
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
    },
  })
  const terminer = useMutation({
    mutationFn: (id: string) => quizApi.terminer(id),
    onSuccess: async (r) => {
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
      navigate(`/app/quiz/resultat/${r.id_tentative}`)
    },
  })

  if (isLoading) return <p className="p-8 text-muted" role="status">Chargement…</p>
  if (!attempt) return <Navigate to="/app/quiz" replace />
  if (attempt.statut === 'TERMINEE') return <Navigate to={`/app/quiz/resultat/${attempt.id_tentative}`} replace />

  const evaluation = attempt.mode === 'EVALUATION'
  const mode = evaluation ? 'Évaluation' : 'Entraînement'
  const avancement = attempt.total > 0 ? (attempt.repondues / attempt.total) * 100 : 0

  function basculer(k: number) {
    if (!question) return
    if (question.plusieurs_reponses) {
      setChoix((c) => (c.includes(k) ? c.filter((x) => x !== k) : [...c, k]))
    } else {
      setChoix([k])
    }
  }

  function valider(e: React.FormEvent) {
    e.preventDefault()
    if (!question) return
    let payload: ReponsePayload
    if (question.type_question === 'QCM') {
      if (choix.length === 0) return setManque(true)
      payload = { id_question: question.id_question, choix: choix.map((k) => k + 1) }
    } else if (question.type_question === 'NUMERIQUE') {
      if (!saisie.trim()) return setManque(true)
      payload = { id_question: question.id_question, valeur: saisie.trim() }
    } else {
      if (!saisie.trim()) return setManque(true)
      payload = { id_question: question.id_question, texte: saisie.trim() }
    }
    setManque(false)
    answer.mutate({ id: attempt.id_tentative, payload })
  }

  const retourVisible = !!retour

  return (
    <>
      <header className="flex flex-wrap items-center gap-6 border-b border-line bg-surface px-4 py-3 md:px-10">
        <Wordmark to="/app/apprenant" size={26} />
        <b className="flex-1 text-[17px]">{mode} · {attempt.titre}</b>
        <ButtonLink to="/app/quiz" variant="secondary" size="sm">Quitter (reprise possible)</ButtonLink>
      </header>
      <main className="flex flex-wrap gap-7 px-4 py-8 md:px-14">
        <Card className="min-w-[300px] flex-1 self-start !p-8">
          <p className="flex items-center gap-3.5">
            <Chip>{mode}</Chip>
            <span className="font-semibold text-muted">
              {question ? `Question ${attempt.repondues + 1} sur ${attempt.total}` : `${attempt.repondues} sur ${attempt.total} répondues`}
            </span>
          </p>
          <div className="mb-6 mt-3.5"><ProgressBar value={avancement} label="Avancement" /></div>

          {retourVisible ? (
            <div aria-live="polite">
              <Chip tone={retour.est_correcte === null ? 'plain' : retour.est_correcte ? 'ok' : 'danger'}>
                {retour.est_correcte === null ? 'Réponse enregistrée' : retour.est_correcte ? 'Juste' : 'À revoir'}
              </Chip>
              <p className="mt-3 text-lg">
                <b>Bonne réponse :</b> <EnonceQuiz texte={retour.bonne_reponse} />
              </p>
              {retour.explication && (
                <p className="mt-2 text-muted"><EnonceQuiz texte={retour.explication} /></p>
              )}
              <div className="mt-6 flex flex-wrap gap-3">
                {attempt.question ? (
                  <Button onClick={() => setRetour(null)}>Question suivante</Button>
                ) : (
                  <Button onClick={() => terminer.mutate(attempt.id_tentative)} disabled={terminer.isPending}>
                    Voir mon résultat
                  </Button>
                )}
              </div>
            </div>
          ) : question ? (
            <form onSubmit={valider}>
              <fieldset className="m-0 border-0 p-0">
                <legend className="mb-2 p-0 text-[28px] font-extrabold"><EnonceQuiz texte={question.enonce} /></legend>
                <p className="mb-5 text-sm text-muted">
                  {TYPE_LABELS[question.type_question]}
                  {question.type_question === 'QCM' && question.plusieurs_reponses ? ' · plusieurs réponses possibles' : ''}
                  {' · '}{Number(question.points)} point{Number(question.points) > 1 ? 's' : ''}
                </p>

                {question.type_question === 'QCM' && question.options ? (
                  <div className="flex flex-col gap-3">
                    {question.options.map((o, k) => (
                      <label key={k} className="flex cursor-pointer items-center gap-3.5 rounded-xl border-2 border-line bg-surface px-[18px] py-4 text-lg font-semibold has-[:checked]:border-brand has-[:checked]:bg-tint">
                        <input
                          type={question.plusieurs_reponses ? 'checkbox' : 'radio'}
                          name="reponse"
                          className="h-5 w-5 accent-brand"
                          checked={choix.includes(k)}
                          onChange={() => basculer(k)}
                        />
                        <span className="text-brand">{'ABCDEFGH'[k]}.</span> <EnonceQuiz texte={o} />
                      </label>
                    ))}
                  </div>
                ) : question.type_question === 'NUMERIQUE' ? (
                  <Input
                    aria-label="Votre réponse numérique"
                    inputMode="decimal"
                    value={saisie}
                    onChange={(e) => setSaisie(e.target.value)}
                    placeholder="Votre réponse"
                  />
                ) : (
                  <Textarea
                    aria-label="Votre réponse rédigée"
                    rows={5}
                    value={saisie}
                    onChange={(e) => setSaisie(e.target.value)}
                    placeholder="Rédigez votre réponse"
                  />
                )}
              </fieldset>

              {manque && (
                <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">
                  {question.type_question === 'QCM' ? 'Choisissez une réponse avant de valider.' : 'Saisissez une réponse avant de valider.'}
                </p>
              )}
              {answer.isError && (
                <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">
                  {answer.error instanceof Error ? answer.error.message : 'La réponse n’a pas pu être enregistrée.'}
                </p>
              )}
              <p className="mt-6">
                <Button type="submit" disabled={answer.isPending}>
                  {attempt.repondues + 1 >= attempt.total ? 'Valider la dernière réponse' : 'Valider ma réponse'}
                </Button>
              </p>
            </form>
          ) : (
            <div>
              <Notice>Toutes les questions sont répondues. Terminez le quiz pour voir votre score.</Notice>
              {terminer.isError && (
                <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">
                  {terminer.error instanceof Error ? terminer.error.message : 'Le quiz n’a pas pu être terminé.'}
                </p>
              )}
              <p className="mt-4">
                <Button onClick={() => terminer.mutate(attempt.id_tentative)} disabled={terminer.isPending}>Terminer le quiz</Button>
              </p>
            </div>
          )}
        </Card>

        <aside className="flex w-full flex-none flex-col gap-5 md:w-80">
          {evaluation ? (
            <Notice tone="warn"><b>Mode évaluation :</b> l'assistant est désactivé et la correction n'apparaît qu'à la fin.</Notice>
          ) : (
            <Card title="Besoin d'aide ?">
              <p className="mb-3.5 text-muted">L'assistant IA explique la méthode sans donner la réponse.</p>
              <ButtonLink to="/app/assistant" variant="secondary">Demander à l'assistant</ButtonLink>
            </Card>
          )}
          {!evaluation && retourVisible && retour.est_correcte === false && (
            <Notice tone="warn">Prenez le temps de comprendre la correction avant de continuer.</Notice>
          )}
        </aside>
      </main>
    </>
  )
}
