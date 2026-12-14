import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { dateCourte } from '@/shared/lib/libelles'
import { familleApi, ORIENTATIONS_KEY, useOrientations } from './api'

/** Conseils reçus d'un tuteur (C28). */
export function OrientationsPage() {
  const { data, isLoading } = useOrientations()
  const qc = useQueryClient()
  const lire = useMutation({
    mutationFn: familleApi.marquerOrientationLue,
    onSuccess: () => qc.invalidateQueries({ queryKey: ORIENTATIONS_KEY }),
  })

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Conseils de mes tuteurs</h1>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {data?.length === 0 && <p className="text-muted">Aucun conseil reçu pour le moment.</p>}
      <div className="flex flex-col gap-3">
        {data?.map((o) => (
          <Card key={o.id_orientation}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold">{o.tuteur}</span>
              {!o.date_lecture && <Chip tone="brand">Nouveau</Chip>}
              <span className="ml-auto text-sm text-muted">{dateCourte(o.date_orientation)}</span>
            </div>
            <p className="mt-2">{o.message}</p>
            <div className="mt-3 flex flex-wrap items-center gap-3">
              {o.id_ressource && o.titre_ressource && (
                <Link className="text-sm" to={`/app/ressources/${o.id_ressource}`}>Ouvrir : {o.titre_ressource}</Link>
              )}
              {!o.date_lecture && (
                <Button size="sm" variant="secondary" disabled={lire.isPending} onClick={() => lire.mutate(o.id_orientation)}>
                  Marquer comme lu
                </Button>
              )}
            </div>
          </Card>
        ))}
      </div>
    </>
  )
}
