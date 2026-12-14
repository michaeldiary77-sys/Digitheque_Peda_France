import { useEffect, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, MultiChoice, Textarea } from '@/shared/ui/Field'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { api } from '@/shared/api/client'
import type { PageRessources } from '@/shared/api/types'
import { encadrementApi, PARCOURS_KEY } from './api'

/** Édition d'un parcours : titre, description et étapes ordonnées. */
export function ParcoursDetailPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const { data, isLoading } = useQuery({ queryKey: [...PARCOURS_KEY, id], queryFn: () => encadrementApi.parcoursDetail(id), enabled: !!id })
  const { data: ressources } = useQuery({
    queryKey: ['ressources-parcours'],
    queryFn: () => api<PageRessources>('/ressources?limite=100'),
  })
  const [titre, setTitre] = useState('')
  const [description, setDescription] = useState('')
  const [etapes, setEtapes] = useState<string[]>([])

  useEffect(() => {
    if (data) {
      setTitre(data.titre)
      setDescription(data.description ?? '')
      setEtapes(data.etapes.map((e) => `${e.id_ressource}|${e.titre}`))
    }
  }, [data])

  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: PARCOURS_KEY })
    await qc.invalidateQueries({ queryKey: [...PARCOURS_KEY, id] })
  }
  const modifier = useMutation({
    mutationFn: () => encadrementApi.modifierParcours(id, { titre: titre.trim(), description: description.trim() || null }),
    onSuccess: invalider,
  })
  const ordonner = useMutation({
    mutationFn: () => encadrementApi.etapesParcours(id, etapes.map((e) => e.split('|')[0])),
    onSuccess: invalider,
  })
  const supprimer = useMutation({
    mutationFn: () => encadrementApi.supprimerParcours(id),
    onSuccess: async () => { await invalider(); navigate('/app/parcours') },
  })

  const options = (ressources?.ressources ?? []).map((r) => `${r.id_ressource}|${r.titre}`)

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <Notice tone="warn">Ce parcours est introuvable.</Notice>

  return (
    <>
      <Link to="/app/parcours" className="text-sm">← Mes parcours</Link>
      <h1 className="mb-4 mt-1 text-[32px] font-extrabold">{data.titre}</h1>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Informations">
          <div className="flex flex-col gap-3">
            <Field label="Titre" htmlFor="parcours-titre">
              <Input id="parcours-titre" value={titre} onChange={(e) => setTitre(e.target.value)} />
            </Field>
            <Field label="Description (facultatif)" htmlFor="parcours-description">
              <Textarea id="parcours-description" rows={3} value={description} onChange={(e) => setDescription(e.target.value)} />
            </Field>
            <Button size="sm" disabled={modifier.isPending} onClick={() => modifier.mutate()}>Enregistrer</Button>
          </div>
        </Card>
        <Card title="Étapes">
          <ol className="mb-3 flex flex-col gap-2">
            {data.etapes.length === 0 && <p className="text-muted">Aucune étape.</p>}
            {data.etapes.map((e) => (
              <li key={`${e.ordre}-${e.id_ressource}`} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="font-bold">{e.ordre}.</span>
                <span className="flex-1 font-semibold">{e.titre}</span>
                <Chip tone="plain">{TYPE_RESSOURCE_LABELS[e.type_ressource]}</Chip>
                {e.statut && <Chip tone={e.statut === 'FAIT' ? 'ok' : 'plain'}>{e.statut.replaceAll('_', ' ').toLowerCase()}</Chip>}
              </li>
            ))}
          </ol>
          <MultiChoice
            legend="Ressources du parcours (dans l’ordre choisi)"
            options={options}
            value={etapes}
            onChange={setEtapes}
            hint="Remplace l’ordre actuel : une seule ressource par étape."
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button size="sm" disabled={ordonner.isPending} onClick={() => ordonner.mutate()}>Enregistrer les étapes</Button>
            <Button
              variant="secondary"
              size="sm"
              disabled={supprimer.isPending}
              onClick={() => { if (confirm('Supprimer ce parcours ?')) supprimer.mutate() }}
            >
              Supprimer le parcours
            </Button>
          </div>
        </Card>
      </div>
    </>
  )
}
