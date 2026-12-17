import { useState } from 'react'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Textarea } from '@/shared/ui/Field'
import type { InvitationResultat, MembreVueEquipe, ResultatInvitation, StatutMembre } from '@/shared/api/types'
import { lireAdresses, messageErreur } from '@/features/encadrement/messages'
import { useActions } from './api'

const STATUTS: Record<StatutMembre, string> = { MEMBRE: 'Membre', INVITE: 'Invité', REFUSE: 'A refusé', EXPIRE: 'Invitation expirée' }
const RESULTATS: Record<ResultatInvitation, string> = {
  ENVOYEE: 'invitation envoyée',
  EMAIL_NON_ENVOYE: "l'e-mail n'est pas parti, réessayez",
  DEJA_MEMBRE: "déjà dans l'équipe",
  DEJA_INVITEE: "déjà invité aujourd'hui",
  REFUSEE: "l'enseignant a refusé",
}

/** Enseignants de l'établissement : ils rejoignent l'équipe en acceptant l'invitation (ET-01). */
export function EquipeCard({ equipe }: { equipe: MembreVueEquipe[] }) {
  const { inviter, retirer } = useActions()
  const [saisie, setSaisie] = useState('')
  const [erreur, setErreur] = useState<string>()
  const [resultats, setResultats] = useState<InvitationResultat[]>([])

  async function envoyer() {
    setErreur(undefined)
    setResultats([])
    const { adresses, invalides } = lireAdresses(saisie)
    if (invalides.length) return setErreur(`Adresse à corriger : ${invalides.join(', ')}`)
    if (!adresses.length) return setErreur('Indiquez au moins une adresse e-mail.')
    if (adresses.length > 40) return setErreur('40 adresses au maximum par envoi.')
    try {
      setResultats((await inviter.mutateAsync(adresses)).resultats)
      setSaisie('')
    } catch (e) {
      setErreur(messageErreur(e, "L'invitation a échoué."))
    }
  }

  function demanderRetrait(m: MembreVueEquipe) {
    if (m.statut === 'MEMBRE' && !confirm(`Retirer ${m.prenom} ${m.nom} ? Ses classes sont détachées et leurs places libérées.`)) return
    retirer.mutate(m.id_membre)
  }

  return (
    <Card title="Enseignants">
      {equipe.length === 0 && <p className="mb-3 text-muted">Aucun enseignant pour le moment.</p>}
      <ul className="mb-4 flex flex-col gap-2">
        {equipe.map((m) => (
          <li key={m.id_membre} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
            <span className="min-w-0 flex-1 [overflow-wrap:anywhere]">
              {m.nom && <b>{m.prenom} {m.nom}<br /></b>}
              <span className={m.nom ? 'text-sm text-muted' : 'font-semibold'}>{m.email}</span>
            </span>
            <Chip tone={m.statut === 'MEMBRE' ? 'ok' : m.statut === 'INVITE' ? 'plain' : 'danger'}>{STATUTS[m.statut]}</Chip>
            <Button variant="secondary" size="sm" disabled={retirer.isPending} aria-label={`Retirer ${m.email}`} onClick={() => demanderRetrait(m)}>Retirer</Button>
          </li>
        ))}
      </ul>
      <div className="flex flex-col gap-2.5">
        <Field label="Inviter des enseignants" htmlFor="equipe-emails" hint="Une adresse par ligne. Chacun accepte depuis son espace, page « Mes classes ».">
          <Textarea id="equipe-emails" rows={3} value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder={'prof1@exemple.fr\nprof2@exemple.fr'} />
        </Field>
        {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
        {retirer.isError && <p role="alert" className="text-sm font-semibold text-danger-ink">{messageErreur(retirer.error, 'Le retrait a échoué.')}</p>}
        <Button disabled={inviter.isPending} onClick={envoyer}>{inviter.isPending ? 'Envoi…' : 'Envoyer les invitations'}</Button>
        {resultats.length > 0 && (
          <ul role="status" className="flex flex-col gap-1 text-sm">
            {resultats.map((r) => <li key={r.email}><b>{r.email}</b> : {RESULTATS[r.resultat]}</li>)}
          </ul>
        )}
      </div>
    </Card>
  )
}
