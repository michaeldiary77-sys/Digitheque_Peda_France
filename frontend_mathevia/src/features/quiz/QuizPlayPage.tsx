import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { Wordmark } from '@/shared/components/Wordmark'
import { CURRENT_ATTEMPT_KEY, quizApi, useCurrentAttempt } from './api'

/** Passage d'un quiz : une question à la fois (C10). La correction n'est visible qu'à la fin (C9). */
export function QuizPlayPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: attempt, isLoading } = useCurrentAttempt()
  const [choix, setChoix] = useState<number | null>(null)
  const [manque, setManque] = useState(false)
  const answer = useMutation({
    mutationFn: ({ id, c }: { id: string; c: number }) => quizApi.answer(id, c),
    onSuccess: async (r) => {
      setChoix(null)
      if (r.done) navigate(`/app/quiz/resultat/${r.attemptId}`)
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
    },
  })

  if (isLoading) return <p className="p-8 text-muted" role="status">Chargement…</p>
  if (!attempt) return <Navigate to="/app/quiz" replace />

  const evaluation = attempt.mode === 'EVALUATION'
  const mode = evaluation ? 'Évaluation' : 'Entraînement'
  const derniere = attempt.index === attempt.total - 1

  function valider(e: React.FormEvent) {
    e.preventDefault()
    if (choix === null) return setManque(true)
    setManque(false)
    answer.mutate({ id: attempt!.id, c: choix })
  }

  return (
    <>
      <header className="flex flex-wrap items-center gap-6 border-b border-line bg-surface px-4 py-3 md:px-10">
        <Wordmark to="/app/apprenant" size={26} />
        <b className="flex-1 text-[17px]">{mode} · {attempt.titre}</b>
        <ButtonLink to="/app/quiz" variant="secondary" size="sm">Quitter (reprise possible)</ButtonLink>
      </header>
      <main className="flex flex-wrap gap-7 px-4 py-8 md:px-14">
        <Card className="min-w-[300px] flex-1 self-start !p-8">
          <p className="flex items-center gap-3.5"><Chip>{mode}</Chip><span className="font-semibold text-muted">Question {attempt.index + 1} sur {attempt.total}</span></p>
          <div className="mb-6 mt-3.5"><ProgressBar value={(attempt.index / attempt.total) * 100} label="Avancement" /></div>
          <form onSubmit={valider}>
            <fieldset className="m-0 border-0 p-0">
              <legend className="mb-5 p-0 text-[28px] font-extrabold">{attempt.question.enonce}</legend>
              <div className="flex flex-col gap-3">
                {attempt.question.options.map((o, k) => (
                  <label key={o} className="flex cursor-pointer items-center gap-3.5 rounded-xl border-2 border-line bg-surface px-[18px] py-4 text-lg font-semibold has-[:checked]:border-brand has-[:checked]:bg-tint">
                    <input type="radio" name="reponse" className="h-5 w-5 accent-brand" checked={choix === k} onChange={() => setChoix(k)} />
                    <span className="text-brand">{'ABCD'[k]}.</span> {o}
                  </label>
                ))}
              </div>
            </fieldset>
            {manque && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">Choisissez une réponse avant de valider.</p>}
            <p className="mt-6"><Button type="submit" disabled={answer.isPending}>{derniere ? 'Terminer le quiz' : 'Valider ma réponse'}</Button></p>
          </form>
        </Card>
        <aside className="flex w-full flex-none flex-col gap-5 md:w-80">
          {evaluation ? (
            <Notice tone="warn"><b>Mode évaluation :</b> l'assistant est désactivé pendant la tentative.</Notice>
          ) : (
            <Card title="Besoin d'aide ?">
              <p className="mb-3.5 text-muted">L'assistant IA explique la méthode sans donner la réponse.</p>
              <ButtonLink to="/app/assistant" variant="secondary">Demander à l'assistant</ButtonLink>
            </Card>
          )}
        </aside>
      </main>
    </>
  )
}
