import type { Role } from '@/shared/lib/roles'
import { flags } from '@/shared/lib/featureFlags'

interface NavItem { label: string; to: string }
const abonnement: NavItem[] = flags.abonnement ? [{ label: 'Abonnement', to: '/app/abonnement' }] : []
const droits: NavItem = { label: 'Mes droits', to: '/app/mes-droits' }

// Un menu par rôle. Chaque dev ajoute ses entrées ici en même temps que ses routes.
export const NAV_BY_ROLE: Record<Role, NavItem[]> = {
  APPRENANT: [
    { label: 'Accueil', to: '/app/apprenant' },
    { label: 'S’entraîner', to: '/app/entrainement' },
    { label: 'Mes quiz', to: '/app/quiz' },
    { label: 'Battles', to: '/app/battles' },
    { label: 'Assistant IA', to: '/app/assistant' },
    { label: 'Ma progression', to: '/app/progression' },
    { label: 'Mes liens', to: '/app/liens' },
    { label: 'Conseils', to: '/app/orientations' },
    { label: 'Ressources', to: '/app/ressources' },
    ...abonnement,
    droits,
  ],
  PARENT: [
    { label: 'Mes enfants', to: '/app/parent' },
    { label: 'Ressources', to: '/app/ressources' },
    ...abonnement,
    droits,
  ],
  ENSEIGNANT_FORMATEUR: [
    { label: 'Mes classes', to: '/app/enseignant' },
    { label: 'Mes contenus', to: '/app/contenus' },
    { label: 'Copies à corriger', to: '/app/copies' },
    { label: 'Tutorat', to: '/app/tuteur' },
    { label: 'Mes parcours', to: '/app/parcours' },
    { label: 'Ressources', to: '/app/ressources' },
    droits,
  ],
  CONCEPTEUR: [
    { label: 'Atelier', to: '/app/atelier' },
    { label: 'Ressources', to: '/app/ressources' },
    droits,
  ],
  RELECTEUR: [
    { label: 'À relire', to: '/app/relecture' },
    { label: 'Ressources', to: '/app/ressources' },
    droits,
  ],
  ADMINISTRATEUR: [{ label: 'Administration', to: '/app/admin' }, droits],
  ADMINISTRATEUR_ETABLISSEMENT: [
    { label: 'Établissement', to: '/app/etablissement' },
    { label: 'Rapports', to: '/app/etablissement/rapport' },
    ...abonnement,
    droits,
  ],
}
