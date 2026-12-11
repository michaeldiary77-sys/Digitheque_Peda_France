import { Link } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { cycleDuNiveau, type Niveau } from '@/shared/lib/niveaux'
import { useSession } from '@/features/auth/useSession'
import { useProgression } from '@/features/progression/api'
import { useQuota } from '@/features/assistant-ia/api'
import { useCurrentAttempt } from './api'

/** Accueil de l'apprenant (US-40). */
export function DashboardPage() {
  const { data: user } = useSession()
  const { data: attempt } = useCurrentAttempt()
  const { data: progression } = useProgression()
  const { data: quota } = useQuota()

  return (
    <>
      <div className="flex flex-wrap items-center gap-3.5">
        <h1 className="text-[32px] font-extrabold">Bonjour {user?.prenom}</h1>
        {user?.niveau && <Chip>{user.niveau} · {cycleDuNiveau(user.niveau as Niveau)}</Chip>}
      </div>
      <div className="mt-5 grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <div className="flex flex-col gap-5">
          {attempt ? (
            <Card>
              <Chip>Quiz en cours</Chip>
              <h2 className="mb-1 mt-3 text-[22px] font-bold">{attempt.titre}</h2>
              <p className="text-muted">Question {attempt.index + 1} sur {attempt.total} · {attempt.mode === 'EVALUATION' ? 'évaluation' : 'entraînement'}</p>
              <div className="my-4"><ProgressBar value={(attempt.index / attempt.total) * 100} label="Avancement" /></div>
              <ButtonLink to="/app/quiz/jouer">Reprendre le quiz</ButtonLink>
            </Card>
          ) : (
            <Card>
              <Chip>Aucun quiz en cours</Chip>
              <h2 className="mb-3.5 mt-3 text-[22px] font-bold">Prêt pour un nouveau quiz ?</h2>
              <ButtonLink to="/app/quiz">Choisir un quiz</ButtonLink>
            </Card>
          )}
          <Card title="Quiz disponibles">
            <p className="text-muted">Retrouvez tous les quiz dans <Link to="/app/quiz">Mes quiz</Link>.</p>
          </Card>
        </div>
        <div className="flex flex-col gap-5">
          <Card title="Ma progression">
            <div className="flex flex-col gap-3">
              {progression?.map((n) => (
                <div key={n.notion}>
                  <div className="flex justify-between text-sm font-semibold"><span>{n.notion}</span><span>{n.pourcentage} %</span></div>
                  <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} tone={n.pourcentage < 30 ? 'danger' : 'brand'} /></div>
                </div>
              ))}
            </div>
            <p className="mt-3.5 text-sm"><Link to="/app/progression">Voir le détail</Link></p>
          </Card>
          <Card title="Assistant IA">
            <p className="mb-3.5 mt-2 text-muted">{quota ? `${quota.restant} question${quota.restant > 1 ? 's' : ''} restante${quota.restant > 1 ? 's' : ''} aujourd'hui` : 'Chargement…'}</p>
            <ButtonLink to="/app/assistant" variant="secondary">Poser une question</ButtonLink>
          </Card>
        </div>
      </div>
    </>
  )
}
