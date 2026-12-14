import { useState } from 'react'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Select } from '@/shared/ui/Field'
import { dateCourte, STATUT_DEMANDE_LABELS, TYPE_DROIT_LABELS } from '@/shared/lib/libelles'
import { useDroitMutations, useDroits, rgpdApi, type DroitDemandable } from './api'
import { useConsentements, useConsentementMutations } from './api'

const TYPES: { value: DroitDemandable; label: string }[] = [
  { value: 'RECTIFICATION', label: 'Rectification de mes données' },
  { value: 'EFFACEMENT', label: 'Effacement de mon compte' },
  { value: 'AUTRE_DROIT_RGPD', label: 'Autre droit RGPD' },
]

/** « Mes droits » : consentement RGPD, demandes et export de données (C4, C5). */
export function DroitsPage() {
  const { data: demandes, isLoading } = useDroits()
  const { data: consentements } = useConsentements()
  const { demander } = useDroitMutations()
  const { retirer, redonner } = useConsentementMutations()
  const [type, setType] = useState<DroitDemandable>('RECTIFICATION')
  const [erreur, setErreur] = useState<string>()

  async function envoyer() {
    setErreur(undefined)
    try {
      await demander.mutateAsync(type)
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "La demande n'a pas pu être envoyée.")
    }
  }

  async function exporter() {
    setErreur(undefined)
    try {
      await rgpdApi.exporterDonnees()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'export a échoué.")
    }
  }

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">Mes droits</h1>
      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <Card title="Consentement RGPD">
          <p className="flex flex-wrap items-center gap-2">
            Statut :
            <Chip tone={consentements?.consentement_rgpd ? 'ok' : 'danger'}>
              {consentements?.consentement_rgpd ? 'Accord donné' : 'Accord retiré'}
            </Chip>
          </p>
          <p className="mt-3 text-muted">
            Sans cet accord, l’accès à votre espace est interrompu jusqu’à ce que vous le donniez de nouveau.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            {consentements?.consentement_rgpd ? (
              <Button variant="secondary" disabled={retirer.isPending} onClick={() => retirer.mutate()}>
                Retirer mon consentement
              </Button>
            ) : (
              <Button disabled={redonner.isPending} onClick={() => redonner.mutate()}>
                Redonner mon consentement
              </Button>
            )}
          </div>
        </Card>

        <Card title="Droit d’accès">
          <p className="text-muted">
            Téléchargez l’ensemble des données liées à votre compte, au format JSON.
          </p>
          <Button variant="secondary" className="mt-4" onClick={exporter}>
            Télécharger mes données
          </Button>
        </Card>
      </div>

      <Card title="Nouvelle demande" className="mt-5">
        <div className="flex max-w-[440px] flex-col gap-3">
          <Field label="Type de demande" htmlFor="type-droit">
            <Select id="type-droit" value={type} onChange={(e) => setType(e.target.value as DroitDemandable)}>
              {TYPES.map((t) => (
                <option key={t.value} value={t.value}>{t.label}</option>
              ))}
            </Select>
          </Field>
          {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
          <Button disabled={demander.isPending} onClick={envoyer}>Envoyer la demande</Button>
        </div>
        <Notice tone="warn">
          Une demande d’effacement anonymise votre compte de façon irréversible après traitement par l’administrateur.
        </Notice>
      </Card>

      <Card title="Mes demandes" className="mt-5">
        {isLoading && <p className="text-muted" role="status">Chargement…</p>}
        {demandes?.length === 0 && <p className="text-muted">Aucune demande pour le moment.</p>}
        {demandes?.length ? (
          <ul className="flex flex-col gap-2.5">
            {demandes.map((d) => (
              <li key={d.id_demande_droit_rgpd} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
                <span className="flex-1 font-semibold">{TYPE_DROIT_LABELS[d.type_droit]}</span>
                <Chip tone={d.statut === 'TRAITEE' ? 'ok' : 'plain'}>{STATUT_DEMANDE_LABELS[d.statut]}</Chip>
                <span className="text-sm text-muted">Demandée le {dateCourte(d.date_demande)} · échéance {dateCourte(d.echeance)}</span>
              </li>
            ))}
          </ul>
        ) : null}
      </Card>
    </>
  )
}
