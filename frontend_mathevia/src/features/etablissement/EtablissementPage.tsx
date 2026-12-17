import { useState } from 'react'
import { ButtonLink, Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { Field, Input } from '@/shared/ui/Field'
import { ApiError } from '@/shared/api/client'
import { flags } from '@/shared/lib/featureFlags'
import { dateCourte, STATUT_ABONNEMENT_LABELS } from '@/shared/lib/libelles'
import type { ClasseEtablissement, PlacesVue } from '@/shared/api/types'
import { messageErreur } from '@/features/encadrement/messages'
import { Chiffre } from '@/features/suivi/SuiviEleveVue'
import { useActions, useEquipe, usePlaces } from './api'
import { ClassesCard } from './ClassesCard'
import { EquipeCard } from './EquipeCard'

/** Espace de l'établissement : enseignants, classes, résultats moyens et places (ET-01 à ET-03, C24). */
export function EtablissementPage() {
  const { data, isLoading, error } = useEquipe()
  const { data: places, error: erreurPlaces } = usePlaces()
  const sansAbonnement = erreurPlaces instanceof ApiError && erreurPlaces.status === 404

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <p role="alert" className="text-danger-ink">{messageErreur(error, 'L’établissement n’a pas pu être chargé.')}</p>

  return (
    <>
      <h1 className="mb-4 text-[32px] font-extrabold">{data.etablissement}</h1>
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Chiffre libelle="Enseignants" valeur={data.enseignants} />
        <Chiffre libelle="Classes" valeur={data.classes.length} />
        <Chiffre libelle="Élèves" valeur={data.eleves} />
        <Chiffre libelle="Places attribuées" valeur={places ? `${places.attribuees} / ${places.nombre_places}` : '—'} />
      </dl>
      <div className="mt-5 grid items-start gap-5 lg:grid-cols-[1.4fr_1fr]">
        <ClassesCard classes={data.classes} effectifMin={data.effectif_min} abonne={!!places} />
        <EquipeCard equipe={data.equipe} />
      </div>
      {sansAbonnement && (
        <Card title="Places pour vos élèves" className="mt-5">
          <p className="text-muted">Sans abonnement, vos classes utilisent les contenus gratuits. Un abonnement d’établissement ouvre tout le catalogue à chaque élève qui a une place.</p>
          {flags.abonnement && <ButtonLink to="/app/abonnement" variant="secondary" size="sm" className="mt-4">Voir les offres</ButtonLink>}
        </Card>
      )}
      {places && <Places places={places} classes={data.classes} />}
    </>
  )
}

function Places({ places, classes }: { places: PlacesVue; classes: ClasseEtablissement[] }) {
  const { attribuer, liberer } = useActions()
  const [email, setEmail] = useState('')
  const [erreur, setErreur] = useState<string>()
  const occupees = places.places.filter((p) => p.id_utilisateur)
  const classeDe = (id: string | null) => (id ? (classes.find((c) => c.id_groupe === id)?.nom ?? 'Autre classe') : '—')

  async function ajouter() {
    setErreur(undefined)
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email.trim())) return setErreur('Indiquez l’adresse e-mail d’un élève.')
    try {
      await attribuer.mutateAsync(email.trim())
      setEmail('')
    } catch (e) {
      setErreur(messageErreur(e, "L'attribution a échoué."))
    }
  }

  return (
    <Card title="Places de l’abonnement" className="mt-5">
      <p className="flex flex-wrap items-center gap-2">
        <Chip tone={places.statut === 'ACTIF' ? 'ok' : 'plain'}>{STATUT_ABONNEMENT_LABELS[places.statut]}</Chip>
        <span className="text-sm text-muted">{places.nombre_places - places.attribuees} place(s) libre(s) sur {places.nombre_places}</span>
      </p>
      <div className="my-3"><ProgressBar value={(places.attribuees / places.nombre_places) * 100} label="Places attribuées" /></div>
      <div className="flex max-w-[560px] flex-wrap items-end gap-2">
        <div className="min-w-[220px] flex-1">
          <Field label="Donner une place à un élève" htmlFor="place-email">
            <Input id="place-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="eleve@exemple.fr" />
          </Field>
        </div>
        <Button disabled={attribuer.isPending} onClick={ajouter}>Attribuer</Button>
      </div>
      {(erreur || liberer.isError) && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur ?? messageErreur(liberer.error, 'La place n’a pas pu être libérée.')}</p>}
      {occupees.length > 0 && (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line">
                <th className="py-2 pr-3">Élève</th>
                <th className="py-2 pr-3">Classe</th>
                <th className="py-2 pr-3">Depuis le</th>
                <th className="py-2"><span className="sr-only">Action</span></th>
              </tr>
            </thead>
            <tbody>
              {occupees.map((p) => (
                <tr key={p.numero} className="border-b border-line last:border-0">
                  <td className="py-2 pr-3 font-semibold">{p.prenom} {p.nom}</td>
                  <td className="py-2 pr-3 text-muted">{classeDe(p.id_groupe)}</td>
                  <td className="py-2 pr-3 text-muted">{dateCourte(p.date_attribution)}</td>
                  <td className="py-2"><Button size="sm" variant="secondary" disabled={liberer.isPending} onClick={() => liberer.mutate(p.numero)}>Libérer</Button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  )
}
