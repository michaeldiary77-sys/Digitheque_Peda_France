import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { useProgression } from './api'

const SEUIL_A_RENFORCER = 30

/** Progression de l'apprenant par notion (C22 : une seule progression par apprenant). */
export function ProgressionPage() {
  const { data } = useProgression()
  const faibles = data?.filter((n) => n.pourcentage < SEUIL_A_RENFORCER) ?? []
  return (
    <>
      <h1 className="text-[32px] font-extrabold">Ma progression</h1>
      <div className="mt-5 grid gap-5 lg:grid-cols-[1.5fr_1fr]">
        <Card title="Par notion">
          <div className="flex flex-col gap-3.5">
            {data?.map((n) => (
              <div key={n.notion}>
                <div className="flex justify-between text-sm font-semibold"><span>{n.notion}</span><span>{n.pourcentage} %</span></div>
                <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} tone={n.pourcentage < SEUIL_A_RENFORCER ? 'danger' : 'brand'} /></div>
              </div>
            ))}
          </div>
        </Card>
        <Card title="À renforcer">
          {faibles.length ? <p className="flex flex-wrap gap-2">{faibles.map((n) => <Chip key={n.notion} tone="danger">{n.notion}</Chip>)}</p> : <p className="text-muted">Aucune notion à renforcer.</p>}
          <p className="mb-4 mt-3 text-muted">Revoyez la ressource ou lancez un quiz sur cette notion.</p>
          <ButtonLink to="/app/ressources" variant="secondary" size="sm">Voir les ressources</ButtonLink>
        </Card>
      </div>
    </>
  )
}
