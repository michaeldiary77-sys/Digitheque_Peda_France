import { useQuery } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import { quizApi } from './api'

/** Score et correction détaillée, visibles une fois le quiz terminé (C9). */
export function QuizResultPage() {
  const { id = '' } = useParams()
  const { data, error, isLoading } = useQuery({ queryKey: ['attempt', id, 'result'], queryFn: () => quizApi.result(id), retry: false })

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  const refus = toDecision(error)
  if (refus) return <AccessDenied decision={refus} />
  if (!data) return <p role="alert" className="text-danger-ink">Résultat introuvable.</p>
  const pct = Math.round((data.score / data.total) * 100)

  return (
    <>
      <h1 className="text-[32px] font-extrabold">Quiz terminé</h1>
      <Card className="mt-4">
        <p className="text-[22px] font-extrabold">Score : {data.score} sur {data.total} <span className="text-base font-semibold text-muted">({pct} %)</span></p>
        <div className="mt-3"><ProgressBar value={pct} label="Score" tone={pct < 50 ? 'danger' : 'brand'} /></div>
      </Card>
      <h2 className="mb-3 mt-6 text-[22px] font-bold">Correction détaillée</h2>
      <div className="flex flex-col gap-3.5">
        {data.items.map((it, i) => (
          <Card key={it.enonce}>
            <p className="flex flex-wrap items-center gap-2.5"><b>{i + 1}. {it.enonce}</b><Chip tone={it.juste ? 'ok' : 'danger'}>{it.juste ? 'Juste' : 'À revoir'}</Chip></p>
            <p className="mt-2">Votre réponse : {it.votre ?? 'aucune'}{!it.juste && <> · Bonne réponse : <b>{it.bonne}</b></>}</p>
            <p className="mt-1.5 text-muted">{it.explication}</p>
          </Card>
        ))}
      </div>
      <p className="mt-5 flex flex-wrap gap-3">
        <ButtonLink to="/app/progression">Voir ma progression</ButtonLink>
        <ButtonLink to="/app/quiz" variant="secondary">Retour aux quiz</ButtonLink>
      </p>
    </>
  )
}
