import { act, render, screen, waitFor, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { setupServer } from 'msw/node'
import { handlers } from '@/mocks/handlers'
import { App } from './App'
import { router } from './router'

// Parcours complet d'un apprenant, de la connexion à la correction du quiz, contre les mocks MSW.
const server = setupServer(...handlers)
const fetchOriginal = globalThis.fetch

beforeAll(() => {
  // jsdom n'a pas d'URL de base : on préfixe les appels relatifs (/api/...) pour que MSW les intercepte.
  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
    fetchOriginal(typeof input === 'string' && input.startsWith('/') ? `http://localhost${input}` : input, init)) as typeof fetch
  server.listen({ onUnhandledRequest: 'error' })
})
afterAll(() => {
  server.close()
  globalThis.fetch = fetchOriginal
})

const aller = (to: string) => act(() => router.navigate(to))

describe('parcours apprenant', () => {
  it('se connecte, passe un quiz en évaluation, consulte la correction, interroge l\'assistant', async () => {
    const user = userEvent.setup()
    await aller('/connexion')
    render(<App />)

    // Connexion (n'importe quels identifiants avec les mocks)
    await user.type(await screen.findByLabelText('Adresse e-mail'), 'camille@test.fr')
    await user.type(screen.getByLabelText('Mot de passe'), 'motdepasse')
    await user.click(screen.getByRole('button', { name: 'Se connecter' }))
    expect(await screen.findByRole('heading', { name: 'Bonjour Camille' })).toBeInTheDocument()

    // Quiz en mode évaluation : l'assistant est désactivé pendant la tentative (C60, C62)
    await user.click(within(screen.getByRole('navigation', { name: "Navigation de l'espace" })).getByRole('link', { name: 'Mes quiz' }))
    await user.click(await screen.findByRole('button', { name: 'Évaluation' }))
    expect(await screen.findByText(/l'assistant est désactivé et la correction n'apparaît qu'à la fin/)).toBeInTheDocument()

    for (let i = 0; i < 5; i++) {
      await screen.findByText(`Question ${i + 1} sur 5`)
      const radios = screen.getAllByRole('radio')
      await user.click(radios[i === 4 ? 3 : 1]) // bonne réponse : option B, sauf à la question 5 (option D)
      await user.click(screen.getByRole('button', { name: i === 4 ? 'Valider la dernière réponse' : 'Valider ma réponse' }))
    }
    await user.click(await screen.findByRole('button', { name: 'Terminer le quiz' }))

    // Correction détaillée, visible une fois le quiz terminé (C9)
    expect(await screen.findByRole('heading', { name: 'Quiz terminé' })).toBeInTheDocument()
    expect(screen.getByText(/Score : 5 \/ 5/)).toBeInTheDocument()

    // Assistant : réponse avec sources citées, quota décompté
    await aller('/app/assistant')
    await user.type(await screen.findByLabelText('Votre question'), 'théorème de Pythagore')
    await user.click(screen.getByRole('button', { name: 'Envoyer' }))
    expect(await screen.findByText(/hypoténuse/)).toBeInTheDocument()
    expect(screen.getAllByText('Théorème de Pythagore').length).toBeGreaterThan(0)
    await waitFor(() => expect(screen.getByText('10 questions par jour')).toBeInTheDocument())

    // Ressource réservée aux abonnés : refus expliqué
    await aller('/app/ressources/3')
    expect(await screen.findByText('Cette ressource est réservée aux abonnés.')).toBeInTheDocument()
    expect(within(screen.getByRole('status')).getByRole('link', { name: 'Voir les offres' })).toBeInTheDocument()
  }, 30_000)
})
