import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Field, MultiChoice, Select } from '@/shared/ui/Field'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { parNiveau, toutLeCatalogue } from '@/shared/lib/ressources'
import type { TypeRessource } from '@/shared/api/types'

interface Props {
  legend: string
  hint: string
  /** Valeurs « identifiant|titre », dans l'ordre choisi. */
  value: string[]
  onChange: (value: string[]) => void
}

/** Étapes d'un parcours : un niveau et un type à la fois ; les étapes déjà choisies restent visibles. */
export function ChoixRessources({ legend, hint, value, onChange }: Props) {
  const { data: ressources = [] } = useQuery({ queryKey: ['ressources-parcours'], queryFn: toutLeCatalogue })
  const [niveauChoisi, setNiveau] = useState('')
  const [type, setType] = useState<TypeRessource | ''>('')
  const niveaux = parNiveau(ressources)
  const niveau = niveaux.find((n) => n.code === niveauChoisi) ?? niveaux[0]

  const visibles = (niveau?.ressources ?? []).filter((r) => !type || r.type_ressource === type)
  const options = [...new Set([...value, ...visibles.map((r) => `${r.id_ressource}|${r.titre}`)])]
  const labels = Object.fromEntries(options.map((o) => [o, o.slice(o.indexOf('|') + 1)]))
  for (const r of ressources) {
    const cle = `${r.id_ressource}|${r.titre}`
    if (cle in labels) labels[cle] = `${TYPE_RESSOURCE_LABELS[r.type_ressource]} : ${r.titre}`
  }
  value.forEach((o, i) => { labels[o] = `${i + 1}. ${labels[o]}` })

  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 sm:grid-cols-2">
        <Field label="Niveau" htmlFor="choix-niveau">
          <Select id="choix-niveau" value={niveau?.code ?? ''} onChange={(e) => setNiveau(e.target.value)}>
            {niveaux.map((n) => <option key={n.code} value={n.code}>{n.libelle}</option>)}
          </Select>
        </Field>
        <Field label="Type" htmlFor="choix-type">
          <Select id="choix-type" value={type} onChange={(e) => setType(e.target.value as TypeRessource | '')}>
            <option value="">Tous</option>
            {[...new Set(ressources.map((r) => r.type_ressource))].map((t) => <option key={t} value={t}>{TYPE_RESSOURCE_LABELS[t]}</option>)}
          </Select>
        </Field>
      </div>
      <div className="max-h-[420px] overflow-y-auto">
        <MultiChoice legend={legend} options={options} labels={labels} value={value} onChange={onChange} hint={hint} />
      </div>
    </div>
  )
}
