import type { Role } from '@/shared/lib/roles'
import { flags } from '@/shared/lib/featureFlags'

interface NavItem { label: string; to: string }
const abonnement: NavItem[] = flags.abonnement ? [{ label: 'Abonnement', to: '/app/abonnement' }] : []

// Un menu par rôle. Chaque dev ajoute ses entrées ici en même temps que ses routes.
export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  APPRENANT: [
    { label: 'Accueil', to: '/app/apprenant' },
    { label: 'Mes quiz', to: '/app/quiz' },
    { label: 'Assistant IA', to: '/app/assistant' },
    { label: 'Ma progression', to: '/app/progression' },
    { label: 'Ressources', to: '/app/ressources' },
    ...abonnement,
  ],
  PARENT: [{ label: 'Mes enfants', to: '/app/parent' }, { label: 'Ressources', to: '/app/ressources' }, ...abonnement],
  ENSEIGNANT_FORMATEUR: [{ label: 'Mes groupes', to: '/app/enseignant' }, { label: 'Ressources', to: '/app/ressources' }],
  TUTEUR: [{ label: 'Mes apprenants', to: '/app/tuteur' }, { label: 'Ressources', to: '/app/ressources' }],
  CONCEPTEUR: [{ label: 'Atelier', to: '/app/atelier' }, { label: 'Ressources', to: '/app/ressources' }],
  RELECTEUR: [{ label: 'À relire', to: '/app/relecture' }, { label: 'Ressources', to: '/app/ressources' }],
  ADMINISTRATEUR: [{ label: 'Administration', to: '/app/admin' }],
  ADMINISTRATEUR_ETABLISSEMENT: [{ label: 'Établissement', to: '/app/etablissement' }, ...abonnement],
}
