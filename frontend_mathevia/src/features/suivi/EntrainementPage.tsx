import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '@/shared/api/client'
import type { SuggestionVue } from '@/shared/api/types'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Field, Select } from '@/shared/ui/Field'
import { useProgression } from '@/features/progression/api'
import { ListeSuggestions } from './Suggestions'

/** Exercices et quiz adaptés au niveau et aux résultats de l'élève (EV-01). */
export function EntrainementPage() {
  const [notion, setNotion] = useState('')
  const [difficulte, setDifficulte] = useState('')
  const { data: progression } = useProgression()
  const { data, isLoading, isError } = useQuery({
    queryKey: ['entrainement', notion, difficulte],
    queryFn: () => {
      const filtres = new URLSearchParams()
      if (notion) filtres.set('notion', notion)
      if (difficulte) filtres.set('difficulte', difficulte)
      return api<SuggestionVue[]>(`/entrainement/suggestions?${filtres}`)
    },
  })

  return (
    <div className="max-w-[820px]">
      <h1 className="text-[32px] font-extrabold">S’entraîner</h1>
      <p className="mb-4 text-muted">Des exercices et des quiz de votre niveau. Ceux qui portent sur vos notions fragiles passent en premier.</p>
      <div className="mb-5 grid gap-3 sm:grid-cols-2">
        <Field label="Notion" htmlFor="entr-notion">
          <Select id="entr-notion" value={notion} onChange={(e) => setNotion(e.target.value)}>
            <option value="">Toutes</option>
            {progression?.map((n) => <option key={n.code} value={n.code}>{n.notion} ({n.pourcentage} %)</option>)}
          </Select>
        </Field>
        <Field label="Difficulté des exercices" htmlFor="entr-difficulte">
          <Select id="entr-difficulte" value={difficulte} onChange={(e) => setDifficulte(e.target.value)}>
            <option value="">Toutes, quiz compris</option>
            {[1, 2, 3, 4, 5].map((d) => <option key={d} value={d}>{d}/5</option>)}
          </Select>
        </Field>
      </div>
      <Card title="Proposés pour vous">
        {isLoading && <p className="text-muted" role="status">Chargement…</p>}
        {isError && <p role="alert" className="text-danger-ink">Les propositions n’ont pas pu être chargées.</p>}
        {data?.length === 0 && (
          <>
            <p className="mb-3 text-muted">Rien à proposer avec ces choix : soit tout est déjà réussi, soit la bibliothèque n’a pas encore de contenu de votre niveau.</p>
            <ButtonLink to="/app/ressources" variant="secondary" size="sm">Voir toutes les ressources</ButtonLink>
          </>
        )}
        {data && (
          <ListeSuggestions
            suggestions={data}
            action={(s) => <ButtonLink to={`/app/ressources/${s.id_ressource}`} size="sm" className="mt-2.5">{s.type_ressource === 'QUIZ' ? 'Faire le quiz' : 'Ouvrir l’exercice'}</ButtonLink>}
          />
        )}
      </Card>
    </div>
  )
}
