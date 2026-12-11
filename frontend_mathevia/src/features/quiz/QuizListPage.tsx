import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import type { ModeQuiz } from '@/shared/api/types'
import { CURRENT_ATTEMPT_KEY, quizApi, useCurrentAttempt } from './api'

/** Liste des quiz et choix du mode (US-40, US-44). */
export function QuizListPage() {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: quizzes } = useQuery({ queryKey: ['quizzes'], queryFn: quizApi.list })
  const { data: attempt } = useCurrentAttempt()
  const start = useMutation({
    mutationFn: ({ id, mode }: { id: string; mode: ModeQuiz }) => quizApi.start(id, mode),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
      navigate('/app/quiz/jouer')
    },
  })

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes quiz</h1>
      <Card>
        {quizzes?.map((q, i) => (
          <div key={q.id} className={`flex flex-wrap items-center gap-3 py-3 ${i > 0 ? 'border-t border-line' : ''}`}>
            <div className="min-w-[160px] flex-1">
              <b>{q.titre}</b>
              <p className="text-sm text-muted">{q.nbQuestions} questions · {q.niveau}</p>
            </div>
            {!q.disponible ? (
              <span className="text-sm text-muted">Bientôt disponible</span>
            ) : attempt?.quizId === q.id ? (
              <>
                <ButtonLink to="/app/quiz/jouer" size="sm">Reprendre</ButtonLink>
                <Button variant="secondary" size="sm" disabled={start.isPending} onClick={() => start.mutate({ id: q.id, mode: 'ENTRAINEMENT' })}>Recommencer</Button>
              </>
            ) : (
              <>
                <Button variant="secondary" size="sm" disabled={start.isPending} onClick={() => start.mutate({ id: q.id, mode: 'ENTRAINEMENT' })}>Entraînement</Button>
                <Button size="sm" disabled={start.isPending} onClick={() => start.mutate({ id: q.id, mode: 'EVALUATION' })}>Évaluation</Button>
              </>
            )}
          </div>
        ))}
      </Card>
      <p className="mt-3.5 max-w-[640px] text-muted">
        En entraînement, l'assistant IA reste disponible. En évaluation, il est désactivé et la correction n'apparaît qu'à la fin du quiz.
      </p>
    </>
  )
}
