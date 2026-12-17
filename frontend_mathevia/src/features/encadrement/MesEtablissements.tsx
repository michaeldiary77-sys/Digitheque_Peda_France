import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { encadrementApi, GROUPES_KEY } from './api'
import { messageErreur } from './messages'

const CLE = ['enseignant', 'etablissements'] as const

/** Établissements de l'enseignant : invitation à accepter, ou appartenance en cours (ET-01). */
export function MesEtablissements() {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: CLE, queryFn: encadrementApi.etablissements })
  const agir = useMutation({
    mutationFn: (action: () => Promise<void>) => action(),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: CLE })
      await qc.invalidateQueries({ queryKey: GROUPES_KEY })
    },
  })
  if (!data?.length) return null
  const invite = data.some((e) => !e.membre)

  return (
    <Card title={invite ? 'Invitation d’un établissement' : 'Mon établissement'} className="mb-5">
      <ul className="flex flex-col gap-3">
        {data.map((e) => (
          <li key={e.id_membre} className="flex flex-wrap items-center gap-2">
            <span className="min-w-[200px] flex-1">
              <b>{e.etablissement}</b> ({e.ville}){e.membre ? '' : ' vous invite dans son équipe.'}
            </span>
            {e.membre ? (
              <Button
                size="sm"
                variant="secondary"
                disabled={agir.isPending}
                onClick={() => {
                  if (confirm(`Quitter « ${e.etablissement} » ? Vos élèves perdent les places offertes par l’établissement. Vos classes ne sont pas supprimées.`))
                    agir.mutate(() => encadrementApi.quitterEtablissement(e.id_membre))
                }}
              >
                Quitter
              </Button>
            ) : (
              <>
                <Button size="sm" disabled={agir.isPending} onClick={() => agir.mutate(() => encadrementApi.rejoindreEtablissement(e.id_membre))}>Rejoindre</Button>
                <Button size="sm" variant="secondary" disabled={agir.isPending} onClick={() => agir.mutate(() => encadrementApi.refuserEtablissement(e.id_membre))}>Refuser</Button>
              </>
            )}
          </li>
        ))}
      </ul>
      {invite && <p className="mt-3 text-sm text-muted">En acceptant, l’établissement voit vos classes et leurs résultats moyens, jamais ceux d’un élève. Il peut aussi leur donner des activités du catalogue.</p>}
      {agir.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{messageErreur(agir.error, 'L’action a échoué. Réessayez.')}</p>}
    </Card>
  )
}
