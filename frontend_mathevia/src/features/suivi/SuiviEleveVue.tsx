import type { ReactNode } from 'react'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { dateCourte, STATUT_AFFECTATION_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { NotionProgression, SemaineSuivi, StatutAffectation, SuiviEleve, TravailSuivi } from '@/shared/api/types'
import { TexteMath } from '@/shared/components/TexteMath'
import { noteSur20 } from '@/features/travail/note'
import { EvolutionCriteres } from './Criteres'
import { MAITRISE_LABELS } from './appreciations'
import { ErreursEleve } from './Erreurs'

export function StatutTravail({ statut }: { statut: StatutAffectation }) {
  return <Chip tone={statut === 'FAIT' ? 'ok' : statut === 'EN_RETARD' ? 'danger' : 'plain'}>{STATUT_AFFECTATION_LABELS[statut]}</Chip>
}

export function Chiffre({ libelle, valeur, alerte = false }: { libelle: string; valeur: ReactNode; alerte?: boolean }) {
  return (
    <div className={`rounded-xl px-4 py-3 ${alerte ? 'bg-danger/10' : 'bg-tint'}`}>
      <dt className="text-sm text-muted">{libelle}</dt>
      <dd className={`text-xl font-extrabold ${alerte ? 'text-danger-ink' : ''}`}>{valeur}</dd>
    </div>
  )
}

function Barre({ libelle, detail, valeur, alerte = false }: { libelle: string; detail: string; valeur: number; alerte?: boolean }) {
  return (
    <div>
      <div className="flex justify-between gap-3 text-sm font-semibold"><span>{libelle}</span><span className={alerte ? 'text-danger-ink' : ''}>{detail}</span></div>
      <div className="mt-1.5"><ProgressBar value={valeur} label={libelle} tone={alerte ? 'danger' : 'brand'} /></div>
    </div>
  )
}

/** Notions et leur niveau de maîtrise, la plus fragile d'abord (DG-01). */
export function ListeNotions({ notions, detail }: {
  notions: NotionProgression[]
  detail?: (code: string) => string
}) {
  return (
    <div className="flex flex-col gap-3">
      {[...notions].sort((a, b) => a.pourcentage - b.pourcentage).map((n) => (
        <Barre key={n.code} libelle={n.notion} detail={`${MAITRISE_LABELS[n.maitrise]} · ${n.pourcentage} %${detail?.(n.code) ?? ''}`} valeur={n.pourcentage} alerte={n.maitrise === 'A_RENFORCER'} />
      ))}
    </div>
  )
}

export const LegendeMaitrise = () => (
  <p className="mt-3 text-sm text-muted">{'À renforcer\u00a0: moins de 50 % de réussite. Acquise\u00a0: 80\u00a0% ou plus, sur au moins 5 questions.'}</p>
)

export function Evolution({ semaines }: { semaines: SemaineSuivi[] }) {
  if (!semaines.length) return <p className="text-muted">Aucun quiz terminé ces six dernières semaines.</p>
  return (
    <div className="flex flex-col gap-3">
      {semaines.map((s) => (
        <Barre key={s.debut} libelle={`Semaine du ${dateCourte(s.debut)}`} detail={`${s.pourcentage} % · ${s.quiz} quiz`} valeur={s.pourcentage} />
      ))}
    </div>
  )
}

function Travail({ travail: t, action }: { travail: TravailSuivi; action?: ReactNode }) {
  return (
    <li className="rounded-lg border border-line p-3">
      <p className="flex flex-wrap items-center gap-2">
        <span className="flex-1 font-semibold">{t.titre}</span>
        {t.note !== null && <b>{noteSur20(t.note)}</b>}
        <StatutTravail statut={t.statut} />
      </p>
      <p className="mt-1 text-sm text-muted">
        {t.type_ressource ? TYPE_RESSOURCE_LABELS[t.type_ressource] : 'Parcours'} · {t.classe} · {t.enseignant}
        {t.date_rendu
          ? ` · rendu le ${dateCourte(t.date_rendu)}`
          : t.date_echeance
            ? ` · pour le ${dateCourte(t.date_echeance)}`
            : ''}
        {t.id_copie && (t.date_correction ? ' · copie corrigée' : ' · en attente de correction')}
      </p>
      {t.consigne && <p className="mt-1 text-sm">Consigne : {t.consigne}</p>}
      {t.commentaire && <p className="mt-2 rounded-lg bg-tint px-3 py-2 text-sm"><TexteMath texte={t.commentaire} /></p>}
      {action}
    </li>
  )
}

const ORDRE: Record<StatutAffectation, number> = { EN_RETARD: 0, A_FAIRE: 1, NON_SUIVI: 2, FAIT: 3 }

/** Suivi d'un élève, commun au parent et à l'enseignant. Les cartes propres à chacun vont dans `children`. */
export function SuiviEleveVue({ suivi, actionTravail, children }: {
  suivi: SuiviEleve
  actionTravail?: (travail: TravailSuivi) => ReactNode
  children?: ReactNode
}) {
  const retards = suivi.travaux.filter((t) => t.statut === 'EN_RETARD').length
  const aFaire = suivi.travaux.filter((t) => t.statut === 'A_FAIRE').length
  const travaux = [...suivi.travaux].sort((a, b) => ORDRE[a.statut] - ORDRE[b.statut])
  return (
    <>
      <dl className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Chiffre libelle="Travail à faire" valeur={aFaire} />
        <Chiffre libelle="En retard" valeur={retards} alerte={retards > 0} />
        <Chiffre libelle="Réussite aux quiz" valeur={suivi.pourcentage === null ? '—' : `${suivi.pourcentage} %`} />
        <Chiffre libelle="Activités sur 7 jours" valeur={suivi.activites_7_jours} />
      </dl>
      <p className="mt-2 text-sm text-muted">
        {suivi.derniere_activite ? `Dernière activité le ${dateCourte(suivi.derniere_activite)}.` : 'Aucune activité pour le moment.'}
      </p>
      <div className="mt-5 grid items-start gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div className="flex flex-col gap-5">
          <Card title="Travail donné">
            {travaux.length === 0 && <p className="text-muted">Aucun travail donné.</p>}
            <ul className="flex flex-col gap-2.5">
              {travaux.map((t) => <Travail key={t.id_affectation} travail={t} action={actionTravail?.(t)} />)}
            </ul>
          </Card>
          {children}
        </div>
        <div className="flex flex-col gap-5">
          <Card title="Notions travaillées">
            {suivi.notions.length
              ? <><ListeNotions notions={suivi.notions} /><LegendeMaitrise /></>
              : <p className="text-muted">Les notions s’affichent après le premier quiz terminé.</p>}
          </Card>
          <Card title="Rigueur des copies"><EvolutionCriteres criteres={suivi.criteres} /></Card>
          <Card title="Erreurs qui reviennent"><ErreursEleve erreurs={suivi.erreurs} /></Card>
          <Card title="Évolution"><Evolution semaines={suivi.evolution} /></Card>
          <Card title="Derniers quiz">
            {suivi.resultats.length === 0 && <p className="text-muted">Aucun quiz terminé.</p>}
            <ul className="flex flex-col gap-2">
              {suivi.resultats.map((r) => (
                <li key={`${r.titre}-${r.date_fin}`} className="flex flex-wrap justify-between gap-2 text-sm">
                  <span className="flex-1">{r.titre}</span>
                  <span className="text-muted">{dateCourte(r.date_fin)}</span>
                  <b>{r.pourcentage} %</b>
                </li>
              ))}
            </ul>
          </Card>
        </div>
      </div>
    </>
  )
}
