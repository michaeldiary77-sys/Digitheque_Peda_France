import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Textarea } from '@/shared/ui/Field'
import { dateCourte } from '@/shared/lib/libelles'
import type { InvitationResultat, InvitationVue } from '@/shared/api/types'
import { encadrementApi } from './api'
import { lireAdresses, messageErreur, RESULTAT_INVITATION_LABELS } from './messages'

const MAXIMUM = 40

/** Inviter des élèves par e-mail : ils rejoignent la classe en acceptant depuis leur espace. */
export function InvitationsCard({ idGroupe, invitations, onChange }: {
  idGroupe: string
  invitations: InvitationVue[]
  onChange: () => Promise<void>
}) {
  const [saisie, setSaisie] = useState('')
  const [erreur, setErreur] = useState<string>()
  const [resultats, setResultats] = useState<InvitationResultat[]>([])
  const inviter = useMutation({ mutationFn: (emails: string[]) => encadrementApi.inviter(idGroupe, emails), onSuccess: onChange })
  const annuler = useMutation({ mutationFn: (id: string) => encadrementApi.annulerInvitation(idGroupe, id), onSuccess: onChange })

  async function envoyer() {
    setErreur(undefined)
    setResultats([])
    const { adresses, invalides } = lireAdresses(saisie)
    if (invalides.length) return setErreur(`Adresse à corriger : ${invalides.join(', ')}`)
    if (adresses.length === 0) return setErreur('Indiquez au moins une adresse e-mail.')
    if (adresses.length > MAXIMUM) return setErreur(`${MAXIMUM} adresses au maximum par envoi.`)
    try {
      setResultats((await inviter.mutateAsync(adresses)).resultats)
      setSaisie('')
    } catch (e) {
      setErreur(messageErreur(e, "L'invitation a échoué."))
    }
  }

  return (
    <Card title="Inviter des élèves">
      <div className="flex flex-col gap-2.5">
        <Field
          label="Adresses e-mail des élèves"
          htmlFor="invitation-emails"
          hint="Une par ligne. L'élève reçoit un e-mail, puis accepte depuis son accueil. S'il n'a pas de compte, il en crée un avec cette adresse."
        >
          <Textarea id="invitation-emails" rows={3} value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder={'eleve1@exemple.fr\neleve2@exemple.fr'} />
        </Field>
        {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
        <Button disabled={inviter.isPending} onClick={envoyer}>{inviter.isPending ? 'Envoi…' : 'Envoyer les invitations'}</Button>
        {resultats.length > 0 && (
          <ul role="status" className="flex flex-col gap-1 text-sm">
            {resultats.map((r) => <li key={r.email}><b>{r.email}</b> : {RESULTAT_INVITATION_LABELS[r.resultat]}</li>)}
          </ul>
        )}
      </div>

      {invitations.length > 0 && (
        <>
          <h3 className="mb-2 mt-5 font-bold">Invitations en cours</h3>
          <ul className="flex flex-col gap-2">
            {invitations.map((i) => (
              <li key={i.id_invitation} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="min-w-0 flex-1 font-semibold [overflow-wrap:anywhere]">{i.email}</span>
                <Chip tone={i.refusee || i.expiree ? 'danger' : 'plain'}>
                  {i.refusee ? 'Refusée' : i.expiree ? 'Expirée' : `Envoyée le ${dateCourte(i.date_envoi)}`}
                </Chip>
                <Button variant="secondary" size="sm" disabled={annuler.isPending} onClick={() => annuler.mutate(i.id_invitation)}>Annuler</Button>
              </li>
            ))}
          </ul>
        </>
      )}
    </Card>
  )
}
