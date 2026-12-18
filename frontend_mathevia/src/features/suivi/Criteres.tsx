import { Chip } from '@/shared/ui/Chip'
import { dateCourte } from '@/shared/lib/libelles'
import type { Appreciations, RepartitionCritereVue, SuiviCritereVue } from '@/shared/api/types'
import { APPRECIATION_LABELS, CRITERE_LABELS, CRITERES, tonAppreciation } from './appreciations'

/** Avis de l'enseignant sur une copie. */
export function AppreciationsCopie({ copie }: { copie: Appreciations }) {
  const donnees = CRITERES.filter(({ champ }) => copie[champ])
  if (!donnees.length) return null
  return (
    <dl className="mt-3 flex flex-col gap-2">
      {donnees.map(({ champ, libelle }) => (
        <div key={champ} className="flex flex-wrap items-center gap-2">
          <dt className="w-32 font-semibold">{libelle}</dt>
          <dd><Chip tone={tonAppreciation(copie[champ]!)}>{APPRECIATION_LABELS[copie[champ]!]}</Chip></dd>
        </div>
      ))}
    </dl>
  )
}

/** Évolution d'un élève : de la copie la plus ancienne à la plus récente. */
export function EvolutionCriteres({ criteres }: { criteres: SuiviCritereVue[] }) {
  if (!criteres.length) return <p className="text-muted">Les avis de l’enseignant sur le raisonnement, la rédaction et les calculs s’affichent après une copie corrigée.</p>
  return (
    <>
      <dl className="flex flex-col gap-3">
        {criteres.map((c) => (
          <div key={c.critere}>
            <dt className="mb-1.5 font-semibold">{CRITERE_LABELS[c.critere]}</dt>
            <dd>
              <ol className="flex flex-wrap items-start gap-2">
                {c.appreciations.map((a, i) => (
                  <li key={i} className="flex flex-col items-center" title={a.titre}>
                    <Chip tone={tonAppreciation(a.appreciation)}>{APPRECIATION_LABELS[a.appreciation]}</Chip>
                    <span className="mt-0.5 text-xs text-muted">{dateCourte(a.date)}</span>
                  </li>
                ))}
              </ol>
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-sm text-muted">De la copie la plus ancienne à la plus récente.</p>
    </>
  )
}

/** Nombre d'élèves d'une classe selon leur dernière appréciation. */
export function CriteresClasse({ criteres }: { criteres: RepartitionCritereVue[] }) {
  if (!criteres.length) return <p className="text-muted">Donnez un avis sur le raisonnement, la rédaction ou les calculs en corrigeant une copie : la synthèse s’affiche ici.</p>
  return (
    <>
      <dl className="flex flex-col gap-3">
        {criteres.map((c) => (
          <div key={c.critere} className="flex flex-wrap items-center gap-2">
            <dt className="w-32 font-semibold">{CRITERE_LABELS[c.critere]}</dt>
            <dd className="flex flex-wrap gap-2">
              {([['A_REVOIR', c.a_revoir], ['ASSEZ_BIEN', c.assez_bien], ['BIEN', c.bien]] as const).filter(([, n]) => n > 0).map(([a, n]) => (
                <Chip key={a} tone={tonAppreciation(a)}>{APPRECIATION_LABELS[a]} : {n}</Chip>
              ))}
            </dd>
          </div>
        ))}
      </dl>
      <p className="mt-3 text-sm text-muted">Nombre d’élèves, d’après leur dernière copie appréciée.</p>
    </>
  )
}
