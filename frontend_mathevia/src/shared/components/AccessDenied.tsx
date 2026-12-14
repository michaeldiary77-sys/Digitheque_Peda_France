import type { DecisionAcces, MotifRefus } from '@/shared/api/types'
import { ButtonLink } from '@/shared/ui/Button'

// Composant de refus unique pour toutes les décisions d'accès (diagramme 7c, C56 à C62).
const ACTIONS: Record<MotifRefus, { label: string; to: string }> = {
  CONNEXION_REQUISE: { label: 'Se connecter', to: '/connexion' },
  COMPTE_NON_ACTIF: { label: 'Comprendre pourquoi', to: '/en-attente' },
  ABONNEMENT_REQUIS: { label: 'Voir les offres', to: '/offres' },
  ABONNEMENT_SUSPENDU: { label: 'Voir mon abonnement', to: '/app/abonnement' },
  CONSENTEMENT_PARENTAL_REQUIS: { label: "Comprendre l'attente", to: '/en-attente' },
  QUOTA_ATTEINT: { label: "Changer d'offre", to: '/offres' },
  EVALUATION_EN_COURS: { label: "Revenir à l'évaluation", to: '/app/quiz/jouer' },
}

export function AccessDenied({ decision }: { decision: DecisionAcces }) {
  const action = decision.motifRefus ? ACTIONS[decision.motifRefus] : undefined
  return (
    <div role="status" className="rounded-xl border border-danger/30 bg-danger/10 p-4">
      <p className="text-sm">{decision.message}</p>
      {action && (
        <p className="mt-3">
          <ButtonLink to={action.to} variant="secondary" size="sm">{action.label}</ButtonLink>
        </p>
      )}
    </div>
  )
}
