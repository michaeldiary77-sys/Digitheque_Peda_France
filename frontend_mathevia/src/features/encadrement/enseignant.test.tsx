import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { ContenuDetail, CopieDetail, GroupeDetail, SuiviGroupe, TravailVue } from '@/shared/api/types'
import { TravailPage } from '@/features/travail/TravailPage'
import { travailApi } from '@/features/travail/api'
import { encadrementApi } from './api'
import { CopiePage } from './CopiePage'
import { GroupeDetailPage } from './GroupeDetailPage'
import { InvitationsCard } from './InvitationsCard'
import { lireAdresses } from './messages'
import { QuestionsQuiz } from './QuestionsQuiz'

function afficher(el: ReactNode, chemin = '/x/1') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[chemin]}><Routes><Route path="/x/:id" element={el} /></Routes></MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

afterEach(() => vi.restoreAllMocks())

const SANS_AVIS = { raisonnement: null, redaction: null, calculs: null }

describe('invitations', () => {
  it('lit une liste collée, sans doublon, et signale les adresses fausses', () => {
    expect(lireAdresses('A@ecole.fr; b@ecole.fr\na@ecole.fr, faux')).toEqual({ adresses: ['a@ecole.fr', 'b@ecole.fr'], invalides: ['faux'] })
  })

  it('affiche le résultat de chaque adresse', async () => {
    const inviter = vi.spyOn(encadrementApi, 'inviter').mockResolvedValue({
      resultats: [{ email: 'a@ecole.fr', resultat: 'ENVOYEE' }, { email: 'b@ecole.fr', resultat: 'DEJA_MEMBRE' }],
      invitations: [],
    })
    const user = afficher(<InvitationsCard idGroupe="g1" invitations={[]} onChange={async () => {}} />)
    await user.type(screen.getByLabelText('Adresses e-mail des élèves'), 'a@ecole.fr b@ecole.fr')
    await user.click(screen.getByRole('button', { name: 'Envoyer les invitations' }))
    expect(await screen.findByText(/déjà dans la classe/)).toBeInTheDocument()
    expect(inviter).toHaveBeenCalledWith('g1', ['a@ecole.fr', 'b@ecole.fr'])
  })
})

describe('page de la classe', () => {
  const eleve = { id_apprenant: 'e1', nom: 'Rabe', prenom: 'Lina' }
  const notion = { code: 'C3_FRACTIONS', notion: 'Fractions', pourcentage: 33, score: '1', score_max: '3', quiz: 1, maitrise: 'A_RENFORCER' as const }
  const SUIVI: SuiviGroupe = {
    id_groupe: '1', nom: '6e B', notions: [{ ...notion, apprenants: 1 }], a_renforcer: ['C3_FRACTIONS'], evolution: [],
    apprenants: [{ ...eleve, donnees_visibles: true, quiz_termines: 1, pourcentage: 33, notions: [notion], affectations: [] }],
    criteres: [], erreurs: { habitudes: [], questions: [] },
  }
  const titres = async (suivi: SuiviGroupe) => {
    vi.spyOn(encadrementApi, 'groupe').mockResolvedValue({
      id_groupe: '1', nom: '6e B', niveau: '6E', date_creation: '2026-12-01T00:00:00Z', invitations: [], affectations: [],
      apprenants: [{ ...eleve, date_ajout: '2026-12-01T00:00:00Z' }],
    } as unknown as GroupeDetail)
    vi.spyOn(encadrementApi, 'suivi').mockResolvedValue(suivi)
    vi.spyOn(encadrementApi, 'contenus').mockResolvedValue([])
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => Response.json([]))
    afficher(<GroupeDetailPage />)
    await screen.findByText('Résultats par élève')
    return screen.getAllByRole('heading', { level: 2 }).map((h) => h.textContent)
  }

  it('montre les erreurs et les résultats juste après les élèves', async () => {
    expect(await titres(SUIVI)).toEqual([
      'Élèves', 'Erreurs qui reviennent dans la classe', 'Résultats par élève', 'Difficultés communes', 'Évolution de la classe', 'Rigueur des copies',
      'Inviter des élèves', 'Travail donné', 'Donner un travail', 'Battles de la classe',
    ])
  })

  it('reste courte avant le premier quiz', async () => {
    const t = await titres({ ...SUIVI, notions: [], a_renforcer: [] })
    expect(t.slice(0, 3)).toEqual(['Élèves', 'Résultats par élève', 'Inviter des élèves'])
    expect(screen.getByText(/après le premier quiz terminé/)).toBeInTheDocument()
  })
})

const QUIZ: ContenuDetail = {
  id_ressource: 'q1', type_ressource: 'QUIZ', titre: 'Quiz', resume: '', niveau: { code: '6E', libelle: '6e' }, notions: [],
  date_creation: '2026-12-01T00:00:00Z', nombre_questions: 0, classes: [], texte: null, indication: null, corrige: null,
  duree_minutes: null, questions: [], questions_modifiables: true,
}

describe('questions du quiz', () => {
  it('refuse un QCM sans bonne réponse, puis envoie les numéros cochés', async () => {
    const ajouter = vi.spyOn(encadrementApi, 'ajouterQuestion').mockResolvedValue(QUIZ)
    const user = afficher(<QuestionsQuiz contenu={QUIZ} onChange={async () => {}} />)
    await user.type(screen.getByLabelText('Question'), '1 + 1 ?')
    await user.type(screen.getByLabelText('Réponse 1'), '3')
    await user.type(screen.getByLabelText('Réponse 2'), '2')
    await user.click(screen.getByRole('button', { name: 'Ajouter la question' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Cochez la bonne réponse.')
    await user.click(screen.getByLabelText('La réponse 2 est bonne'))
    await user.click(screen.getByRole('button', { name: 'Ajouter la question' }))
    expect(ajouter).toHaveBeenCalledWith('q1', expect.objectContaining({ options: ['3', '2'], bonnes_reponses: [2], points: '1' }))
  })

  it('ne propose plus de modification une fois le quiz donné', () => {
    afficher(<QuestionsQuiz contenu={{ ...QUIZ, questions_modifiables: false }} onChange={async () => {}} />)
    expect(screen.queryByRole('button', { name: 'Ajouter la question' })).toBeNull()
    expect(screen.getByText(/ses questions ne changent plus/)).toBeInTheDocument()
  })
})

describe('correction', () => {
  const COPIE: CopieDetail = {
    id_copie: '1', classe: '6e B', titre: 'Tarte', prenom: 'Aina', nom: 'R.', date_rendu: '2026-12-01T10:00:00Z', en_retard: false,
    note: null, date_correction: null, pages: [], enonce: 'Calcule.', corrige: '3/4', texte: 'Je trouve 3/4', commentaire: null, ...SANS_AVIS,
  }
  it('contrôle la note et envoie la virgule en point', async () => {
    vi.spyOn(encadrementApi, 'copie').mockResolvedValue(COPIE)
    const corriger = vi.spyOn(encadrementApi, 'corriger').mockResolvedValue({ ...COPIE, note: '14.50', date_correction: '2026-12-02T10:00:00Z' })
    const user = afficher(<CopiePage />)
    const note = await screen.findByLabelText('Note sur 20 (facultatif)')
    await user.type(note, '25')
    await user.click(screen.getByRole('button', { name: 'Envoyer la correction' }))
    expect(screen.getByRole('alert')).toHaveTextContent('La note va de 0 à 20')
    await user.clear(note)
    await user.type(note, '14,5')
    await user.click(screen.getByRole('button', { name: 'Envoyer la correction' }))
    expect(await screen.findByText(/Correction enregistrée/)).toBeInTheDocument()
    expect(corriger).toHaveBeenCalledWith('1', { note: '14.5', commentaire: null, ...SANS_AVIS })
  })

  it('accepte une appréciation sans note', async () => {
    vi.spyOn(encadrementApi, 'copie').mockResolvedValue(COPIE)
    const corriger = vi.spyOn(encadrementApi, 'corriger').mockResolvedValue({ ...COPIE, raisonnement: 'BIEN', date_correction: '2026-12-02T10:00:00Z' })
    const user = afficher(<CopiePage />)
    const avis = await screen.findByLabelText('Raisonnement (facultatif)')
    await user.click(screen.getByRole('button', { name: 'Envoyer la correction' }))
    expect(screen.getByRole('alert')).toHaveTextContent('une appréciation')
    await user.selectOptions(avis, 'Bien')
    await user.click(screen.getByRole('button', { name: 'Envoyer la correction' }))
    expect(corriger).toHaveBeenCalledWith('1', { note: null, commentaire: null, ...SANS_AVIS, raisonnement: 'BIEN' })
  })
})

describe("travail de l'élève", () => {
  const TRAVAIL: TravailVue = {
    id_affectation: '1', groupe: '6e B', id_ressource: 'e1', id_parcours: null, titre: 'Tarte', type_ressource: 'EXERCICE', consigne: null,
    date_affectation: '2026-12-01T00:00:00Z', date_echeance: null, statut: 'A_FAIRE', enseignant: 'Mme N.', texte: 'Calcule.',
    indication: null, corrige: null, pages: [], copie: null,
  }
  it('rend une copie', async () => {
    vi.spyOn(travailApi, 'ouvrir').mockResolvedValue(TRAVAIL)
    const rendre = vi.spyOn(travailApi, 'rendre').mockResolvedValue({
      ...TRAVAIL, statut: 'FAIT', copie: { texte: '3/4', date_rendu: '2026-12-02T10:00:00Z', en_retard: false, note: null, commentaire: null, date_correction: null, ...SANS_AVIS },
    })
    const user = afficher(<TravailPage />)
    await user.type(await screen.findByLabelText('Votre réponse'), ' 3/4 ')
    await user.click(screen.getByRole('button', { name: 'Rendre ma copie' }))
    expect(await screen.findByText(/Copie rendue le/)).toBeInTheDocument()
    expect(rendre).toHaveBeenCalledWith('1', '3/4')
  })

  it('montre la note, le commentaire et le corrigé, sans pouvoir modifier', async () => {
    vi.spyOn(travailApi, 'ouvrir').mockResolvedValue({
      ...TRAVAIL, statut: 'FAIT', corrige: 'Il fallait trouver 3/4',
      copie: { texte: 'x', date_rendu: '2026-12-02T10:00:00Z', en_retard: false, note: '12.00', commentaire: 'Revois.', date_correction: '2026-12-03T10:00:00Z', ...SANS_AVIS, redaction: 'A_REVOIR' },
    })
    afficher(<TravailPage />)
    expect(await screen.findByText('12/20')).toBeInTheDocument()
    expect(screen.getByText('Il fallait trouver 3/4')).toBeInTheDocument()
    expect(screen.getByText('À revoir')).toBeInTheDocument()
    expect(screen.queryByText('Calculs')).toBeNull() // pas d'avis
    expect(screen.queryByLabelText('Votre réponse')).toBeNull()
  })
})
