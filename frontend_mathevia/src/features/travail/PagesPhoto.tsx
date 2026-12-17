import { useState, type ChangeEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Button, buttonClasses } from '@/shared/ui/Button'
import type { TravailVue } from '@/shared/api/types'
import { AFFECTATIONS_KEY, travailApi } from './api'
import { adressesPages, PAGES_MAX } from './pages'
import { preparerPhoto } from './photo'
import { PhotosCopie } from './PhotosCopie'

/** Photographier sa feuille ou choisir des images, une par page (EV-03). */
export function PagesPhoto({ travail }: { travail: TravailVue }) {
  const qc = useQueryClient()
  const [etat, setEtat] = useState<string>()
  const [erreur, setErreur] = useState<string>()
  const { pages, id_affectation: id } = travail
  const libres = PAGES_MAX - pages.length

  async function faire(message: string, action: () => Promise<TravailVue>) {
    setEtat(message)
    qc.setQueryData([...AFFECTATIONS_KEY, id], await action())
  }

  async function executer(travailAFaire: () => Promise<void>) {
    setErreur(undefined)
    try {
      await travailAFaire()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'envoi a échoué. Réessayez.")
    } finally {
      setEtat(undefined)
    }
  }

  function choisir(ev: ChangeEvent<HTMLInputElement>) {
    const fichiers = [...(ev.target.files ?? [])]
    ev.target.value = '' // permet de choisir à nouveau le même fichier
    void executer(async () => {
      if (fichiers.length > libres) throw new Error(`Une copie a ${PAGES_MAX} pages au plus : choisissez ${libres} photo${libres > 1 ? 's' : ''} au maximum.`)
      for (const [i, fichier] of fichiers.entries())
        await faire(`Envoi de la photo ${i + 1} sur ${fichiers.length}…`, async () => travailApi.ajouterPage(id, await preparerPhoto(fichier)))
    })
  }

  return (
    <div className="mb-4">
      <p className="mb-2 text-sm text-muted">
        Vous avez écrit sur une feuille ? Photographiez-la à plat, bien éclairée, une photo par page. Seul votre enseignant la verra, une fois la copie rendue.
      </p>
      <PhotosCopie
        adresses={adressesPages(travail)}
        action={(i) => (
          <Button
            variant="ghost"
            size="sm"
            disabled={!!etat}
            aria-label={`Retirer la page ${i + 1}`}
            onClick={() => void executer(() => faire('Retrait…', () => travailApi.retirerPage(id, pages[i])))}
          >
            Retirer
          </Button>
        )}
      />
      {libres > 0 && (
        <label className={`${buttonClasses('secondary', 'sm', 'mt-3 cursor-pointer focus-within:outline focus-within:outline-2')} ${etat ? 'pointer-events-none opacity-50' : ''}`}>
          {pages.length ? 'Ajouter une page' : 'Photographier ma copie'}
          <input type="file" accept="image/*" multiple className="sr-only" disabled={!!etat} onChange={choisir} />
        </label>
      )}
      {etat && <p role="status" className="mt-2 text-sm text-muted">{etat}</p>}
      {erreur && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur}</p>}
    </div>
  )
}
