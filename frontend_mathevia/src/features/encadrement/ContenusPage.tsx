import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { TypeContenu } from '@/shared/api/types'
import { ContenuFormulaire } from './ContenuFormulaire'
import { CONTENUS_KEY, encadrementApi, useContenus, type ContenuPayload } from './api'

const TYPES: { type: TypeContenu; aide: string }[] = [
  { type: 'COURS', aide: 'Un texte que vos élèves lisent.' },
  { type: 'EXERCICE', aide: 'Vos élèves rendent une copie, que vous corrigez.' },
  { type: 'QUIZ', aide: 'Questions à choix ou numériques, corrigées automatiquement. Vous ajoutez les questions à l’étape suivante.' },
]

/** Cours, exercices et quiz écrits par l'enseignant pour ses classes. */
export function ContenusPage() {
  const { data, isLoading } = useContenus()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [type, setType] = useState<TypeContenu>('COURS')

  async function creer(payload: ContenuPayload) {
    const cree = await encadrementApi.creerContenu(payload)
    await qc.invalidateQueries({ queryKey: CONTENUS_KEY })
    navigate(`/app/contenus/${cree.id_ressource}`)
  }

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Mes contenus</h1>
      <p className="mb-4 text-muted">Ils restent réservés aux classes à qui vous les donnez.</p>
      <div className="grid items-start gap-5 lg:grid-cols-[1.2fr_1fr]">
        <Card title="Cours, exercices et quiz">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {data?.length === 0 && <p className="text-muted">Aucun contenu pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {data?.map((c) => (
              <li key={c.id_ressource}>
                <Link to={`/app/contenus/${c.id_ressource}`} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3 no-underline">
                  <span className="flex-1 font-semibold text-ink">{c.titre}</span>
                  <Chip>{TYPE_RESSOURCE_LABELS[c.type_ressource]}</Chip>
                  <span className="w-full text-sm text-muted">
                    {c.niveau.libelle}
                    {c.nombre_questions !== null ? ` · ${c.nombre_questions} question${c.nombre_questions > 1 ? 's' : ''}` : ''}
                    {' · '}{c.classes.length ? `donné à ${c.classes.join(', ')}` : 'pas encore donné'}
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Nouveau contenu">
          <div className="mb-2 flex flex-wrap gap-2" role="group" aria-label="Type de contenu">
            {TYPES.map((t) => (
              <Button key={t.type} size="sm" variant={type === t.type ? 'primary' : 'secondary'} aria-pressed={type === t.type} onClick={() => setType(t.type)}>
                {TYPE_RESSOURCE_LABELS[t.type]}
              </Button>
            ))}
          </div>
          <p className="mb-3 text-sm text-muted">{TYPES.find((t) => t.type === type)?.aide}</p>
          <ContenuFormulaire type={type} libelleBouton={type === 'QUIZ' ? 'Créer et ajouter les questions' : 'Créer'} onEnregistrer={creer} />
        </Card>
      </div>
    </>
  )
}
