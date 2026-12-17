import { QueryClient, QueryClientProvider, useQuery } from '@tanstack/react-query'
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { TravailVue } from '@/shared/api/types'
import { AFFECTATIONS_KEY, travailApi } from './api'
import { PagesPhoto } from './PagesPhoto'
import * as photo from './photo'

const TRAVAIL = { id_affectation: 'a1', pages: [] as string[] } as unknown as TravailVue

function Essai() {
  const { data } = useQuery({ queryKey: [...AFFECTATIONS_KEY, 'a1'], queryFn: async () => TRAVAIL, initialData: TRAVAIL, staleTime: Infinity })
  return <PagesPhoto travail={data} />
}

const image = (nom: string) => new File(['x'], nom, { type: 'image/png' })

function afficher() {
  render(<QueryClientProvider client={new QueryClient()}><Essai /></QueryClientProvider>)
  return userEvent.setup()
}

afterEach(() => vi.restoreAllMocks())

describe('photos de la copie', () => {
  it("envoie les photos une par une, puis les affiche dans l'ordre", async () => {
    vi.spyOn(photo, 'preparerPhoto').mockResolvedValue(new Blob(['jpeg']))
    const ajouter = vi.spyOn(travailApi, 'ajouterPage')
      .mockResolvedValueOnce({ ...TRAVAIL, pages: ['p1'] })
      .mockResolvedValueOnce({ ...TRAVAIL, pages: ['p1', 'p2'] })
    const user = afficher()
    await user.upload(screen.getByLabelText('Photographier ma copie'), [image('1.png'), image('2.png')])
    expect(await screen.findByAltText('Page 2 de la copie')).toHaveAttribute('src', '/api/affectations/a1/copie/pages/p2')
    expect(ajouter).toHaveBeenCalledTimes(2)
  })

  it('explique un fichier illisible et refuse plus de 8 pages', async () => {
    vi.spyOn(photo, 'preparerPhoto').mockRejectedValue(new Error('« a.png » n’est pas une image lisible.'))
    const ajouter = vi.spyOn(travailApi, 'ajouterPage')
    const user = afficher()
    const champ = screen.getByLabelText('Photographier ma copie')
    await user.upload(champ, image('a.png'))
    expect(await screen.findByRole('alert')).toHaveTextContent('n’est pas une image lisible')
    await user.upload(champ, Array.from({ length: 9 }, (_, i) => image(`${i}.png`)))
    expect(await screen.findByRole('alert')).toHaveTextContent('8 pages au plus')
    expect(ajouter).not.toHaveBeenCalled()
  })

  it('réduit sans agrandir ni déformer', () => {
    expect(photo.dimensions(4000, 3000, 2000)).toEqual({ largeur: 2000, hauteur: 1500 })
    expect(photo.dimensions(800, 600, 2000)).toEqual({ largeur: 800, hauteur: 600 })
  })
})
