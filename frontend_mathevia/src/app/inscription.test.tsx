import { act, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { http, HttpResponse } from 'msw'
import { setupServer } from 'msw/node'
import { CODE_MOCK, handlers } from '@/mocks/handlers'
import { App } from './App'
import { router } from './router'

// Inscription : un seul formulaire (adresse e-mail comprise), puis le code reçu par e-mail.
// L'inscription ouvre la session : on arrive sur le formulaire de profil sans autre requête.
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

  // Étape 1 : tout le formulaire, adresse e-mail comprise
  await user.type(await screen.findByLabelText('Prénom'), 'Lina')
  await user.type(screen.getByLabelText('Nom'), 'Martin')
  await user.type(screen.getByLabelText('Adresse e-mail'), 'lina.martin@test.fr')
  await user.type(screen.getByLabelText('Mot de passe (10 caractères minimum)'), 'motdepasse-solide')
  await user.selectOptions(screen.getByLabelText('Je suis'), 'APPRENANT')
  await user.click(screen.getByText(/J'accepte le traitement de mes données personnelles/))
  await user.click(screen.getByRole('button', { name: 'Recevoir le code de vérification' }))

  // Étape 2 : le code. Revenir au formulaire garde les valeurs saisies.
  expect(await screen.findByText('Un code à 6 chiffres a été envoyé à lina.martin@test.fr.')).toBeInTheDocument()
  await user.click(screen.getByRole('button', { name: 'Modifier mes informations' }))
  expect(await screen.findByLabelText('Prénom')).toHaveValue('Lina')
  expect(screen.getByLabelText('Adresse e-mail')).toHaveValue('lina.martin@test.fr')
  await user.click(screen.getByRole('button', { name: 'Recevoir le code de vérification' }))

  // Un code faux est refusé ; le bon crée le compte
  const cases = () => within(screen.getByRole('group', { name: 'Code reçu par e-mail' })).getAllByRole('textbox')
  await screen.findByRole('group', { name: 'Code reçu par e-mail' })
  expect(cases()).toHaveLength(6)
  await user.type(cases()[0], '000000') // le curseur avance de case en case
  await user.click(screen.getByRole('button', { name: 'Valider et créer mon compte' }))
  expect(await screen.findByText(/Code incorrect ou expiré/)).toBeInTheDocument()
  expect(cases().map((c) => (c as HTMLInputElement).value).join('')).toBe('000000')
  // Coller le code entier le répartit dans les six cases.
  await user.click(cases()[0])
  await user.paste(CODE_MOCK)
  expect(cases().map((c) => (c as HTMLInputElement).value).join('')).toBe(CODE_MOCK)
  // Ni nouvelle connexion ni relecture du compte : un refus (429…) renvoyait vers « Se connecter ».
  const requetes = vi.fn()
  const refuser = () => {
    requetes()
    return new HttpResponse(null, { status: 429 })
  }
  server.use(http.post('/api/auth/connexion', refuser), http.get('/api/profil', refuser))
  await user.click(screen.getByRole('button', { name: 'Valider et créer mon compte' }))

  expect(await screen.findByRole('heading', { name: 'Votre profil : Apprenant' })).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/profil/completer')
  expect(requetes).not.toHaveBeenCalled()
  server.resetHandlers()
})

it('limite de 5 codes par heure : message et délai, on reste sur le formulaire', async () => {
  const user = userEvent.setup()
  await act(() => router.navigate('/inscription'))
  render(<App />)
  await user.type(await screen.findByLabelText('Prénom'), 'Noa')
  await user.type(screen.getByLabelText('Nom'), 'Rabe')
  await user.type(screen.getByLabelText('Adresse e-mail'), 'trop@test.fr')
  await user.type(screen.getByLabelText('Mot de passe (10 caractères minimum)'), 'motdepasse-solide')
  await user.selectOptions(screen.getByLabelText('Je suis'), 'APPRENANT')
  await user.click(screen.getByText(/J'accepte le traitement de mes données personnelles/))
  await user.click(screen.getByRole('button', { name: 'Recevoir le code de vérification' }))

  expect(await screen.findByText(/Trop de codes demandés pour cette adresse \(5 par heure\) : réessayez dans 42 min/)).toBeInTheDocument()
  expect(screen.queryByRole('group', { name: 'Code reçu par e-mail' })).not.toBeInTheDocument()
})

it('mot de passe oublié : code reçu par e-mail, nouveau mot de passe, puis connexion', async () => {
  const user = userEvent.setup()
  await act(() => router.navigate('/mot-de-passe-oublie'))
  render(<App />)
  await user.type(await screen.findByLabelText('Adresse e-mail'), 'lina.martin@test.fr')
  await user.click(screen.getByRole('button', { name: 'Recevoir le code' }))

  const groupe = await screen.findByRole('group', { name: 'Code reçu par e-mail' })
  await user.type(within(groupe).getAllByRole('textbox')[0], '000000')
  await user.type(screen.getByLabelText('Nouveau mot de passe (10 caractères minimum)'), 'nouveau-solide-1')
  await user.type(screen.getByLabelText('Confirmez le mot de passe'), 'autre-chose-1')
  await user.click(screen.getByRole('button', { name: 'Changer mon mot de passe' }))
  expect(await screen.findByText('Les deux mots de passe diffèrent')).toBeInTheDocument()

  await user.clear(screen.getByLabelText('Confirmez le mot de passe'))
  await user.type(screen.getByLabelText('Confirmez le mot de passe'), 'nouveau-solide-1')
  await user.click(screen.getByRole('button', { name: 'Changer mon mot de passe' }))
  expect(await screen.findByText(/Code incorrect ou expiré/)).toBeInTheDocument()

  await user.click(within(groupe).getAllByRole('textbox')[0])
  await user.paste(CODE_MOCK)
  await user.click(screen.getByRole('button', { name: 'Changer mon mot de passe' }))
  expect(await screen.findByText(/Votre mot de passe est modifié/)).toBeInTheDocument()
  expect(router.state.location.pathname).toBe('/connexion')
})
