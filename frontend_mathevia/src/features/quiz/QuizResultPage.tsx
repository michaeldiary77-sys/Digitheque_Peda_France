import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useParams } from 'react-router-dom'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { Notice } from '@/shared/ui/Notice'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { MathText } from '@/shared/components/MathText'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import { toDecision } from '@/shared/api/client'
import { nombre } from '@/shared/api/types'
import { points as pointsTexte } from '@/shared/lib/libelles'
import { quizApi } from './api'

const TYPE_LABELS = { QCM: 'Choix multiple', NUMERIQUE: 'Réponse numérique', TEXTE_LIBRE: 'Réponse rédigée' } as const

/** Score et correction détaillée, visibles une fois le quiz terminé (C9). */
export function QuizResultPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { data: resultat, error: erreurResultat, isLoading } = useQuery({
    queryKey: ['tentative', id, 'resultat'],
    queryFn: () => quizApi.resultat(id),
    retry: false,
  })
  const { data: correction, error: erreurCorrection } = useQuery({
    queryKey: ['tentative', id, 'correction'],
    queryFn: () => quizApi.correction(id),
    retry: false,
  })
  const autoEvaluer = useMutation({
    mutationFn: ({ idQuestion, juste }: { idQuestion: string; juste: boolean }) => quizApi.autoEvaluer(id, idQuestion, juste),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ['tentative', id, 'correction'] })
      await qc.invalidateQueries({ queryKey: ['tentative', id, 'resultat'] })
    },
  })

  const refus = toDecision(erreurResultat) ?? toDecision(erreurCorrection)
  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (refus) return <AccessDenied decision={refus} />
  if (!resultat) return <p role="alert" className="text-danger-ink">Résultat introuvable.</p>

  const score = nombre(resultat.score)
  const max = nombre(resultat.score_max)
  const pct = max > 0 ? Math.round((score / max) * 100) : 0
  const questions = correction?.questions ?? []

  return (
    <>
      <h1 className="text-[32px] font-extrabold">Quiz terminé</h1>
      <Card className="mt-4">
        <p className="text-[22px] font-extrabold">
          Score : {pointsTexte(score, max)} <span className="text-base font-semibold text-muted">({pct} %)</span>
        </p>
        <div className="mt-3"><ProgressBar value={pct} label="Score" tone={pct < 50 ? 'danger' : 'brand'} /></div>
        <p className="mt-3 text-sm text-muted">
          {resultat.titre} · {resultat.mode === 'EVALUATION' ? 'Évaluation' : 'Entraînement'} · {resultat.repondues} réponse{resultat.repondues > 1 ? 's' : ''} sur {resultat.total}
          {resultat.a_corriger > 0 ? ` · ${resultat.a_corriger} réponse${resultat.a_corriger > 1 ? 's' : ''} à auto-évaluer` : ''}
        </p>
      </Card>

      {correction && correction.mode === 'ENTRAINEMENT' && correction.auto_evaluation_comptee && (
        <Notice tone="warn">
          En entraînement, les réponses rédigées comptent après votre auto-évaluation. Le score peut évoluer.
        </Notice>
      )}

      <h2 className="mb-3 mt-6 text-[22px] font-bold">Correction détaillée</h2>
      <div className="flex flex-col gap-3.5">
        {questions.map((q) => (
          <Card key={q.ordre}>
            <p className="flex flex-wrap items-center gap-2.5">
              <b>{q.ordre}. <EnonceQuiz texte={q.enonce} /></b>
              <Chip tone="plain">{TYPE_LABELS[q.type_question]}</Chip>
              {q.est_correcte === null ? (
                <Chip tone="plain">{q.auto_evaluation === null ? 'À évaluer' : 'Non comptée'}</Chip>
              ) : (
                <Chip tone={q.est_correcte ? 'ok' : 'danger'}>{q.est_correcte ? 'Juste' : 'À revoir'}</Chip>
              )}
              <span className="text-sm text-muted">{pointsTexte(nombre(q.points_obtenus), nombre(q.points))} pt</span>
            </p>

            {q.options && q.type_question === 'QCM' && (
              <ul className="mt-2 flex flex-col gap-1 text-sm">
                {q.options.map((o, k) => (
                  <li key={k} className="flex gap-2">
                    <span className="text-brand">{'ABCDEFGH'[k]}.</span>
                    <EnonceQuiz texte={o} />
                  </li>
                ))}
              </ul>
            )}

            <p className="mt-2">Votre réponse : {q.votre_reponse ? <EnonceQuiz texte={q.votre_reponse} /> : 'aucune'}</p>
            {q.est_correcte !== true && (
              <p className="mt-1">Bonne réponse : <b><EnonceQuiz texte={q.bonne_reponse} /></b></p>
            )}
            {q.explication && <p className="mt-1.5 text-muted"><EnonceQuiz texte={q.explication} /></p>}
            {q.correction_latex && (
              <p className="mt-2 rounded-lg bg-tint px-3 py-2"><MathText latex={q.correction_latex} display /></p>
            )}
            {!q.correction_validee && <p className="mt-1 text-sm text-muted">Correction en attente de validation.</p>}

            {q.peut_s_auto_evaluer && (
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <span className="text-sm font-semibold">Votre réponse était-elle juste ?</span>
                <Button size="sm" disabled={autoEvaluer.isPending} onClick={() => autoEvaluer.mutate({ idQuestion: q.id_question, juste: true })}>
                  Oui
                </Button>
                <Button variant="secondary" size="sm" disabled={autoEvaluer.isPending} onClick={() => autoEvaluer.mutate({ idQuestion: q.id_question, juste: false })}>
                  Non
                </Button>
              </div>
            )}
          </Card>
        ))}
      </div>

      {autoEvaluer.isError && (
        <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">
          {autoEvaluer.error instanceof Error ? autoEvaluer.error.message : "L'auto-évaluation a échoué."}
        </p>
      )}
      {erreurCorrection && !refus && (
        <p className="mt-3 text-sm text-muted">La correction détaillée n'est pas encore disponible.</p>
      )}

      <p className="mt-5 flex flex-wrap gap-3">
        <ButtonLink to="/app/progression">Voir ma progression</ButtonLink>
        <ButtonLink to="/app/quiz" variant="secondary">Retour aux quiz</ButtonLink>
      </p>
    </>
  )
}
