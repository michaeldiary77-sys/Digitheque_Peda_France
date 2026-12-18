import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { AffectationVue, EnfantTableau, SuiviEnfant } from '@/shared/api/types'
import { ApiError } from '@/shared/api/client'
import { familleApi } from '@/features/famille/api'
import { AccordParentalPage } from '@/features/famille/AccordParentalPage'
import { EnfantPage } from '@/features/famille/EnfantPage'
import { ParentPage } from '@/features/famille/ParentPage'
import { encadrementApi } from '@/features/encadrement/api'
import { finDeJournee, jourLocal } from '@/features/encadrement/dates'
import { CriteresClasse } from './Criteres'
import { ErreursClasse, ErreursEleve } from './Erreurs'
import { ListeNotions } from './SuiviEleveVue'
import { TravailDonne } from '@/features/encadrement/TravailDonne'

function afficher(el: ReactNode, route = '/x/:id', chemin = '/x/1') {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[chemin]}><Routes><Route path={route} element={el} /></Routes></MemoryRouter>
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

afterEach(() => vi.restoreAllMocks())

const ENFANT: EnfantTableau = {
  id_lien: 'l1', id_enfant: 'e1', prenom: 'Lina', nom: 'Rabe', lien_parente: 'MERE', statut: 'VERIFIE', moyen_verification: 'ACCORD_PARENTAL',
  date_verification: null, a_faire: 2, en_retard: 1, prochaine_echeance: null, pourcentage: 62, activites_7_jours: 3, derniere_note: '14.50',
  derniere_note_titre: 'Partager une tarte', a_renforcer: ['Fractions'], tuteurs_en_attente: 0,
}

describe('espace parent', () => {
  it('résume chaque enfant et explique un lien en attente', async () => {
    vi.spyOn(familleApi, 'tableauDeBord').mockResolvedValue([
      ENFANT,
      { ...ENFANT, id_enfant: 'e2', prenom: 'Tom', statut: 'EN_ATTENTE', a_faire: null, en_retard: null, pourcentage: null, derniere_note: null },
    ])
    afficher(<ParentPage />)
    expect(await screen.findByText('1 travail est en retard.')).toBeInTheDocument()
    expect(screen.getByText('14,5/20')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Voir le suivi de Lina' })).toHaveAttribute('href', '/app/parent/enfants/e1')
    expect(screen.getByText('En attente de confirmation')).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Voir le suivi de Tom' })).toBeNull()
  })

  it('montre le travail, la note et les conseils', async () => {
    const suivi: SuiviEnfant = {
      id_apprenant: 'e1', prenom: 'Lina', nom: 'Rabe', niveau: '6E', quiz_termines: 1, pourcentage: 33, derniere_activite: null, activites_7_jours: 0,
      travaux: [{
        id_affectation: 'a1', titre: 'Partager une tarte', type_ressource: 'EXERCICE', classe: '6e B', enseignant: 'Aina Rakoto', consigne: null,
        date_affectation: '2026-12-01T08:00:00Z', date_echeance: null, statut: 'FAIT', id_copie: 'c1', date_rendu: '2026-12-02T08:00:00Z', date_correction: '2026-12-03T08:00:00Z', note: '14.00', commentaire: 'Bon travail.',
      }],
      resultats: [], evolution: [], notions: [], a_renforcer: [], suggestions: [],
      criteres: [{ critere: 'REDACTION', appreciations: [{ titre: 'Tarte', date: '2026-12-02T08:00:00Z', appreciation: 'A_REVOIR' }, { titre: 'Aires', date: '2026-12-09T08:00:00Z', appreciation: 'BIEN' }] }],
      erreurs: {
        habitudes: [{ nature: 'SIGNE', questions: 2, exemples: [{ enonce: '3 - 8 ?', reponse: '5' }] }],
        questions: [{ enonce: '2 + 2 ?', quiz: 'Sommes', id_ressource: 'r1', reponse: '5', fautes: 3, meme_reponse: true }],
      },
      conseils: [{ id_orientation: 'o1', tuteur: 'Aina Rakoto', message: 'Revoir les tables.', id_ressource: null, titre_ressource: null, date_orientation: '2026-12-02T08:00:00Z', date_lecture: null }],
    }
    vi.spyOn(familleApi, 'suiviEnfant').mockResolvedValue(suivi)
    vi.spyOn(familleApi, 'tuteursEnfant').mockResolvedValue([])
    afficher(<EnfantPage />)
    expect(await screen.findByText('Bon travail.')).toBeInTheDocument()
    expect(screen.getByText('14/20')).toBeInTheDocument()
    expect(screen.getByText(/copie corrigée/)).toBeInTheDocument()
    expect(screen.getByText('Revoir les tables.')).toBeInTheDocument()
    expect(screen.getByText('Signe inversé')).toBeInTheDocument()
    const redaction = screen.getByText('Rédaction').nextElementSibling!
    expect(redaction.textContent).toBe('À revoir02/12/2026Bien09/12/2026')
    expect(screen.getByText(/Ratée 3 fois · Sommes. Toujours la même réponse/)).toBeInTheDocument()
    expect(screen.queryByRole('link', { name: 'Refaire ce quiz' })).toBeNull() // réservé à l'élève
  })
})

describe('diagnostic', () => {
  it('nomme le niveau de chaque notion, la plus fragile en tête', () => {
    const n = { score: '1', score_max: '2', quiz: 1 }
    afficher(
      <ListeNotions
        notions={[
          { ...n, code: 'A', notion: 'Aires', pourcentage: 90, maitrise: 'ACQUISE' },
          { ...n, code: 'B', notion: 'Angles', pourcentage: 100, maitrise: 'EN_COURS' },
          { ...n, code: 'C', notion: 'Fractions', pourcentage: 33, maitrise: 'A_RENFORCER' },
        ]}
      />,
    )
    expect(screen.getAllByText(/ %$/).map((e) => e.textContent)).toEqual(['À renforcer · 33 %', 'Acquise · 90 %', 'En cours · 100 %'])
  })

  it('compte les élèves de la classe par appréciation', () => {
    afficher(<CriteresClasse criteres={[{ critere: 'CALCULS', a_revoir: 2, assez_bien: 0, bien: 5 }]} />)
    expect(screen.getByText('À revoir : 2')).toBeInTheDocument()
    expect(screen.getByText('Bien : 5')).toBeInTheDocument()
    expect(screen.queryByText(/Assez bien/)).toBeNull()
  })
})

describe('erreurs qui reviennent', () => {
  const VIDE = { habitudes: [], questions: [] }

  it("propose à l'élève de refaire un quiz du catalogue, pas un quiz de classe", () => {
    const q = { enonce: 'Q', quiz: 'Quiz', reponse: '1', fautes: 2, meme_reponse: false }
    afficher(<ErreursEleve refaire erreurs={{ ...VIDE, questions: [{ ...q, id_ressource: 'r1' }, { ...q, id_ressource: null }] }} />)
    const liens = screen.getAllByRole('link', { name: 'Refaire ce quiz' })
    expect(liens).toHaveLength(1)
    expect(liens[0]).toHaveAttribute('href', '/app/ressources/r1')
  })

  it('résume la classe', () => {
    afficher(
      <ErreursClasse
        erreurs={{
          habitudes: [{ nature: 'VIRGULE', eleves: 2 }],
          questions: [{ enonce: '0,5 × 10 ?', quiz: 'Décimaux', eleves: 4, reponses: 6, reponse_frequente: '50', eleves_frequente: 3 }],
        }}
      />,
    )
    expect(screen.getByText('Erreurs répétées : virgule mal placée (2 élèves).')).toBeInTheDocument()
    expect(screen.getByText('4 élèves sur 6')).toBeInTheDocument()
    expect(screen.getByText(/Même réponse fausse chez 3 élèves/)).toBeInTheDocument()
  })
})

describe('accord parental', () => {
  const DEMANDE = { prenom_enfant: 'Lina', nom_enfant: 'Rabe', date_demande: '2026-12-01T08:00:00Z', lien_valable_jusqu_au: '2026-12-08T08:00:00Z' }

  it("exige l'attestation, puis propose un compte parent", async () => {
    vi.spyOn(familleApi, 'consulterDemande').mockResolvedValue(DEMANDE)
    const decider = vi.spyOn(familleApi, 'deciderAccord').mockResolvedValue(undefined)
    const user = afficher(<AccordParentalPage />, '/consentement-parental/:jeton', '/consentement-parental/abc')
    await user.click(await screen.findByRole('button', { name: 'Donner mon accord' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Cochez l’attestation')
    expect(decider).not.toHaveBeenCalled()
    await user.click(screen.getByRole('checkbox'))
    await user.click(screen.getByRole('button', { name: 'Donner mon accord' }))
    expect(decider).toHaveBeenCalledWith('abc', 'CONFIRME')
    expect(await screen.findByRole('link', { name: 'Créer mon compte parent' })).toHaveAttribute('href', '/inscription?role=PARENT')
  })

  it('explique un lien périmé', async () => {
    vi.spyOn(familleApi, 'consulterDemande').mockRejectedValue(new ApiError(400, 'Lien invalide.'))
    afficher(<AccordParentalPage />, '/consentement-parental/:jeton', '/consentement-parental/abc')
    expect(await screen.findByText(/n’est plus valable/)).toBeInTheDocument()
  })
})

describe('travail donné', () => {
  it("change la consigne sans toucher à une échéance passée", async () => {
    const affectation = {
      id_affectation: 'a1', titre: 'Fractions', type_ressource: 'EXERCICE', date_affectation: '2026-12-01T08:00:00Z',
      date_echeance: '2026-12-03T10:00:00Z', consigne: null, faits: 0, destinataires: 2,
    } as unknown as AffectationVue
    const modifier = vi.spyOn(encadrementApi, 'modifierAffectation').mockResolvedValue({} as never)
    const user = afficher(<TravailDonne idGroupe="g1" affectation={affectation} onChange={async () => {}} />)
    await user.click(screen.getByRole('button', { name: 'Modifier Fractions' }))
    await user.type(screen.getByLabelText('Consigne'), 'Détaille.')
    await user.click(screen.getByRole('button', { name: 'Enregistrer' }))
    expect(modifier).toHaveBeenCalledWith('g1', 'a1', { consigne: 'Détaille.', date_echeance: '2026-12-03T10:00:00Z' })
  })

  it('garde le jour choisi', () => {
    expect(jourLocal(finDeJournee('2026-12-20'))).toBe('2026-12-20')
    expect(finDeJournee('')).toBeNull()
  })
})
