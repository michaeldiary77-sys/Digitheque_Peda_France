import { useState } from 'react'
import { useParams } from 'react-router-dom'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { CheckboxCard } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { dateHeure } from '@/shared/lib/libelles'
import { ApiError } from '@/shared/api/client'
import { familleApi } from './api'

type Decision = 'CONFIRME' | 'REFUSE'

/** Page ouverte par le parent depuis l'e-mail, sans compte : accord pour un enfant de moins de 15 ans (C7, C8). */
export function AccordParentalPage() {
  const { jeton = '' } = useParams()
  const [attestation, setAttestation] = useState(false)
  const [oubli, setOubli] = useState(false)
  const { data, error, isLoading, refetch } = useQuery({
    queryKey: ['accord-parental', jeton],
    queryFn: () => familleApi.consulterDemande(jeton),
    retry: false,
    refetchOnWindowFocus: false,
  })
  const decider = useMutation({ mutationFn: (d: Decision) => familleApi.deciderAccord(jeton, d) })

  function repondre(decision: Decision) {
    setOubli(!attestation)
    if (attestation) decider.mutate(decision)
  }

  return (
    <div className="mx-auto max-w-[620px]">
      <h1 className="mb-4 text-[32px] font-extrabold">Accord parental</h1>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {error && !decider.isSuccess && (
        error instanceof ApiError && error.status < 500 && error.status !== 429 ? (
          <Notice tone="warn">
            Ce lien n’est plus valable : il a expiré, a déjà servi, ou a été remplacé par un plus récent. Votre enfant peut vous renvoyer une demande depuis son compte.
          </Notice>
        ) : (
          <>
            <Notice tone="warn">La demande n’a pas pu être chargée.</Notice>
            <Button className="mt-3" variant="secondary" onClick={() => void refetch()}>Réessayer</Button>
          </>
        )
      )}
      {decider.isSuccess && <Reponse decision={decider.variables} prenom={data?.prenom_enfant ?? 'votre enfant'} />}
      {data && !decider.isSuccess && (
        <Card title={`${data.prenom_enfant} ${data.nom_enfant}`}>
          <p>
            {data.prenom_enfant} a créé un compte sur notre plateforme d’apprentissage des mathématiques. Avant 15 ans, votre accord est nécessaire pour l’utiliser.
          </p>
          <ul className="my-3 list-disc pl-5 text-sm text-muted">
            <li>Sont enregistrés : son identité, son niveau, ses réponses, ses copies et ses résultats.</li>
            <li>Ses enseignants voient les résultats ; vous aussi, avec un compte parent.</li>
            <li>Détails dans les <a href="/confidentialite" target="_blank" rel="noreferrer">informations de confidentialité</a>.</li>
          </ul>
          <CheckboxCard checked={attestation} onChange={(e) => setAttestation(e.target.checked)}>
            J’atteste disposer de l’autorité parentale sur cet enfant.
          </CheckboxCard>
          {oubli && !attestation && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">Cochez l’attestation pour répondre.</p>}
          {decider.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{decider.error instanceof Error ? decider.error.message : 'La réponse n’a pas pu être enregistrée.'}</p>}
          <div className="mt-4 flex flex-wrap gap-2">
            <Button disabled={decider.isPending} onClick={() => repondre('CONFIRME')}>Donner mon accord</Button>
            <Button variant="secondary" disabled={decider.isPending} onClick={() => repondre('REFUSE')}>Refuser</Button>
          </div>
          <p className="mt-3 text-sm text-muted">Lien valable jusqu’au {dateHeure(data.lien_valable_jusqu_au)}.</p>
        </Card>
      )}
    </div>
  )
}

function Reponse({ decision, prenom }: { decision: Decision; prenom: string }) {
  if (decision === 'REFUSE') return <Notice>Votre refus est enregistré. Le compte de {prenom} reste fermé.</Notice>
  return (
    <>
      <Notice tone="ok">Merci, votre accord est enregistré. {prenom} peut utiliser son compte.</Notice>
      <Card className="mt-5" title="Suivre sa progression">
        <p className="text-muted">
          Créez un compte parent avec <b>l’adresse e-mail qui a reçu ce lien</b>, puis ajoutez votre enfant : le suivi s’ouvre aussitôt.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          <ButtonLink to="/inscription?role=PARENT">Créer mon compte parent</ButtonLink>
          <ButtonLink to="/connexion" variant="secondary">J’ai déjà un compte</ButtonLink>
        </div>
      </Card>
    </>
  )
}
