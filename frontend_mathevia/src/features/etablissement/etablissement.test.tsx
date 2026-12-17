import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router-dom'
import type { EquipeVue } from '@/shared/api/types'
import { ApiError } from '@/shared/api/client'
import { etablissementApi } from './api'
import { EtablissementPage } from './EtablissementPage'

const EQUIPE: EquipeVue = {
  etablissement: 'Collège fictif', effectif_min: 3, enseignants: 1, eleves: 2,
  equipe: [{ id_membre: 'm1', email: 'aina@exemple.fr', nom: 'Rakoto', prenom: 'Aina', statut: 'MEMBRE', date_envoi: '2026-12-01T08:00:00Z' }],
  classes: [{ id_groupe: 'g1', nom: '6e B', niveau: '6E', enseignant: 'Aina Rakoto', rattachee: false, eleves: 2, travaux_donnes: 1, travail_fait: null, reussite: null, a_renforcer: [] }],
}

function afficher() {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><EtablissementPage /></MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

beforeEach(() => {
  vi.spyOn(etablissementApi, 'equipe').mockResolvedValue(EQUIPE)
  vi.spyOn(etablissementApi, 'activites').mockResolvedValue([])
})
afterEach(() => vi.restoreAllMocks())

describe('espace établissement', () => {
  it("reste utilisable sans abonnement et invite des enseignants", async () => {
    vi.spyOn(etablissementApi, 'places').mockRejectedValue(new ApiError(404, "Votre établissement n'a pas d'abonnement en cours."))
    const inviter = vi.spyOn(etablissementApi, 'inviter').mockResolvedValue({ resultats: [{ email: 'b@exemple.fr', resultat: 'ENVOYEE' }] })
    const user = afficher()
    expect(await screen.findByText('Places pour vos élèves')).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Donner une place à chaque élève' })).toBeNull()
    await user.type(screen.getByLabelText('Inviter des enseignants'), 'b@exemple.fr')
    await user.click(screen.getByRole('button', { name: 'Envoyer les invitations' }))
    expect(await screen.findByText(/invitation envoyée/)).toBeInTheDocument()
    expect(inviter.mock.calls[0][0]).toEqual(['b@exemple.fr'])
  })

  it('rattache une classe depuis la liste, sans identifiant à recopier', async () => {
    vi.spyOn(etablissementApi, 'places').mockResolvedValue({ id_abonnement: 'a1', statut: 'ACTIF', nombre_places: 10, attribuees: 0, places: [] })
    const rattacher = vi.spyOn(etablissementApi, 'rattacherGroupe').mockResolvedValue({ places: 2 })
    const user = afficher()
    await user.click(await screen.findByRole('button', { name: 'Donner une place à chaque élève' }))
    expect(await screen.findByText('2 place(s) attribuée(s) à 6e B.')).toBeInTheDocument()
    expect(rattacher.mock.calls[0][0]).toBe('g1')
  })
})
