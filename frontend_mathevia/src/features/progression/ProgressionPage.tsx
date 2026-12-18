import { Link } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { Notice } from '@/shared/ui/Notice'
import { nombre } from '@/shared/api/types'
import { points as pointsTexte } from '@/shared/lib/libelles'
import { STATUT_AFFECTATION_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { EvolutionCriteres } from '@/features/suivi/Criteres'
import { MAITRISE_LABELS } from '@/features/suivi/appreciations'
import { ErreursEleve } from '@/features/suivi/Erreurs'
import { LegendeMaitrise } from '@/features/suivi/SuiviEleveVue'
import { useAffectations, useCriteres, useErreurs, useProgression } from './api'

/** Progression de l'apprenant par notion (C22) et travail donné. */
export function ProgressionPage() {
  const { data, isLoading } = useProgression()
  const { data: affectations } = useAffectations()
  const { data: erreurs } = useErreurs()
  const { data: criteres } = useCriteres()
  const faibles = data?.filter((n) => n.maitrise === 'A_RENFORCER') ?? []

  return (
    <>
      <h1 className="text-[32px] font-extrabold">Ma progression</h1>
      <div className="mt-5 grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <Card title="Par notion">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {data?.length === 0 && <p className="text-muted">Aucune progression pour le moment. Faites un quiz pour la démarrer.</p>}
          <div className="flex flex-col gap-3.5">
            {data?.map((n) => (
              <div key={n.code}>
                <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 text-sm font-semibold">
                  <span className="flex flex-wrap items-center gap-2">
                    {n.notion} <Chip tone={n.maitrise === 'ACQUISE' ? 'ok' : n.maitrise === 'A_RENFORCER' ? 'danger' : 'brand'}>{MAITRISE_LABELS[n.maitrise]}</Chip>
                  </span>
                  <span>{n.pourcentage} % · {pointsTexte(nombre(n.score), nombre(n.score_max))} · {n.quiz} quiz</span>
                </div>
                <div className="mt-1.5">
                  <ProgressBar value={n.pourcentage} label={n.notion} tone={n.maitrise === 'A_RENFORCER' ? 'danger' : 'brand'} />
                </div>
              </div>
            ))}
          </div>
          {!!data?.length && <LegendeMaitrise />}
        </Card>
        <div className="flex flex-col gap-5">
          <Card title="À renforcer">
            {faibles.length ? (
              <p className="flex flex-wrap gap-2">{faibles.map((n) => <Chip key={n.code} tone="danger">{n.notion}</Chip>)}</p>
            ) : (
              <p className="text-muted">Aucune notion à renforcer.</p>
            )}
            <p className="mb-4 mt-3 text-muted">Moins de 50 % de réussite : des exercices sur ces notions vous attendent.</p>
            <ButtonLink to="/app/entrainement" variant="secondary" size="sm">S’entraîner</ButtonLink>
          </Card>
          {criteres && criteres.length > 0 && <Card title="Rigueur de mes copies"><EvolutionCriteres criteres={criteres} /></Card>}
          {erreurs && <Card title="Erreurs qui reviennent"><ErreursEleve erreurs={erreurs} refaire /></Card>}
          <Card title="Travail donné">
            {affectations?.length ? (
              <ul className="flex flex-col gap-2.5">
                {affectations.map((a) => (
                  <li key={a.id_affectation} className="rounded-lg border border-line p-3">
                    <p className="flex flex-wrap items-center gap-2 font-semibold">
                      {a.titre}
                      <Chip tone={a.statut === 'FAIT' ? 'ok' : a.statut === 'EN_RETARD' ? 'danger' : 'plain'}>
                        {STATUT_AFFECTATION_LABELS[a.statut]}
                      </Chip>
                    </p>
                    <p className="text-sm text-muted">
                      {a.groupe}
                      {a.type_ressource ? ` · ${TYPE_RESSOURCE_LABELS[a.type_ressource]}` : ''}
                      {a.date_echeance ? ` · échéance ${new Date(a.date_echeance).toLocaleDateString('fr-FR')}` : ''}
                    </p>
                    {a.consigne && <p className="mt-1 text-sm">{a.consigne}</p>}
                    <Link className="mt-1 inline-block text-sm" to={`/app/travail/${a.id_affectation}`}>Ouvrir le travail</Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">Aucun travail donné.</p>
            )}
          </Card>
        </div>
      </div>
      <Notice>
        Votre progression est calculée à partir de vos quiz terminés. Score cumulé : {pointsTexte(data?.reduce((s, n) => s + nombre(n.score), 0) ?? 0, data?.reduce((s, n) => s + nombre(n.score_max), 0) ?? 0)}.
      </Notice>
    </>
  )
}
