import { Link, useNavigate } from 'react-router-dom'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import type { ModeQuiz } from '@/shared/api/types'
import { CURRENT_ATTEMPT_KEY, quizApi, useCurrentAttempt } from '@/features/quiz/api'

/** Démarre (ou reprend) un quiz, depuis un travail donné ou la bibliothèque. */
export function LancerQuiz({ idRessource }: { idRessource: string }) {
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data: tentative } = useCurrentAttempt()
  const demarrer = useMutation({
    mutationFn: (mode: ModeQuiz) => quizApi.start(idRessource, mode),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: CURRENT_ATTEMPT_KEY })
      navigate('/app/quiz/jouer')
    },
  })

  if (tentative?.id_ressource === idRessource) {
    return <Card title="Quiz en cours"><ButtonLink to="/app/quiz/jouer">Reprendre le quiz</ButtonLink></Card>
  }
  return (
    <Card title="Faire le quiz">
      {tentative ? (
        <p className="text-muted">Un autre quiz est en cours : <Link to="/app/quiz/jouer">terminez-le</Link> d’abord.</p>
      ) : (
        <>
          <p className="mb-3 text-muted">En entraînement, la bonne réponse s’affiche après chaque question. En évaluation, elle n’apparaît qu’à la fin.</p>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" disabled={demarrer.isPending} onClick={() => demarrer.mutate('ENTRAINEMENT')}>Entraînement</Button>
            <Button disabled={demarrer.isPending} onClick={() => demarrer.mutate('EVALUATION')}>Évaluation</Button>
          </div>
        </>
      )}
      {demarrer.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{demarrer.error instanceof Error ? demarrer.error.message : 'Le quiz n’a pas pu démarrer.'}</p>}
    </Card>
  )
}
