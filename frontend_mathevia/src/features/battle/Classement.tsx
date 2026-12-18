import type { BattleVue } from '@/shared/api/types'

const secondes = (ms: number) => `${Math.round(ms / 1000)} s`

/** Joueurs d'une Battle, du premier au dernier ; les noms ne sont envoyés qu'à l'enseignant. */
export function Classement({ battle: b }: { battle: BattleVue }) {
  return (
    <>
      {b.equipes.length > 0 && (
        <ul className="mb-3 flex flex-wrap gap-2">
          {b.equipes.map((e) => (
            <li key={e.equipe} className="rounded-lg bg-tint px-3 py-2 text-sm">
              <b>Équipe {e.equipe}</b> : {e.points_moyens} points en moyenne ({e.joueurs} joueur{e.joueurs > 1 ? 's' : ''})
            </li>
          ))}
        </ul>
      )}
      <ol className="flex flex-col gap-1.5">
        {b.classement.map((j) => (
          <li key={j.pseudonyme} className={`flex flex-wrap items-center gap-x-3 rounded-lg border px-3 py-2 ${j.moi ? 'border-brand bg-tint' : 'border-line'}`}>
            <b className="w-6 text-brand">{j.rang ?? '–'}</b>
            <span className="min-w-[130px] flex-1 font-semibold">
              {j.nom ?? j.pseudonyme}
              {j.moi && ' (moi)'}
              {j.nom && <span className="font-normal text-muted"> · {j.pseudonyme}</span>}
              {j.equipe && <span className="font-normal text-muted"> · équipe {j.equipe}</span>}
            </span>
            <span className="text-sm text-muted">
              {j.rang === null ? 'n’a pas joué' : `${j.justes}/${b.questions} · ${secondes(j.duree_ms)}${j.fini || b.terminee ? '' : ' · en train de jouer'}`}
            </span>
            {j.rang !== null && <b>{j.points} pts</b>}
          </li>
        ))}
      </ol>
    </>
  )
}
