import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input, Select } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { parNiveau } from '@/shared/lib/ressources'
import { libelleNiveau } from '@/shared/lib/niveaux'
import type { ClasseEtablissement } from '@/shared/api/types'
import { finDeJournee } from '@/features/encadrement/dates'
import { messageErreur } from '@/features/encadrement/messages'
import { etablissementApi, useActions } from './api'

const taux = (valeur: number | null) => (valeur === null ? '—' : `${valeur} %`)

/** Classes des enseignants de l'équipe : résultats moyens, places, activités (ET-01 à ET-03). */
export function ClassesCard({ classes, effectifMin, abonne }: { classes: ClasseEtablissement[]; effectifMin: number; abonne: boolean }) {
  const { rattacher, detacher } = useActions()
  const [message, setMessage] = useState<string>()
  const erreur = rattacher.error ?? detacher.error

  return (
    <Card title="Classes">
      {classes.length === 0 ? (
        <p className="text-muted">Les classes apparaissent quand un enseignant a rejoint l’équipe.</p>
      ) : (
        <p className="mb-3 text-sm text-muted">Résultats moyens, affichés à partir de {effectifMin} élèves. Les résultats d’un élève restent entre lui, ses parents et ses enseignants.</p>
      )}
      {message && <div className="mb-3"><Notice tone="ok">{message}</Notice></div>}
      {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{messageErreur(erreur, 'L’action a échoué.')}</p>}
      <ul className="flex flex-col gap-3">
        {classes.map((c) => (
          <li key={c.id_groupe} className="rounded-lg border border-line p-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="flex-1"><b>{c.nom}</b> <span className="text-sm text-muted">{c.niveau ? `${libelleNiveau(c.niveau)} · ` : ''}{c.enseignant}</span></span>
              {c.rattachee && <Chip tone="ok">Places attribuées</Chip>}
            </div>
            <dl className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
              <div><dt className="text-muted">Élèves</dt><dd className="font-bold">{c.eleves}</dd></div>
              <div><dt className="text-muted">Réussite aux quiz</dt><dd className="font-bold">{taux(c.reussite)}</dd></div>
              <div><dt className="text-muted">Travaux donnés</dt><dd className="font-bold">{c.travaux_donnes}</dd></div>
              <div><dt className="text-muted">Travail fait</dt><dd className="font-bold">{taux(c.travail_fait)}</dd></div>
            </dl>
            {c.a_renforcer.length > 0 && <p className="mt-2 text-sm">À renforcer : {c.a_renforcer.join(', ')}.</p>}
            <div className="mt-3 flex flex-wrap gap-2">
              {abonne && (c.rattachee ? (
                <Button size="sm" variant="secondary" disabled={detacher.isPending} onClick={() => { setMessage(undefined); detacher.mutate(c.id_groupe, { onSuccess: (b) => setMessage(`${b.places} place(s) libérée(s).`) }) }}>Libérer les places</Button>
              ) : (
                <Button size="sm" variant="secondary" disabled={rattacher.isPending} onClick={() => { setMessage(undefined); rattacher.mutate(c.id_groupe, { onSuccess: (b) => setMessage(`${b.places} place(s) attribuée(s) à ${c.nom}.`) }) }}>Donner une place à chaque élève</Button>
              ))}
            </div>
          </li>
        ))}
      </ul>
      {classes.some((c) => c.eleves > 0) && <DonnerActivite classes={classes.filter((c) => c.eleves > 0)} />}
    </Card>
  )
}

function DonnerActivite({ classes }: { classes: ClasseEtablissement[] }) {
  const qc = useQueryClient()
  const { data: activites } = useQuery({ queryKey: ['etablissement', 'activites'], queryFn: etablissementApi.activites })
  const [choisies, setChoisies] = useState<string[]>([])
  const [ressource, setRessource] = useState('')
  const [consigne, setConsigne] = useState('')
  const [echeance, setEcheance] = useState('')
  const [bilan, setBilan] = useState<{ classe: string; erreur?: string }[]>([])
  const donner = useMutation({
    mutationFn: async () => {
      const lignes = []
      for (const c of classes.filter((x) => choisies.includes(x.id_groupe))) {
        try {
          await etablissementApi.donner(c.id_groupe, { id_ressource: ressource, consigne: consigne.trim() || null, date_echeance: finDeJournee(echeance) })
          lignes.push({ classe: c.nom })
        } catch (e) {
          lignes.push({ classe: c.nom, erreur: messageErreur(e, 'échec') })
        }
      }
      return lignes
    },
    onSuccess: async (lignes) => {
      setBilan(lignes)
      setChoisies([])
      await qc.invalidateQueries({ queryKey: ['etablissement', 'equipe'] })
    },
  })

  return (
    <details className="mt-5 rounded-lg border border-line p-3">
      <summary className="cursor-pointer font-bold">Donner une activité à des classes</summary>
      <div className="mt-3 flex flex-col gap-2.5">
        <fieldset className="flex flex-wrap gap-3">
          <legend className="mb-1 text-sm font-semibold">Classes</legend>
          {classes.map((c) => (
            <label key={c.id_groupe} className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={choisies.includes(c.id_groupe)}
                onChange={(e) => setChoisies((l) => (e.target.checked ? [...l, c.id_groupe] : l.filter((i) => i !== c.id_groupe)))}
              />
              {c.nom} ({c.enseignant})
            </label>
          ))}
        </fieldset>
        <Field label="Quiz ou exercice du catalogue" htmlFor="activite-ressource">
          <Select id="activite-ressource" value={ressource} onChange={(e) => setRessource(e.target.value)}>
            <option value="">Choisir…</option>
            {parNiveau(activites ?? []).map((n) => (
              <optgroup key={n.code} label={n.libelle}>
                {n.ressources.map((r) => <option key={r.id_ressource} value={r.id_ressource}>{TYPE_RESSOURCE_LABELS[r.type_ressource]} : {r.titre}</option>)}
              </optgroup>
            ))}
          </Select>
        </Field>
        <Field label="Consigne (facultatif)" htmlFor="activite-consigne">
          <Input id="activite-consigne" maxLength={250} value={consigne} onChange={(e) => setConsigne(e.target.value)} />
        </Field>
        <Field label="Échéance (facultatif)" htmlFor="activite-echeance">
          <Input id="activite-echeance" type="date" value={echeance} onChange={(e) => setEcheance(e.target.value)} />
        </Field>
        <div><Button size="sm" disabled={!ressource || !choisies.length || donner.isPending} onClick={() => donner.mutate()}>Donner l’activité</Button></div>
        {bilan.length > 0 && (
          <ul role="status" className="text-sm">
            {bilan.map((b) => <li key={b.classe} className={b.erreur ? 'text-danger-ink' : ''}><b>{b.classe}</b> : {b.erreur ?? 'activité donnée'}</li>)}
          </ul>
        )}
        <p className="text-sm text-muted">L’enseignant peut modifier ou retirer l’activité, comme ses propres travaux.</p>
      </div>
    </details>
  )
}
