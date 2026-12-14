import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, MultiChoice, Textarea } from '@/shared/ui/Field'
import { dateCourte } from '@/shared/lib/libelles'
import { api } from '@/shared/api/client'
import type { PageRessources } from '@/shared/api/types'
import { encadrementApi, PARCOURS_KEY, useParcours } from './api'

/** Parcours ordonnés de ressources, affectables aux groupes (C27, C28). */
export function ParcoursPage() {
  const { data, isLoading } = useParcours()
  const { data: ressources } = useQuery({
    queryKey: ['ressources-parcours'],
    queryFn: () => api<PageRessources>('/ressources?limite=100'),
  })
  const qc = useQueryClient()
  const creer = useMutation({
    mutationFn: encadrementApi.creerParcours,
    onSuccess: () => qc.invalidateQueries({ queryKey: PARCOURS_KEY }),
  })
  const [titre, setTitre] = useState('')
  const [description, setDescription] = useState('')
  const [choisies, setChoisies] = useState<string[]>([])
  const [erreur, setErreur] = useState<string>()

  const options = (ressources?.ressources ?? []).map((r) => `${r.id_ressource}|${r.titre}`)

  async function ajouter() {
    setErreur(undefined)
    if (!titre.trim()) return setErreur('Indiquez un titre.')
    try {
      await creer.mutateAsync({
        titre: titre.trim(),
        description: description.trim() || null,
        ressources: choisies.map((c) => c.split('|')[0]),
      })
      setTitre('')
      setDescription('')
      setChoisies([])
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La création a échoué.')
    }
  }

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes parcours</h1>
      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card title="Parcours existants">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {data?.length === 0 && <p className="text-muted">Aucun parcours pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {data?.map((p) => (
              <li key={p.id_parcours}>
                <Link to={`/app/parcours/${p.id_parcours}`} className="block rounded-lg border border-line p-3 no-underline">
                  <p className="font-semibold text-ink">{p.titre}</p>
                  <p className="text-sm text-muted">
                    {p.nombre_etapes} étape{p.nombre_etapes > 1 ? 's' : ''} · créé le {dateCourte(p.date_creation)}
                  </p>
                  {p.description && <p className="mt-1 text-sm">{p.description}</p>}
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Créer un parcours">
          <div className="flex flex-col gap-3">
            <Field label="Titre" htmlFor="parcours-titre">
              <Input id="parcours-titre" value={titre} onChange={(e) => setTitre(e.target.value)} />
            </Field>
            <Field label="Description (facultatif)" htmlFor="parcours-description">
              <Textarea id="parcours-description" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} />
            </Field>
            <MultiChoice legend="Ressources (dans l’ordre choisi)" options={options} value={choisies} onChange={setChoisies} hint="Les étapes suivront l’ordre de sélection." />
            {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
            <Button disabled={creer.isPending} onClick={ajouter}>Créer le parcours</Button>
          </div>
        </Card>
      </div>
      <Notice tone="info">
        Un parcours se compose de ressources publiées. Vous pouvez l’affecter à un groupe depuis le détail du groupe.
      </Notice>
    </>
  )
}
