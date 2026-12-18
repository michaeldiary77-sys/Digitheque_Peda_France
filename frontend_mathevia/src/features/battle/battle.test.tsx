import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { ApiError } from '@/shared/api/client'
import { BattlesCard } from '@/features/encadrement/BattlesCard'
import type { BattleVue, EspaceBattles, QuestionBattleVue } from '@/shared/api/types'
import { battleApi } from './api'
import { BattlePage } from './BattlePage'
import { BattlesPage } from './BattlesPage'
import { JouerPage } from './JouerPage'

const joueur = { nom: null, equipe: null, duree_ms: 42_000, fini: true }
const BATTLE: BattleVue = {
  id_battle: 'b1', format: 'DUEL', titre: 'Duel', niveau: '4E', classe: null, code: null, date_limite: '2026-12-19T10:00:00Z',
  terminee: false, questions: 5, joueurs: 1, etat: 'A_JOUER', mon_equipe: null, victoire: null, classement: [], equipes: [], corrections: [],
}
const ESPACE: EspaceBattles = {
  pseudonyme: null, niveau: '4E', duel_possible: true, bilan: { jouees: 0, victoires: 0, reussite: null },
  badges: [{ code: 'ASSIDU', titre: 'Assidu', description: 'Jouer 20 Battles', valeur: 3, objectif: 20, obtenu: false }],
  a_rejoindre: [], en_cours: [], terminees: [],
}
const question = (ordre: number): QuestionBattleVue => ({
  ordre, total: 2, restant_ms: 60_000,
  question: { id_question: `q${ordre}`, ordre, type_question: ordre === 1 ? 'QCM' : 'NUMERIQUE', enonce: `Énoncé ${ordre}`, options: ordre === 1 ? ['un', 'deux'] : null, plusieurs_reponses: false, points: '1' },
})

function afficher(chemin: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[chemin]}>
        <Routes>
          <Route path="/app/battles" element={<BattlesPage />} />
          <Route path="/app/battles/:id" element={<BattlePage />} />
          <Route path="/app/battles/:id/jouer" element={<JouerPage />} />
          <Route path="/classe" element={<BattlesCard idGroupe="g1" mesQuiz={[{ id: 'r1', titre: 'Fractions' }]} catalogue={[]} />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

afterEach(() => vi.restoreAllMocks())

it('participation volontaire, puis duel avec un code', async () => {
  const espace = vi.spyOn(battleApi, 'espace').mockResolvedValue(ESPACE)
  vi.spyOn(battleApi, 'classement').mockResolvedValue({ niveau: '4E', depuis: '', joueurs: 0, lignes: [] })
  vi.spyOn(battleApi, 'participer').mockImplementation(async () => {
    espace.mockResolvedValue({ ...ESPACE, pseudonyme: 'Renard rapide 12' })
    return { pseudonyme: 'Renard rapide 12' }
  })
  const duel = vi.spyOn(battleApi, 'duel').mockResolvedValue({ ...BATTLE, code: 'AB2CD3' })
  vi.spyOn(battleApi, 'lire').mockResolvedValue({ ...BATTLE, code: 'AB2CD3' })
  const user = afficher('/app/battles')

  expect(await screen.findByText(/C’est facultatif/)).toBeInTheDocument()
  expect(screen.queryByText('Faire un duel')).not.toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Participer aux Battles' }))
  expect(await screen.findByText('Renard rapide 12')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Défier un camarade' }))
  expect(duel.mock.calls[0][0]).toBe(true)
  expect(await screen.findByText('AB2CD3')).toBeInTheDocument()
  expect(screen.getByRole('link', { name: 'Commencer' })).toHaveAttribute('href', '/app/battles/b1/jouer')
})

it('joue les questions, garde la saisie refusée et montre le résultat', async () => {
  const suite = vi.spyOn(battleApi, 'question').mockResolvedValueOnce(question(1)).mockResolvedValue(question(2))
  const repondre = vi.spyOn(battleApi, 'repondre')
    .mockResolvedValueOnce({ est_correcte: true, points: 140, total_points: 140, fini: false })
    .mockRejectedValueOnce(new ApiError(422, 'Écrivez un nombre.'))
    .mockResolvedValueOnce({ est_correcte: false, points: 0, total_points: 140, fini: true })
  vi.spyOn(battleApi, 'lire').mockResolvedValue({
    ...BATTLE, terminee: true, joueurs: 2, etat: 'FINI', victoire: true,
    classement: [{ ...joueur, rang: 1, pseudonyme: 'Moi', moi: true, points: 140, justes: 1 }, { ...joueur, rang: 2, pseudonyme: 'Hibou', moi: false, points: 90, justes: 1 }],
    corrections: [{ enonce: 'Énoncé 2', bonne_reponse: '4', explication: null, est_correcte: false }],
  })
  const user = afficher('/app/battles/b1/jouer')

  expect(await screen.findByText('Énoncé 1')).toBeInTheDocument()
  expect(screen.getByRole('timer')).toHaveTextContent(/^(60|59) s$/)
  await user.click(screen.getByRole('button', { name: 'Valider' }))
  expect(screen.getByRole('alert')).toHaveTextContent('Donnez une réponse')
  expect(repondre).not.toHaveBeenCalled()
  await user.click(screen.getByRole('radio', { name: /deux/ }))
  await user.click(screen.getByRole('button', { name: 'Valider' }))
  expect(repondre).toHaveBeenLastCalledWith('b1', { id_question: 'q1', choix: [2] })
  expect(await screen.findByText('+140 points')).toBeInTheDocument()
  expect(suite).toHaveBeenCalledTimes(1) // le temps de la question suivante ne part pas encore

  await user.click(screen.getByRole('button', { name: 'Question suivante' }))
  const champ = await screen.findByLabelText('Votre réponse numérique')
  await user.type(champ, 'abc')
  await user.click(screen.getByRole('button', { name: 'Valider' }))
  expect(await screen.findByText('Écrivez un nombre.')).toBeInTheDocument()
  expect(champ).toHaveValue('abc')
  await user.click(screen.getByRole('button', { name: 'Passer' }))
  expect(repondre).toHaveBeenLastCalledWith('b1', { id_question: 'q2' })
  await user.click(await screen.findByRole('button', { name: 'Voir le résultat' }))
  expect(await screen.findByText('Gagnée')).toBeInTheDocument()
  expect(screen.getByText('Corrections')).toBeInTheDocument()
})

it('envoie la réponse cochée quand le temps est écoulé', async () => {
  vi.spyOn(battleApi, 'question').mockResolvedValue({ ...question(1), restant_ms: 1200 })
  const repondre = vi.spyOn(battleApi, 'repondre').mockResolvedValue({ est_correcte: true, points: 100, total_points: 100, fini: false })
  const user = afficher('/app/battles/b1/jouer')
  await user.click(await screen.findByRole('radio', { name: /un/ }))
  expect(await screen.findByText('+100 points', undefined, { timeout: 3000 })).toBeInTheDocument()
  expect(repondre).toHaveBeenCalledTimes(1)
  expect(repondre).toHaveBeenCalledWith('b1', { id_question: 'q1', choix: [1] })
})

it('enseignant : lance une Battle en équipes et voit les noms', async () => {
  const liste = vi.spyOn(battleApi, 'deClasse').mockResolvedValue([])
  const lancer = vi.spyOn(battleApi, 'lancerEnClasse').mockImplementation(async () => {
    const b: BattleVue = {
      ...BATTLE, format: 'EQUIPES', titre: 'Fractions', etat: null, equipes: [{ equipe: 1, joueurs: 1, points_moyens: 250 }],
      classement: [{ ...joueur, rang: 1, pseudonyme: 'Hibou', nom: 'Aina Rakoto', equipe: 1, moi: false, points: 250, justes: 2 }],
    }
    liste.mockResolvedValue([b])
    return b
  })
  const user = afficher('/classe')
  expect(await screen.findByText(/Aucune Battle/)).toBeInTheDocument()
  expect(screen.getByRole('button', { name: 'Lancer la Battle' })).toBeDisabled()
  await user.selectOptions(screen.getByLabelText('Quiz de la Battle'), 'r1')
  await user.click(screen.getByRole('checkbox'))
  await user.click(screen.getByRole('button', { name: 'Lancer la Battle' }))
  expect(lancer).toHaveBeenCalledWith('g1', { id_ressource: 'r1', equipes: true, jours: 7 })
  expect(await screen.findByText(/Aina Rakoto/)).toBeInTheDocument()
  expect(screen.getByText(/250 points en moyenne/)).toBeInTheDocument()
})
