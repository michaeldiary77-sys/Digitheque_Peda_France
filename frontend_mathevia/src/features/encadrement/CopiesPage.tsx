import { Link } from 'react-router-dom'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { dateCourte } from '@/shared/lib/libelles'
import type { CopieRecue } from '@/shared/api/types'
import { useCopies } from './api'
import { noteSur20 } from '@/features/travail/note'

/** Copies rendues par les élèves de mes classes. */
export function CopiesPage() {
  const { data, isLoading } = useCopies()
  const aCorriger = data?.filter((c) => !c.date_correction) ?? []
  const corrigees = data?.filter((c) => c.date_correction) ?? []

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Copies à corriger</h1>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {data && (
        <div className="flex flex-col gap-5">
          <Card title={`À corriger (${aCorriger.length})`}>
            {aCorriger.length ? <Liste copies={aCorriger} /> : <p className="text-muted">Aucune copie en attente. Donnez un exercice à une classe : les copies rendues arrivent ici.</p>}
          </Card>
          {corrigees.length > 0 && <Card title="Déjà corrigées"><Liste copies={corrigees} /></Card>}
        </div>
      )}
    </>
  )
}

function Liste({ copies }: { copies: CopieRecue[] }) {
  return (
    <ul className="flex flex-col gap-2.5">
      {copies.map((c) => (
        <li key={c.id_copie}>
          <Link to={`/app/copies/${c.id_copie}`} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3 no-underline">
            <span className="flex-1 font-semibold text-ink">{c.prenom} {c.nom}</span>
            {c.en_retard && <Chip tone="danger">En retard</Chip>}
            {c.date_correction && <Chip tone="ok">{c.note === null ? 'Commentée' : noteSur20(c.note)}</Chip>}
            <span className="w-full text-sm text-muted">{c.titre} · {c.classe} · rendue le {dateCourte(c.date_rendu)}</span>
          </Link>
        </li>
      ))}
    </ul>
  )
}
