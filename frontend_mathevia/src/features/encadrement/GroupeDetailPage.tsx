import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select } from '@/shared/ui/Field'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { dateCourte, STATUT_AFFECTATION_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { api } from '@/shared/api/client'
import type { PageRessources } from '@/shared/api/types'
import { encadrementApi, GROUPES_KEY, useParcours } from './api'

const detailKey = (id: string) => ['groupes', id] as const

/** Détail d'un groupe : membres, affectations, suivi (C21, C22). */
export function GroupeDetailPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const [email, setEmail] = useState('')
  const [cible, setCible] = useState('')
  const [consigne, setConsigne] = useState('')
  const [echeance, setEcheance] = useState('')
  const [erreur, setErreur] = useState<string>()

  const { data: groupe, isLoading } = useQuery({ queryKey: detailKey(id), queryFn: () => encadrementApi.groupe(id), enabled: !!id })
  const { data: suivi } = useQuery({ queryKey: [...detailKey(id), 'suivi'], queryFn: () => encadrementApi.suivi(id), enabled: !!id })
  const { data: parcours } = useParcours()
  const { data: ressources } = useQuery({
    queryKey: ['ressources-affectables'],
    queryFn: () => api<PageRessources>('/ressources?limite=100'),
  })

  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: detailKey(id) })
    await qc.invalidateQueries({ queryKey: GROUPES_KEY })
  }
  const ajouter = useMutation({ mutationFn: (mail: string) => encadrementApi.ajouterApprenant(id, mail), onSuccess: invalider })
  const retirer = useMutation({ mutationFn: (idApprenant: string) => encadrementApi.retirerApprenant(id, idApprenant), onSuccess: invalider })
  const affecter = useMutation({
    mutationFn: (payload: { id_ressource?: string; id_parcours?: string; date_echeance?: string | null; consigne?: string | null }) =>
      encadrementApi.affecter(id, payload),
    onSuccess: invalider,
  })
  const desaffecter = useMutation({
    mutationFn: (idAffectation: string) => encadrementApi.retirerAffectation(id, idAffectation),
    onSuccess: invalider,
  })
  const supprimer = useMutation({ mutationFn: () => encadrementApi.supprimerGroupe(id) })

  async function ajouterMembre() {
    setErreur(undefined)
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return setErreur('Indiquez une adresse e-mail valide.')
    try {
      await ajouter.mutateAsync(email.trim())
      setEmail('')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'ajout a échoué.")
    }
  }

  async function ajouterAffectation() {
    setErreur(undefined)
    if (!cible) return setErreur('Choisissez une ressource ou un parcours.')
    const [genre, ref] = cible.split(':')
    try {
      await affecter.mutateAsync({
        [genre === 'parcours' ? 'id_parcours' : 'id_ressource']: ref,
        consigne: consigne.trim() || null,
        date_echeance: echeance ? new Date(echeance).toISOString() : null,
      })
      setCible('')
      setConsigne('')
      setEcheance('')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'affectation a échoué.")
    }
  }

  const affectables = (ressources?.ressources ?? []).filter((r) => r.type_ressource === 'QUIZ' || r.type_ressource === 'EXERCICE')

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!groupe) return <Notice tone="warn">Ce groupe est introuvable.</Notice>

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex-1">
          <Link to="/app/enseignant" className="text-sm">← Mes groupes</Link>
          <h1 className="mt-1 text-[32px] font-extrabold">{groupe.nom}</h1>
          <p className="text-muted">
            {groupe.niveau ? `Niveau ${groupe.niveau} · ` : ''}{groupe.apprenants.length} apprenant{groupe.apprenants.length > 1 ? 's' : ''} · créé le {dateCourte(groupe.date_creation)}
          </p>
        </div>
        <ButtonLink to="/app/enseignant" variant="secondary" size="sm">Tous les groupes</ButtonLink>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => { if (confirm('Supprimer ce groupe ?')) supprimer.mutate() }}
          disabled={supprimer.isPending}
        >
          Supprimer
        </Button>
      </div>

      {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{erreur}</p>}

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Apprenants">
          {groupe.apprenants.length === 0 && <p className="text-muted">Aucun apprenant.</p>}
          <ul className="mb-4 flex flex-col gap-2">
            {groupe.apprenants.map((a) => (
              <li key={a.id_apprenant} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="flex-1 font-semibold">{a.prenom} {a.nom}</span>
                <span className="text-sm text-muted">ajouté le {dateCourte(a.date_ajout)}</span>
                <Button variant="secondary" size="sm" disabled={retirer.isPending} onClick={() => retirer.mutate(a.id_apprenant)}>Retirer</Button>
              </li>
            ))}
          </ul>
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-[200px] flex-1">
              <Field label="Ajouter par e-mail" htmlFor="membre-email">
                <Input id="membre-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="apprenant@exemple.fr" />
              </Field>
            </div>
            <Button size="sm" disabled={ajouter.isPending} onClick={ajouterMembre}>Ajouter</Button>
          </div>
        </Card>

        <Card title="Affectations">
          {groupe.affectations.length === 0 && <p className="text-muted">Aucune affectation.</p>}
          <ul className="mb-4 flex flex-col gap-2">
            {groupe.affectations.map((a) => (
              <li key={a.id_affectation} className="rounded-lg border border-line p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="flex-1 font-semibold">{a.titre}</span>
                  <Chip tone="plain">{a.type_ressource ? TYPE_RESSOURCE_LABELS[a.type_ressource] : 'Parcours'}</Chip>
                  <span className="text-sm text-muted">{a.faits === null ? 'non suivi' : `${a.faits}/${a.destinataires} faits`}</span>
                  <Button variant="secondary" size="sm" disabled={desaffecter.isPending} onClick={() => desaffecter.mutate(a.id_affectation)}>Retirer</Button>
                </div>
                {a.consigne && <p className="mt-1 text-sm">{a.consigne}</p>}
                <p className="mt-1 text-sm text-muted">
                  Affectée le {dateCourte(a.date_affectation)}
                  {a.date_echeance ? ` · échéance ${dateCourte(a.date_echeance)}` : ''}
                </p>
              </li>
            ))}
          </ul>
          <div className="flex flex-col gap-2.5">
            <Field label="Ressource ou parcours" htmlFor="affectation-cible">
              <Select id="affectation-cible" value={cible} onChange={(e) => setCible(e.target.value)}>
                <option value="">Choisir…</option>
                {affectables.length > 0 && (
                  <optgroup label="Ressources">
                    {affectables.map((r) => <option key={r.id_ressource} value={`ressource:${r.id_ressource}`}>{r.titre}</option>)}
                  </optgroup>
                )}
                {parcours?.length ? (
                  <optgroup label="Parcours">
                    {parcours.map((p) => <option key={p.id_parcours} value={`parcours:${p.id_parcours}`}>{p.titre}</option>)}
                  </optgroup>
                ) : null}
              </Select>
            </Field>
            <Field label="Consigne (facultatif)" htmlFor="affectation-consigne">
              <Input id="affectation-consigne" value={consigne} onChange={(e) => setConsigne(e.target.value)} />
            </Field>
            <Field label="Échéance (facultatif)" htmlFor="affectation-echeance">
              <Input id="affectation-echeance" type="date" value={echeance} onChange={(e) => setEcheance(e.target.value)} />
            </Field>
            <Button disabled={affecter.isPending} onClick={ajouterAffectation}>Affecter</Button>
          </div>
        </Card>
      </div>

      <Card title="Suivi par notion" className="mt-5">
        {suivi?.notions.length ? (
          <div className="flex flex-col gap-3">
            {suivi.notions.map((n) => (
              <div key={n.code}>
                <div className="flex justify-between text-sm font-semibold">
                  <span>{n.notion}</span>
                  <span>{n.pourcentage} % · {n.apprenants} apprenant{n.apprenants > 1 ? 's' : ''}</span>
                </div>
                <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} /></div>
              </div>
            ))}
          </div>
        ) : <p className="text-muted">Pas encore de progression enregistrée.</p>}
      </Card>

      {suivi?.apprenants.length ? (
        <Card title="Apprenants" className="mt-5">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-line">
                  <th className="py-2 pr-3">Apprenant</th>
                  <th className="py-2 pr-3">Quiz terminés</th>
                  <th className="py-2 pr-3">Réussite</th>
                  <th className="py-2">Affectations</th>
                </tr>
              </thead>
              <tbody>
                {suivi.apprenants.map((a) => (
                  <tr key={a.id_apprenant} className="border-b border-line last:border-0">
                    <td className="py-2 pr-3 font-semibold">{a.prenom} {a.nom}</td>
                    <td className="py-2 pr-3">{a.donnees_visibles ? (a.quiz_termines ?? '—') : 'Non visible'}</td>
                    <td className="py-2 pr-3">{a.donnees_visibles && a.pourcentage !== null ? `${a.pourcentage} %` : '—'}</td>
                    <td className="py-2">
                      {a.affectations.length
                        ? a.affectations.map((x) => `${x.titre} (${STATUT_AFFECTATION_LABELS[x.statut]})`).join(', ')
                        : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}
    </>
  )
}
