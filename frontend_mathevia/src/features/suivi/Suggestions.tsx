import type { ReactNode } from 'react'
import { Chip } from '@/shared/ui/Chip'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { Raison, SuggestionVue } from '@/shared/api/types'

const RAISONS: Record<Raison, string> = {
  A_RENFORCER: 'Notion à renforcer',
  OBJECTIF: 'Choisi dans le profil',
  NIVEAU: 'Adapté au niveau',
  REVISION: 'Révision',
}

export function ListeSuggestions({ suggestions, action }: { suggestions: SuggestionVue[]; action?: (s: SuggestionVue) => ReactNode }) {
  return (
    <ul className="flex flex-col gap-2.5">
      {suggestions.map((s) => (
        <li key={s.id_ressource} className="rounded-lg border border-line p-3">
          <p className="flex flex-wrap items-center gap-2">
            <span className="flex-1 font-semibold">{s.titre}</span>
            <Chip tone={s.raison === 'A_RENFORCER' ? 'danger' : 'brand'}>{RAISONS[s.raison]}</Chip>
          </p>
          <p className="mt-1 text-sm text-muted">
            {[TYPE_RESSOURCE_LABELS[s.type_ressource], s.difficulte ? `difficulté ${s.difficulte}/5` : '', ...s.notions.map((n) => n.libelle)].filter(Boolean).join(' · ')}
          </p>
          {action?.(s)}
        </li>
      ))}
    </ul>
  )
}
