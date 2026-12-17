import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { AFFECTATIONS_KEY, INVITATIONS_KEY, travailApi, useInvitations } from './api'

/** Classes qui invitent l'élève : lui seul décide de les rejoindre. */
export function InvitationsRecues() {
  const { data } = useInvitations()
  const qc = useQueryClient()
  const onSuccess = async () => {
    await qc.invalidateQueries({ queryKey: INVITATIONS_KEY })
    await qc.invalidateQueries({ queryKey: AFFECTATIONS_KEY })
  }
  const accepter = useMutation({ mutationFn: travailApi.accepterInvitation, onSuccess })
  const refuser = useMutation({ mutationFn: travailApi.refuserInvitation, onSuccess })
  const erreur = accepter.error ?? refuser.error
  if (!data?.length) return null

  return (
    <Card title="Invitation à rejoindre une classe" className="mt-5">
      <ul className="flex flex-col gap-3">
        {data.map((i) => (
          <li key={i.id_invitation} className="flex flex-wrap items-center gap-2">
            <span className="min-w-[200px] flex-1"><b>{i.enseignant}</b> vous invite dans la classe <b>{i.classe}</b>.</span>
            <Button size="sm" disabled={accepter.isPending || refuser.isPending} onClick={() => accepter.mutate(i.id_invitation)}>Rejoindre la classe</Button>
            <Button size="sm" variant="secondary" disabled={accepter.isPending || refuser.isPending} onClick={() => refuser.mutate(i.id_invitation)}>Refuser</Button>
          </li>
        ))}
      </ul>
      <p className="mt-3 text-sm text-muted">En acceptant, vous recevez le travail de cet enseignant et il voit vos résultats et vos copies.</p>
      {erreur && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur instanceof Error ? erreur.message : 'Réessayez.'}</p>}
    </Card>
  )
}
