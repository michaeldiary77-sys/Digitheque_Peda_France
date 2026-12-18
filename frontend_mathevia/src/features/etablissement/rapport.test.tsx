import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { MesuresRapport, RapportVue } from '@/shared/api/types'
import { etablissementApi } from './api'
import { depuisLaRentree, derniersJours } from './periodes'
import { RapportPage } from './RapportPage'

const MESURES: MesuresRapport = { actifs: 3, quiz_termines: 5, copies_rendues: 2, copies_corrigees: 1, reussite: 60, reussite_precedente: 72 }
const VIDE: MesuresRapport = { actifs: null, quiz_termines: null, copies_rendues: null, copies_corrigees: null, reussite: null, reussite_precedente: null }
const classe = { niveau: null, enseignant: 'Aina Rakoto', travaux_donnes: 1, a_renforcer: [] }
const RAPPORT: RapportVue = {
  etablissement: 'Collège fictif', debut: '2026-11-19', fin: '2026-12-18', effectif_min: 3, enseignants: 1, eleves: 4,
  places: null, places_attribuees: null, travaux_donnes: 2, mesures: MESURES,
  classes: [
    { ...classe, id_groupe: 'g1', nom: '6e B', eleves: 3, mesures: MESURES, a_renforcer: ['Fractions'] },
    { ...classe, id_groupe: 'g2', nom: 'Soutien', eleves: 1, mesures: VIDE },
  ],
}

afterEach(() => vi.restoreAllMocks())

it('affiche les moyennes, masque une petite classe et télécharge la période choisie', async () => {
  const rapport = vi.spyOn(etablissementApi, 'rapport').mockResolvedValue(RAPPORT)
  const pdf = vi.spyOn(etablissementApi, 'rapportPdf').mockResolvedValue()
  const user = userEvent.setup()
  render(<QueryClientProvider client={new QueryClient()}><RapportPage /></QueryClientProvider>)

  expect(await screen.findByText('Collège fictif, du 19/11/2026 au 18/12/2026')).toBeInTheDocument()
  expect(screen.getAllByText('-12 pts')).toHaveLength(2)
  expect(screen.getByText('À renforcer : Fractions.')).toBeInTheDocument()
  expect(screen.getByText('Résultats non affichés : moins de 3 élèves.')).toBeInTheDocument()

  const { debut, fin } = derniersJours(7)
  await user.click(screen.getByRole('button', { name: '7 jours' }))
  expect(rapport).toHaveBeenLastCalledWith(debut, fin)
  await user.click(screen.getByRole('button', { name: 'Télécharger le PDF' }))
  expect(pdf).toHaveBeenCalledWith(debut, fin)
})

it('année scolaire : depuis le dernier 1er septembre', () => {
  expect(depuisLaRentree(new Date(2026, 11, 18)).debut).toBe('2026-09-01')
  expect(depuisLaRentree(new Date(2027, 5, 1)).debut).toBe('2026-09-01')
  expect(derniersJours(30, new Date(2026, 2, 1, 12))).toEqual({ debut: '2026-01-31', fin: '2026-03-01' })
})
