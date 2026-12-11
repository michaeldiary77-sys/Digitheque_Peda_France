// Données d'exemple pour les mocks MSW (aucune donnée réelle, ADR-10).
import type { NotionProgress, Resource } from '@/shared/api/types'

export interface MockQuestion { enonce: string; options: string[]; bonne: number; explication: string }

export const QUIZ_EQUATIONS: { id: string; titre: string; niveau: string; questions: MockQuestion[] } = {
  id: 'q-equations',
  titre: 'Équations du premier degré',
  niveau: '4e',
  questions: [
    { enonce: 'Résoudre 3x = 12', options: ['x = 3', 'x = 4', 'x = 9', 'x = 36'], bonne: 1, explication: 'On divise les deux côtés par 3 : x = 12 ÷ 3 = 4.' },
    { enonce: 'Résoudre x + 7 = 15', options: ['x = 7', 'x = 8', 'x = 22', 'x = 9'], bonne: 1, explication: 'On soustrait 7 des deux côtés : x = 15 − 7 = 8.' },
    { enonce: 'Résoudre 2x + 3 = 11', options: ['x = 3', 'x = 4', 'x = 7', 'x = 14'], bonne: 1, explication: 'On soustrait 3 : 2x = 8, puis on divise par 2 : x = 4.' },
    { enonce: 'Résoudre 5x − 4 = 21', options: ['x = 4', 'x = 5', 'x = 17', 'x = 25'], bonne: 1, explication: 'On ajoute 4 : 5x = 25, puis on divise par 5 : x = 5.' },
    { enonce: 'Résoudre x ÷ 2 = 6', options: ['x = 3', 'x = 4', 'x = 8', 'x = 12'], bonne: 3, explication: 'On multiplie les deux côtés par 2 : x = 6 × 2 = 12.' },
  ],
}

export const PROGRESSION_INITIALE: NotionProgress[] = [
  { notion: 'Fractions', pourcentage: 72 },
  { notion: 'Équations', pourcentage: 55 },
  { notion: 'Géométrie', pourcentage: 38 },
  { notion: 'Statistiques', pourcentage: 20 },
]

export const RESSOURCES: Resource[] = [
  { id: '1', titre: 'Équations du 1er degré', niveau: '4e', type: 'Cours', gratuit: true, contenu: "Pour résoudre une équation du type ax + b = c, on isole x : on soustrait b des deux côtés, puis on divise par a. Exemple : 2x + 3 = 11 donne 2x = 8, donc x = 4." },
  { id: '2', titre: 'Théorème de Pythagore', niveau: '4e', type: 'Cours', gratuit: true, contenu: "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme des carrés des deux autres côtés : a² + b² = c²." },
  { id: '3', titre: 'Fractions : opérations', niveau: '5e', type: 'Fiche', gratuit: false, contenu: 'Additionner et soustraire des fractions : on met au même dénominateur.' },
  { id: '4', titre: 'Statistiques : moyenne et médiane', niveau: '3e', type: 'Cours', gratuit: false, contenu: 'La moyenne est la somme des valeurs divisée par leur nombre.' },
]

export const QUOTA_TOTAL = 10
