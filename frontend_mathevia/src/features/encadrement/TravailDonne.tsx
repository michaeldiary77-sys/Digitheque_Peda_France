import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input } from '@/shared/ui/Field'
import { dateCourte, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { AffectationVue } from '@/shared/api/types'
import { encadrementApi } from './api'
import { finDeJournee, jourLocal } from './dates'
import { messageErreur } from './messages'

/** Un travail donné à la classe : avancement, échéance et consigne modifiables (EN-03). */
export function TravailDonne({ idGroupe, affectation: a, onChange }: { idGroupe: string; affectation: AffectationVue; onChange: () => Promise<void> }) {
  const [edition, setEdition] = useState(false)
  const [consigne, setConsigne] = useState(a.consigne ?? '')
  const [echeance, setEcheance] = useState(jourLocal(a.date_echeance))
  const modifier = useMutation({
    mutationFn: () =>
      encadrementApi.modifierAffectation(idGroupe, a.id_affectation, {
        consigne: consigne.trim() || null,
        // Jour inchangé : on renvoie l'échéance d'origine, même passée.
        date_echeance: echeance === jourLocal(a.date_echeance) ? a.date_echeance : finDeJournee(echeance),
      }),
    onSuccess: async () => {
      await onChange()
      setEdition(false)
    },
  })
  const retirer = useMutation({ mutationFn: () => encadrementApi.retirerAffectation(idGroupe, a.id_affectation), onSuccess: onChange })

  function demanderRetrait() {
    const rendues = a.type_ressource === 'EXERCICE' && a.faits ? ` Les ${a.faits} copie(s) rendue(s) seront effacées.` : ''
    if (confirm(`Retirer « ${a.titre} » de la classe ?${rendues}`)) retirer.mutate()
  }

  return (
    <li className="rounded-lg border border-line p-3">
      <div className="flex flex-wrap items-center gap-2">
        <span className="flex-1 font-semibold">{a.titre}</span>
        <Chip tone="plain">{a.type_ressource ? TYPE_RESSOURCE_LABELS[a.type_ressource] : 'Parcours'}</Chip>
        <span className="text-sm text-muted">{a.faits === null ? 'à consulter' : `${a.faits}/${a.destinataires} ${a.type_ressource === 'EXERCICE' ? 'rendus' : 'faits'}`}</span>
        {!edition && <Button variant="secondary" size="sm" aria-label={`Modifier ${a.titre}`} onClick={() => setEdition(true)}>Modifier</Button>}
        <Button variant="secondary" size="sm" disabled={retirer.isPending} onClick={demanderRetrait}>Retirer</Button>
      </div>
      {!edition && a.consigne && <p className="mt-1 text-sm">{a.consigne}</p>}
      <p className="mt-1 text-sm text-muted">
        Donné le {dateCourte(a.date_affectation)}
        {a.date_echeance ? ` · échéance ${dateCourte(a.date_echeance)}` : ''}
      </p>
      {edition && (
        <div className="mt-3 flex flex-col gap-2.5">
          <Field label="Consigne" htmlFor={`consigne-${a.id_affectation}`}>
            <Input id={`consigne-${a.id_affectation}`} maxLength={500} value={consigne} onChange={(e) => setConsigne(e.target.value)} />
          </Field>
          <Field label="Échéance (vide : aucune)" htmlFor={`echeance-${a.id_affectation}`}>
            <Input id={`echeance-${a.id_affectation}`} type="date" value={echeance} onChange={(e) => setEcheance(e.target.value)} />
          </Field>
          {modifier.isError && <p role="alert" className="text-sm font-semibold text-danger-ink">{messageErreur(modifier.error, 'La modification a échoué.')}</p>}
          <div className="flex gap-2">
            <Button size="sm" disabled={modifier.isPending} onClick={() => modifier.mutate()}>Enregistrer</Button>
            <Button variant="ghost" size="sm" onClick={() => setEdition(false)}>Annuler</Button>
          </div>
        </div>
      )}
    </li>
  )
}
