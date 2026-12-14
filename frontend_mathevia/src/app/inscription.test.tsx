import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { setupServer } from 'msw/node'
import { CODE_MOCK, handlers } from '@/mocks/handlers'
import { App } from './App'
import { router } from './router'

// Inscription en trois étapes : adresse, code reçu par e-mail, puis formulaire du compte.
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

  // Étape 1 : l'adresse
  await user.type(await screen.findByLabelText('Adresse e-mail'), 'lina.martin@test.fr')
  await user.click(screen.getByRole('button', { name: 'Recevoir un code' }))
  expect(await screen.findByText('Un code à 6 chiffres a été envoyé à lina.martin@test.fr.')).toBeInTheDocument()
  expect(screen.queryByLabelText('Prénom')).not.toBeInTheDocument() // pas de formulaire avant le code

  // Étape 2 : un code faux est refusé, le bon ouvre le formulaire
  await user.type(screen.getByLabelText('Code reçu par e-mail'), '000000')
  await user.click(screen.getByRole('button', { name: 'Vérifier le code' }))
  expect(await screen.findByText(/Code incorrect ou expiré/)).toBeInTheDocument()
  await user.clear(screen.getByLabelText('Code reçu par e-mail'))
  await user.type(screen.getByLabelText('Code reçu par e-mail'), CODE_MOCK)
  await user.click(screen.getByRole('button', { name: 'Vérifier le code' }))

  // Étape 3 : le formulaire, adresse déjà vérifiée
  expect(await screen.findByText('Adresse vérifiée : lina.martin@test.fr')).toBeInTheDocument()
  await user.type(screen.getByLabelText('Prénom'), 'Lina')
  await user.type(screen.getByLabelText('Nom'), 'Martin')
  await user.type(screen.getByLabelText('Mot de passe (10 caractères minimum)'), 'motdepasse-solide')
  await user.selectOptions(screen.getByLabelText('Je suis'), 'APPRENANT')
  await user.click(screen.getByText(/J'accepte le traitement de mes données personnelles/))
  await user.click(screen.getByRole('button', { name: 'Créer mon compte' }))

  expect(await screen.findByRole('heading', { name: 'Votre profil : Apprenant' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/profil/completer')
})
