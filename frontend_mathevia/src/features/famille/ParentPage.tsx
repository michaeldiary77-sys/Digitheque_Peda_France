import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { CheckboxCard, Field, Input, Select } from '@/shared/ui/Field'
import { dateCourte, LIEN_PARENTE_LABELS } from '@/shared/lib/libelles'
import type { EnfantTableau, LienParente } from '@/shared/api/types'
import { Chiffre } from '@/features/suivi/SuiviEleveVue'
import { noteSur20 } from '@/features/travail/note'
import { familleApi, PARENT_KEY, useDeclarerEnfant, useTableauDeBord } from './api'

const LIENS: LienParente[] = ['MERE', 'PERE', 'TUTEUR_LEGAL', 'AUTRE_RESPONSABLE']

/** Accueil du parent : l'essentiel de chaque enfant, ce qui demande son attention d'abord. */
export function ParentPage() {
  const { data: enfants, isLoading, isError } = useTableauDeBord()
  const [ajout, setAjout] = useState(false)
  const formulaire = ajout || enfants?.length === 0

  return (
    <>
      <div className="mb-5 flex flex-wrap items-center gap-3">
        <div className="flex-1">
          <h1 className="text-[32px] font-extrabold">Mes enfants</h1>
          <p className="text-muted">Le travail donné, les notes et les progrès de vos enfants.</p>
        </div>
        {!formulaire && enfants && <Button variant="secondary" size="sm" onClick={() => setAjout(true)}>Ajouter un enfant</Button>}
      </div>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {isError && <p role="alert" className="text-danger-ink">Vos enfants n’ont pas pu être chargés. Réessayez dans un instant.</p>}
      <div className="flex flex-col gap-5">
        {enfants?.map((e) => (e.statut === 'VERIFIE' ? <CarteEnfant key={e.id_enfant} enfant={e} /> : <LienEnAttente key={e.id_enfant} enfant={e} />))}
        {formulaire && <AjouterEnfant onFini={() => setAjout(false)} />}
      </div>
    </>
  )
}

function CarteEnfant({ enfant: e }: { enfant: EnfantTableau }) {
  const retards = e.en_retard ?? 0
  return (
    <Card title={`${e.prenom} ${e.nom}`}>
      {retards > 0 && <div className="mb-3"><Notice tone="warn">{retards} {retards > 1 ? 'travaux sont' : 'travail est'} en retard.</Notice></div>}
      {e.tuteurs_en_attente > 0 && (
        <div className="mb-3"><Notice>Un enseignant demande à suivre {e.prenom} en tutorat. Ouvrez le suivi pour lui répondre.</Notice></div>
      )}
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Chiffre libelle="Travail à faire" valeur={e.a_faire ?? 0} />
        <Chiffre libelle="Dernière note" valeur={e.derniere_note === null ? '—' : noteSur20(e.derniere_note)} />
        <Chiffre libelle="Réussite aux quiz" valeur={e.pourcentage === null ? '—' : `${e.pourcentage} %`} />
        <Chiffre libelle="Activités sur 7 jours" valeur={e.activites_7_jours ?? 0} />
      </dl>
      <ul className="mt-3 flex flex-col gap-1 text-sm">
        {e.prochaine_echeance && <li>Prochain travail à rendre pour le <b>{dateCourte(e.prochaine_echeance)}</b>.</li>}
        {e.derniere_note_titre && <li>Dernier travail noté : {e.derniere_note_titre}.</li>}
        {e.a_renforcer.length > 0 && (
          <li className="flex flex-wrap items-center gap-1.5">À renforcer : {e.a_renforcer.map((n) => <Chip key={n} tone="danger">{n}</Chip>)}</li>
        )}
      </ul>
      <ButtonLink to={`/app/parent/enfants/${e.id_enfant}`} size="sm" className="mt-4" aria-label={`Voir le suivi de ${e.prenom}`}>Voir le suivi</ButtonLink>
    </Card>
  )
}

function LienEnAttente({ enfant: e }: { enfant: EnfantTableau }) {
  const qc = useQueryClient()
  const annuler = useMutation({ mutationFn: () => familleApi.retirerEnfant(e.id_enfant), onSuccess: () => qc.invalidateQueries({ queryKey: PARENT_KEY }) })
  return (
    <Card title={`${e.prenom} ${e.nom}`}>
      <Chip tone="plain">En attente de confirmation</Chip>
      <p className="mt-3">Le suivi s’ouvre dès que le lien est confirmé :</p>
      <ul className="mt-1 list-disc pl-5 text-sm">
        <li><b>15 ans ou plus</b> : {e.prenom} ouvre son espace, menu « Mes liens », et confirme.</li>
        <li><b>Moins de 15 ans</b> : donnez votre accord avec le lien reçu par e-mail, à la même adresse que votre compte.</li>
      </ul>
      <Button variant="secondary" size="sm" className="mt-4" disabled={annuler.isPending} onClick={() => annuler.mutate()}>Annuler la demande</Button>
    </Card>
  )
}

function AjouterEnfant({ onFini }: { onFini: () => void }) {
  const declarer = useDeclarerEnfant()
  const [email, setEmail] = useState('')
  const [lien, setLien] = useState<LienParente>('MERE')
  const [attestation, setAttestation] = useState(false)
  const [erreur, setErreur] = useState<string>()

  async function ajouter() {
    setErreur(undefined)
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) return setErreur('Indiquez une adresse e-mail valide.')
    if (!attestation) return setErreur("L'attestation d'autorité parentale est obligatoire.")
    try {
      await declarer.mutateAsync({ email: email.trim(), lien_parente: lien, attestation_autorite_parentale: true })
      onFini()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'ajout a échoué.")
    }
  }

  return (
    <Card title="Ajouter un enfant">
      <div className="flex max-w-[560px] flex-col gap-3">
        <p className="text-muted">Votre enfant doit déjà avoir un compte. Indiquez l’adresse e-mail de ce compte.</p>
        <Field label="Adresse e-mail de l’enfant" htmlFor="enfant-email">
          <Input id="enfant-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="enfant@exemple.fr" />
        </Field>
        <Field label="Lien de parenté" htmlFor="enfant-lien">
          <Select id="enfant-lien" value={lien} onChange={(e) => setLien(e.target.value as LienParente)}>
            {LIENS.map((l) => <option key={l} value={l}>{LIEN_PARENTE_LABELS[l]}</option>)}
          </Select>
        </Field>
        <CheckboxCard checked={attestation} onChange={(e) => setAttestation(e.target.checked)}>
          J’atteste disposer de l’autorité parentale sur cet enfant.
        </CheckboxCard>
        {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
        <div><Button disabled={declarer.isPending} onClick={ajouter}>Ajouter</Button></div>
      </div>
    </Card>
  )
}
