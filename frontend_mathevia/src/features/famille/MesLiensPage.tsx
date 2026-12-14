import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { STATUT_LIEN_LABELS } from '@/shared/lib/libelles'
import { familleApi, LIENS_KEY, useLiens } from './api'

/** Apprenant : parents et tuteurs qui demandent à le suivre (15 ans ou plus). */
export function MesLiensPage() {
  const { data, isLoading } = useLiens()
  const qc = useQueryClient()
  const invalider = () => qc.invalidateQueries({ queryKey: LIENS_KEY })
  const confirmerParent = useMutation({ mutationFn: familleApi.confirmerParent, onSuccess: invalider })
  const refuserParent = useMutation({ mutationFn: familleApi.refuserParent, onSuccess: invalider })
  const accepterTuteur = useMutation({ mutationFn: familleApi.accepterTuteurLien, onSuccess: invalider })
  const refuserTuteur = useMutation({ mutationFn: familleApi.refuserTuteurLien, onSuccess: invalider })

  const rien = !isLoading && !data?.parents.length && !data?.tuteurs.length

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes liens</h1>
      <Notice>
        Un parent ou un tuteur peut demander à suivre votre progression. Vous pouvez accepter ou refuser chaque demande.
      </Notice>
      {isLoading && <p className="mt-4 text-muted" role="status">Chargement…</p>}
      {rien && <p className="mt-4 text-muted">Aucune demande pour le moment.</p>}

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card title="Parents">
          {data?.parents.length ? (
            <ul className="flex flex-col gap-2.5">
              {data.parents.map((p) => (
                <li key={p.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
                  <span className="flex-1 font-semibold">{p.prenom} {p.nom}</span>
                  <Chip tone={p.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[p.statut]}</Chip>
                  {p.statut === 'EN_ATTENTE' && (
                    <>
                      <Button size="sm" disabled={confirmerParent.isPending} onClick={() => confirmerParent.mutate(p.id)}>Confirmer</Button>
                      <Button variant="secondary" size="sm" disabled={refuserParent.isPending} onClick={() => refuserParent.mutate(p.id)}>Refuser</Button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          ) : <p className="text-muted">Aucun parent rattaché.</p>}
        </Card>
        <Card title="Tuteurs">
          {data?.tuteurs.length ? (
            <ul className="flex flex-col gap-2.5">
              {data.tuteurs.map((t) => (
                <li key={t.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
                  <span className="flex-1 font-semibold">{t.prenom} {t.nom}</span>
                  <Chip tone={t.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[t.statut]}</Chip>
                  {t.statut === 'EN_ATTENTE' && (
                    <>
                      <Button size="sm" disabled={accepterTuteur.isPending} onClick={() => accepterTuteur.mutate(t.id)}>Accepter</Button>
                      <Button variant="secondary" size="sm" disabled={refuserTuteur.isPending} onClick={() => refuserTuteur.mutate(t.id)}>Refuser</Button>
                    </>
                  )}
                </li>
              ))}
            </ul>
          ) : <p className="text-muted">Aucun tuteur rattaché.</p>}
        </Card>
      </div>
    </>
  )
}
