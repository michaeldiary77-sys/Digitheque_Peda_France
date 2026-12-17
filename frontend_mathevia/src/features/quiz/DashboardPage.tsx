import { Link } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { useSession } from '@/features/auth/useSession'
import { useAffectations, useProgression } from '@/features/progression/api'
import { useAssistantStatut } from '@/features/assistant-ia/api'
import { STATUT_AFFECTATION_LABELS } from '@/shared/lib/libelles'
import { InvitationsRecues } from '@/features/travail/InvitationsRecues'
import { useCurrentAttempt } from './api'

/** Accueil de l'apprenant (US-40). */
export function DashboardPage() {
  const { data: user } = useSession()
  const { data: attempt } = useCurrentAttempt()
  const { data: progression } = useProgression()
  const { data: affectations } = useAffectations()
  const { data: statutAssistant } = useAssistantStatut()

  const avancement = attempt && attempt.total > 0 ? (attempt.repondues / attempt.total) * 100 : 0

  return (
    <>
      <div className="flex flex-wrap items-center gap-3.5">
        <h1 className="text-[32px] font-extrabold">Bonjour {user?.prenom}</h1>
      </div>
      <InvitationsRecues />
      <div className="mt-5 grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <div className="flex flex-col gap-5">
          {attempt ? (
            <Card>
              <Chip>Quiz en cours</Chip>
              <h2 className="mb-1 mt-3 text-[22px] font-bold">{attempt.titre}</h2>
              <p className="text-muted">
                {attempt.question ? `Question ${attempt.repondues + 1} sur ${attempt.total}` : 'Toutes les questions sont répondues'}
                {' · '}
                {attempt.mode === 'EVALUATION' ? 'évaluation' : 'entraînement'}
              </p>
              <div className="my-4"><ProgressBar value={avancement} label="Avancement" /></div>
              <ButtonLink to="/app/quiz/jouer">Reprendre le quiz</ButtonLink>
            </Card>
          ) : (
            <Card>
              <Chip>Aucun quiz en cours</Chip>
              <h2 className="mb-3.5 mt-3 text-[22px] font-bold">Prêt pour un nouveau quiz ?</h2>
              <ButtonLink to="/app/quiz">Choisir un quiz</ButtonLink>
            </Card>
          )}

          <Card title="Travail donné">
            {affectations?.length ? (
              <ul className="flex flex-col gap-2.5">
                {affectations.slice(0, 3).map((a) => (
                  <li key={a.id_affectation} className="flex flex-wrap items-center gap-2">
                    <Link to={`/app/travail/${a.id_affectation}`} className="flex-1 font-semibold">{a.titre}</Link>
                    <Chip tone={a.statut === 'FAIT' ? 'ok' : a.statut === 'EN_RETARD' ? 'danger' : 'plain'}>
                      {STATUT_AFFECTATION_LABELS[a.statut]}
                    </Chip>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">Aucun travail donné pour le moment.</p>
            )}
            <p className="mt-3.5 text-sm"><Link to="/app/progression">Voir le détail</Link></p>
          </Card>

          <Card title="S’entraîner">
            <p className="mb-3.5 text-muted">Des exercices et des quiz choisis selon votre niveau et vos résultats.</p>
            <ButtonLink to="/app/entrainement" variant="secondary">Voir mes exercices</ButtonLink>
          </Card>
        </div>

        <div className="flex flex-col gap-5">
          <Card title="Ma progression">
            {progression?.length ? (
              <div className="flex flex-col gap-3">
                {progression.slice(0, 5).map((n) => (
                  <div key={n.code}>
                    <div className="flex justify-between text-sm font-semibold"><span>{n.notion}</span><span>{n.pourcentage} %</span></div>
                    <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} tone={n.pourcentage < 50 ? 'danger' : 'brand'} /></div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-muted">Aucune progression pour le moment.</p>
            )}
            <p className="mt-3.5 text-sm"><Link to="/app/progression">Voir le détail</Link></p>
          </Card>

          <Card title="Assistant IA">
            <p className="mb-3.5 mt-2 text-muted">
              {statutAssistant
                ? statutAssistant.actif
                  ? `${statutAssistant.quota_journalier} question${statutAssistant.quota_journalier > 1 ? 's' : ''} par jour.`
                  : statutAssistant.message
                : 'Chargement…'}
            </p>
            <ButtonLink to="/app/assistant" variant="secondary">Poser une question</ButtonLink>
          </Card>
        </div>
      </div>
    </>
  )
}
