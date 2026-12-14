import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { setupServer } from 'msw/node'
import { handlers } from '@/mocks/handlers'
import { App } from './App'
import { router } from './router'

// Comme le vrai backend, l'inscription n'ouvre pas de session (mock fidèle) :
// la page d'inscription doit connecter l'utilisateur puis l'envoyer compléter son profil.
const server = setupServer(...handlers)
const fetchOriginal = globalThis.fetch

beforeAll(() => {
  globalThis.fetch = ((input: RequestInfo | URL, init?: RequestInit) =>
    fetchOriginal(typeof input === 'string' && input.startsWith('/') ? `http://localhost${input}` : input, init)) as typeof fetch
  server.listen({ onUnhandledRequest: 'error' })
})
afterAll(() => {
  server.close()
  globalThis.fetch = fetchOriginal
})

it("après l'inscription, l'utilisateur arrive sur le formulaire de profil de son rôle", async () => {
  const user = userEvent.setup()
  await act(() => router.navigate('/inscription'))
  render(<App />)

  await user.type(await screen.findByLabelText('Prénom'), 'Lina')
  await user.type(screen.getByLabelText('Nom'), 'Martin')
  await user.type(screen.getByLabelText('Adresse e-mail'), 'lina.martin@test.fr')
  await user.type(screen.getByLabelText('Mot de passe (10 caractères minimum)'), 'motdepasse-solide')
  await user.selectOptions(screen.getByLabelText('Je suis'), 'APPRENANT')
  await user.click(screen.getByText(/J'accepte le traitement de mes données personnelles/))
  await user.click(screen.getByRole('button', { name: 'Créer mon compte' }))

  expect(await screen.findByRole('heading', { name: 'Votre profil : Apprenant' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/profil/completer')
})
