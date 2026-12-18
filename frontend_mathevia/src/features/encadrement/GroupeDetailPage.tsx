import { useState, type ReactNode } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select } from '@/shared/ui/Field'
import { dateCourte, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { libelleNiveau } from '@/shared/lib/niveaux'
import { parNiveau, toutLeCatalogue } from '@/shared/lib/ressources'
import { CriteresClasse } from '@/features/suivi/Criteres'
import { ErreursClasse } from '@/features/suivi/Erreurs'
import { Evolution, ListeNotions } from '@/features/suivi/SuiviEleveVue'
import type { SuiviApprenant, SuiviGroupe } from '@/shared/api/types'
import { CONTENUS_KEY, encadrementApi, GROUPES_KEY, useContenus, useParcours } from './api'
import { BattlesCard } from './BattlesCard'
import { ModifierClasse } from './ModifierClasse'
import { InvitationsCard } from './InvitationsCard'
import { finDeJournee } from './dates'
import { TravailDonne } from './TravailDonne'
import { messageErreur } from './messages'

const detailKey = (id: string) => ['groupes', id] as const

/** Détail d'une classe : élèves, invitations, travail donné, suivi (C21, C22). */
export function GroupeDetailPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const navigate = useNavigate()
  const [cible, setCible] = useState('')
  const [consigne, setConsigne] = useState('')
  const [echeance, setEcheance] = useState('')
  const [erreur, setErreur] = useState<string>()

  const { data: groupe, isLoading } = useQuery({ queryKey: detailKey(id), queryFn: () => encadrementApi.groupe(id), enabled: !!id })
  const { data: suivi } = useQuery({ queryKey: [...detailKey(id), 'suivi'], queryFn: () => encadrementApi.suivi(id), enabled: !!id })
  const { data: parcours } = useParcours()
  const { data: contenus } = useContenus()
  const { data: ressources = [] } = useQuery({ queryKey: ['ressources-affectables'], queryFn: toutLeCatalogue })

  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: detailKey(id) })
    await qc.invalidateQueries({ queryKey: GROUPES_KEY })
    await qc.invalidateQueries({ queryKey: CONTENUS_KEY })
  }
  const retirer = useMutation({ mutationFn: (idApprenant: string) => encadrementApi.retirerApprenant(id, idApprenant), onSuccess: invalider })
  const affecter = useMutation({
    mutationFn: (payload: { id_ressource?: string; id_parcours?: string; date_echeance?: string | null; consigne?: string | null }) =>
      encadrementApi.affecter(id, payload),
    onSuccess: invalider,
  })
  const supprimer = useMutation({
    mutationFn: () => encadrementApi.supprimerGroupe(id),
    onSuccess: async () => {
      navigate('/app/enseignant')
      await qc.invalidateQueries({ queryKey: GROUPES_KEY, exact: true })
    },
    onError: (e) => setErreur(messageErreur(e, 'La suppression a échoué.')),
  })

  async function ajouterAffectation() {
    setErreur(undefined)
    if (!cible) return setErreur('Choisissez une ressource ou un parcours.')
    const [genre, ref] = cible.split(':')
    try {
      await affecter.mutateAsync({
        [genre === 'parcours' ? 'id_parcours' : 'id_ressource']: ref,
        consigne: consigne.trim() || null,
        date_echeance: finDeJournee(echeance),
      })
      setCible('')
      setConsigne('')
      setEcheance('')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Le travail n'a pas pu être donné.")
    }
  }

  const affectables = ressources.filter((r) => ['COURS', 'EXERCICE', 'QUIZ'].includes(r.type_ressource))

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!groupe) return <Notice tone="warn">Cette classe est introuvable.</Notice>

  return (
    <>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <div className="flex-1">
          <Link to="/app/enseignant" className="text-sm">← Mes classes</Link>
          <h1 className="mt-1 text-[32px] font-extrabold">{groupe.nom}</h1>
          <p className="text-muted">
            {groupe.niveau ? `Niveau ${libelleNiveau(groupe.niveau)} · ` : ''}{groupe.apprenants.length} élève{groupe.apprenants.length > 1 ? 's' : ''} · créée le {dateCourte(groupe.date_creation)}
          </p>
        </div>
        <ModifierClasse groupe={groupe} onChange={invalider} />
        <Button
          variant="secondary"
          size="sm"
          onClick={() => { if (confirm('Supprimer cette classe, son travail donné et les copies rendues ?')) supprimer.mutate() }}
          disabled={supprimer.isPending}
        >
          Supprimer
        </Button>
      </div>

      {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{erreur}</p>}

      {/* Ordre du téléphone : élèves, résultats, puis invitations. Sur ordinateur, les invitations sont à côté des élèves. */}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Élèves">
          {groupe.apprenants.length === 0 && <p className="text-muted">Aucun élève pour le moment. Invitez-les par e-mail.</p>}
          <ul className="mb-4 flex flex-col gap-2">
            {groupe.apprenants.map((a) => (
              <li key={a.id_apprenant} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <Link to={`/app/enseignant/${id}/eleves/${a.id_apprenant}`} className="flex-1 font-semibold">{a.prenom} {a.nom}</Link>
                <span className="text-sm text-muted">depuis le {dateCourte(a.date_ajout)}</span>
                <Button variant="secondary" size="sm" disabled={retirer.isPending} onClick={() => retirer.mutate(a.id_apprenant)}>Retirer</Button>
              </li>
            ))}
          </ul>
        </Card>

        {suivi && suivi.apprenants.length > 0 && <div className="min-w-0 lg:col-span-2 lg:row-start-2"><SuiviClasse idGroupe={id} suivi={suivi} /></div>}

        <div className="grid min-w-0 lg:col-start-2 lg:row-start-1">
          <InvitationsCard idGroupe={id} invitations={groupe.invitations} onChange={invalider} />
        </div>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card title="Travail donné">
          {groupe.affectations.length === 0 && <p className="text-muted">Aucun travail donné.</p>}
          <ul className="mb-4 flex flex-col gap-2">
            {groupe.affectations.map((a) => <TravailDonne key={a.id_affectation} idGroupe={id} affectation={a} onChange={invalider} />)}
          </ul>
        </Card>

        <Card title="Donner un travail">
          <div className="flex flex-col gap-2.5">
            <Field label="Contenu, ressource ou parcours" htmlFor="affectation-cible">
              <Select id="affectation-cible" value={cible} onChange={(e) => setCible(e.target.value)}>
                <option value="">Choisir…</option>
                {contenus?.length ? (
                  <optgroup label="Mes contenus">
                    {contenus.map((c) => <option key={c.id_ressource} value={`ressource:${c.id_ressource}`}>{TYPE_RESSOURCE_LABELS[c.type_ressource]} : {c.titre}</option>)}
                  </optgroup>
                ) : null}
                {parNiveau(affectables, groupe.niveau).map((n) => (
                  <optgroup key={n.code} label={`Catalogue, ${n.libelle}`}>
                    {n.ressources.map((r) => <option key={r.id_ressource} value={`ressource:${r.id_ressource}`}>{TYPE_RESSOURCE_LABELS[r.type_ressource]} : {r.titre}</option>)}
                  </optgroup>
                ))}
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
            <Button disabled={affecter.isPending} onClick={ajouterAffectation}>Donner à la classe</Button>
            <p className="text-sm text-muted">Rien à donner ? <Link to="/app/contenus">Créez un cours, un exercice ou un quiz</Link>.</p>
          </div>
        </Card>
      </div>

      <BattlesCard
        idGroupe={id}
        mesQuiz={(contenus ?? []).filter((c) => c.type_ressource === 'QUIZ').map((c) => ({ id: c.id_ressource, titre: c.titre }))}
        catalogue={affectables.filter((r) => r.type_ressource === 'QUIZ' && r.acces !== 'ABONNE').map((r) => ({ id: r.id_ressource, titre: r.titre }))}
      />
    </>
  )
}

/** Erreurs, résultats et difficultés de la classe (EN-07, EN-08, DG-03). */
function SuiviClasse({ idGroupe, suivi }: { idGroupe: string; suivi: SuiviGroupe }) {
  const rigueur = <Card title="Rigueur des copies"><CriteresClasse criteres={suivi.criteres} /></Card>
  if (!suivi.notions.length)
    return (
      <div className="flex flex-col gap-5">
        <ResultatsEleves idGroupe={idGroupe} apprenants={suivi.apprenants}>
          <p className="mt-3 text-sm text-muted">Les difficultés et les erreurs de la classe s’affichent après le premier quiz terminé.</p>
        </ResultatsEleves>
        {suivi.criteres.length > 0 && rigueur}
      </div>
    )
  const fragiles = suivi.notions.filter((n) => suivi.a_renforcer.includes(n.code))
  return (
    <div className="flex flex-col gap-5">
      <Card title="Erreurs qui reviennent dans la classe"><ErreursClasse erreurs={suivi.erreurs} /></Card>
      <ResultatsEleves idGroupe={idGroupe} apprenants={suivi.apprenants} />
      <div className="grid items-start gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card title="Difficultés communes">
          <p className="mb-3 text-muted">
            {fragiles.length ? `À retravailler avec la classe : ${fragiles.map((n) => n.notion).join(', ')}.` : 'Aucune notion sous 50 % de réussite.'}
          </p>
          <ListeNotions notions={suivi.notions} detail={(code) => elevesDe(suivi.notions.find((n) => n.code === code)?.apprenants ?? 0)} />
          {fragiles.length > 0 && <ButtonLink to="/app/contenus" variant="secondary" size="sm" className="mt-4">Préparer un exercice ou un quiz</ButtonLink>}
        </Card>
        <div className="flex flex-col gap-5">
          <Card title="Évolution de la classe"><Evolution semaines={suivi.evolution} /></Card>
          {rigueur}
        </div>
      </div>
    </div>
  )
}

const elevesDe = (n: number) => ` · ${n} élève${n > 1 ? 's' : ''}`

/** Élève à soutenir : travail en retard, ou moins de 50 % de réussite aux quiz. */
const aSoutenir = (a: SuiviApprenant) =>
  a.donnees_visibles && ((a.pourcentage !== null && a.pourcentage < 50) || a.affectations.some((x) => x.statut === 'EN_RETARD'))

function ResultatsEleves({ idGroupe, apprenants, children }: { idGroupe: string; apprenants: SuiviApprenant[]; children?: ReactNode }) {
  const tries = [...apprenants].sort((a, b) => Number(aSoutenir(b)) - Number(aSoutenir(a)))
  return (
    <Card title="Résultats par élève">
      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-line">
              <th className="py-2 pr-2 sm:pr-3">Élève</th>
              <th className="py-2 pr-2 sm:pr-3">Quiz<span className="hidden sm:inline"> terminés</span></th>
              <th className="py-2 pr-2 sm:pr-3">Réussite</th>
              <th className="py-2">Travail<span className="hidden sm:inline"> fait</span></th>
            </tr>
          </thead>
          <tbody>
            {tries.map((a) => {
              const suivis = a.affectations.filter((x) => x.statut !== 'NON_SUIVI')
              const retards = suivis.filter((x) => x.statut === 'EN_RETARD').length
              return (
                <tr key={a.id_apprenant} className="border-b border-line last:border-0">
                  <td className="py-2 pr-2 font-semibold [overflow-wrap:anywhere] sm:pr-3">
                    {a.donnees_visibles ? <Link to={`/app/enseignant/${idGroupe}/eleves/${a.id_apprenant}`}>{a.prenom} {a.nom}</Link> : `${a.prenom} ${a.nom}`}
                    {aSoutenir(a) && <> <Chip tone="danger">À soutenir</Chip></>}
                  </td>
                  <td className="py-2 pr-2 sm:pr-3">{a.donnees_visibles ? (a.quiz_termines ?? '—') : 'Non visible'}</td>
                  <td className="py-2 pr-2 sm:pr-3">{a.donnees_visibles && a.pourcentage !== null ? `${a.pourcentage} %` : '—'}</td>
                  <td className="py-2">
                    {suivis.length ? `${suivis.filter((x) => x.statut === 'FAIT').length}/${suivis.length}` : '—'}
                    {retards > 0 && ` · ${retards} en retard`}
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      {children}
    </Card>
  )
}
