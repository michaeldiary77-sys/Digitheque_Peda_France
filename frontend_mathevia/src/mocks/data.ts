// Données d'exemple pour les mocks MSW (aucune donnée réelle, ADR-10).
import type { MonAffectation, NotionProgression, RessourceDetail } from '@/shared/api/types'

export interface MockQuestion {
  id: string
  enonce: string
  options: string[]
  /** Index 0-based de la bonne réponse. */
  bonne: number
  explication: string
}

const NIVEAU_4E = { code: '4E' as const, libelle: '4e' }
const CYCLE_4 = { code: 'CYCLE_4', libelle: 'Cycle 4' }
const MATHS = { code: 'MATHEMATIQUES', libelle: 'Mathématiques' }
const EQUATIONS = { code: 'equations', libelle: 'Équations' }

export const QUIZ_EQUATIONS: { id: string; titre: string; niveau: typeof NIVEAU_4E; questions: MockQuestion[] } = {
  id: 'q-equations',
  titre: 'Équations du premier degré',
  niveau: NIVEAU_4E,
  questions: [
    { id: 'qe-1', enonce: 'Résoudre 3x = 12', options: ['x = 3', 'x = 4', 'x = 9', 'x = 36'], bonne: 1, explication: 'On divise les deux côtés par 3 : x = 12 ÷ 3 = 4.' },
    { id: 'qe-2', enonce: 'Résoudre x + 7 = 15', options: ['x = 7', 'x = 8', 'x = 22', 'x = 9'], bonne: 1, explication: 'On soustrait 7 des deux côtés : x = 15 − 7 = 8.' },
    { id: 'qe-3', enonce: 'Résoudre 2x + 3 = 11', options: ['x = 3', 'x = 4', 'x = 7', 'x = 14'], bonne: 1, explication: 'On soustrait 3 : 2x = 8, puis on divise par 2 : x = 4.' },
    { id: 'qe-4', enonce: 'Résoudre 5x − 4 = 21', options: ['x = 4', 'x = 5', 'x = 17', 'x = 25'], bonne: 1, explication: 'On ajoute 4 : 5x = 25, puis on divise par 5 : x = 5.' },
    { id: 'qe-5', enonce: 'Résoudre x ÷ 2 = 6', options: ['x = 3', 'x = 4', 'x = 8', 'x = 12'], bonne: 3, explication: 'On multiplie les deux côtés par 2 : x = 6 × 2 = 12.' },
  ],
}

export const PROGRESSION_INITIALE: NotionProgression[] = [
  { code: 'fractions', notion: 'Fractions', pourcentage: 72, score: '14.40', score_max: '20.00', quiz: 2, maitrise: 'EN_COURS' },
  { code: 'equations', notion: 'Équations', pourcentage: 55, score: '11.00', score_max: '20.00', quiz: 2, maitrise: 'EN_COURS' },
  { code: 'geometrie', notion: 'Géométrie', pourcentage: 38, score: '7.60', score_max: '20.00', quiz: 1, maitrise: 'A_RENFORCER' },
  { code: 'statistiques', notion: 'Statistiques', pourcentage: 20, score: '4.00', score_max: '20.00', quiz: 1, maitrise: 'A_RENFORCER' },
]

export const AFFECTATIONS_INITIALES: MonAffectation[] = [
  {
    id_affectation: 'a-1',
    groupe: '4e B — Collège Victor Hugo',
    id_ressource: '3',
    id_parcours: null,
    titre: 'Fractions : opérations',
    type_ressource: 'FICHE_METHODE',
    consigne: 'Lire la fiche puis faire le quiz sur les fractions.',
    date_affectation: '2026-11-20T09:00:00Z',
    date_echeance: '2026-12-20T23:59:00Z',
    statut: 'A_FAIRE',
  },
]

function ressource(partial: Partial<RessourceDetail> & Pick<RessourceDetail, 'id_ressource' | 'titre' | 'resume' | 'type_ressource' | 'mention' | 'acces'>): RessourceDetail {
  return {
    discipline: MATHS,
    niveau: NIVEAU_4E,
    cycle: CYCLE_4,
    notions: [EQUATIONS],
    accessible: partial.mention === 'GRATUIT',
    date_publication: '2026-09-01T08:00:00Z',
    indexable: true,
    licence: 'CC BY-SA 4.0',
    source: null,
    detail: null,
    ...partial,
  }
}

export const RESSOURCES: RessourceDetail[] = [
  ressource({
    id_ressource: '1',
    type_ressource: 'FICHE_METHODE',
    titre: 'Équations du 1er degré',
    resume: 'Isoler l’inconnue en annulant chaque opération par son inverse.',
    mention: 'GRATUIT',
    acces: 'PUBLIC',
    detail: {
      objectif: 'Savoir résoudre une équation du type ax + b = c.',
      etapes: ['Regrouper les termes en x', 'Isoler x', 'Vérifier la solution'],
    },
  }),
  ressource({
    id_ressource: '2',
    type_ressource: 'FICHE_METHODE',
    titre: 'Théorème de Pythagore',
    resume: 'Dans un triangle rectangle, le carré de l’hypoténuse est égal à la somme des carrés des deux autres côtés.',
    mention: 'GRATUIT',
    acces: 'PUBLIC',
    notions: [{ code: 'pythagore', libelle: 'Théorème de Pythagore' }],
    detail: {
      objectif: 'Reconnaître et appliquer le théorème de Pythagore.',
      etapes: ['Identifier l’hypoténuse', 'Écrire l’égalité a² + b² = c²', 'Calculer la longueur cherchée'],
    },
  }),
  ressource({
    id_ressource: '3',
    type_ressource: 'FICHE_METHODE',
    titre: 'Fractions : opérations',
    resume: 'Additionner et soustraire des fractions en les mettant au même dénominateur.',
    mention: 'ABONNES',
    acces: 'ABONNE',
    notions: [{ code: 'fractions', libelle: 'Fractions' }],
    detail: {
      objectif: 'Maîtriser les quatre opérations sur les fractions.',
      etapes: ['Chercher un dénominateur commun', 'Additionner les numérateurs', 'Simplifier le résultat'],
    },
  }),
  ressource({
    id_ressource: '4',
    type_ressource: 'LIVRE',
    titre: 'Statistiques : moyenne et médiane',
    resume: 'Comprendre et calculer les indicateurs de position.',
    mention: 'ABONNES',
    acces: 'ABONNE',
    notions: [{ code: 'statistiques', libelle: 'Statistiques' }],
    detail: { nombre_chapitres: 6, isbn: '978-2-000-00000-0' },
  }),
]

export function detailRessource(id: string): RessourceDetail | undefined {
  if (id === QUIZ_EQUATIONS.id) {
    return ressource({
      id_ressource: QUIZ_EQUATIONS.id,
      type_ressource: 'QUIZ',
      titre: QUIZ_EQUATIONS.titre,
      resume: 'Cinq équations du premier degré pour s’entraîner.',
      mention: 'GRATUIT',
      acces: 'CONNECTE',
      detail: { nombre_questions: QUIZ_EQUATIONS.questions.length, duree_minutes: 15 },
    })
  }
  return RESSOURCES.find((r) => r.id_ressource === id)
}

export const QUOTA_TOTAL = 10
