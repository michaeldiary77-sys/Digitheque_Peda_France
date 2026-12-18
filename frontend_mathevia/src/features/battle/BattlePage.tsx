import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import { dateHeure } from '@/shared/lib/libelles'
import { BATTLES_KEY, battleApi } from './api'
import { Classement } from './Classement'
import { issue, titreBattle } from './libelles'

const ACTUALISATION_MS = 15_000

/** Une Battle : avant de jouer, en attente des autres, puis résultat et corrections. */
export function BattlePage() {
  const { id = '' } = useParams()
  const { data: b, isLoading } = useQuery({
    queryKey: [...BATTLES_KEY, id],
    queryFn: () => battleApi.lire(id),
    refetchInterval: (q) => (q.state.data && !q.state.data.terminee ? ACTUALISATION_MS : false),
  })
  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!b) return <Notice tone="warn">Cette Battle est introuvable. <Link to="/app/battles">Revenir aux Battles</Link></Notice>

  const seul = b.format === 'DUEL' && b.joueurs < 2
  return (
    <>
      <Link to="/app/battles" className="text-sm">← Battles</Link>
      <h1 className="mt-1 text-[32px] font-extrabold">{titreBattle(b)}</h1>
      <p className="mb-5 text-muted">
        {b.questions} questions · {b.joueurs} joueur{b.joueurs > 1 ? 's' : ''}
        {b.mon_equipe && ` · vous êtes dans l’équipe ${b.mon_equipe}`}
        {!b.terminee && ` · jusqu’au ${dateHeure(b.date_limite)}`}
      </p>

      {!b.terminee && b.code && seul && (
        <Card title="Donnez ce code à votre camarade" className="mb-5">
          <p className="text-[34px] font-extrabold tracking-[0.2em] text-brand">{b.code}</p>
          <p className="text-muted">Votre camarade, du même niveau que vous, le saisit dans sa page « Battles ».</p>
        </Card>
      )}

      {b.terminee ? (
        <p className="mb-5"><Chip tone={b.victoire ? 'ok' : 'brand'}>{issue(b)}</Chip></p>
      ) : b.etat === 'FINI' ? (
        <div className="mb-5">
          <Notice tone="ok">
            Vous avez fini. {seul ? 'Votre adversaire n’est pas encore là' : 'Les autres n’ont pas tous terminé'} : le résultat et les corrections
            s’afficheront ici, au plus tard le {dateHeure(b.date_limite)}.
          </Notice>
        </div>
      ) : (
        <Card title={b.etat === 'EN_COURS' ? 'Partie commencée' : 'Prêt ?'} className="mb-5">
          <ul className="mb-4 list-disc pl-5 text-muted">
            <li>Une minute par question. Le temps part quand la question s’affiche et ne s’arrête pas si vous quittez la page.</li>
            <li>100 points par bonne réponse, et jusqu’à 50 points de bonus si vous êtes rapide.</li>
            <li>Vous pouvez souffler entre deux questions.</li>
          </ul>
          <ButtonLink to={`/app/battles/${id}/jouer`}>{b.etat === 'EN_COURS' ? 'Reprendre' : 'Commencer'}</ButtonLink>
        </Card>
      )}

      {b.classement.length > 0 && <Card title={b.terminee ? 'Résultat' : 'Pour le moment'} className="mb-5"><Classement battle={b} /></Card>}

      {b.corrections.length > 0 && (
        <Card title="Corrections">
          <ol className="flex flex-col gap-3">
            {b.corrections.map((c, i) => (
              <li key={i} className="rounded-lg border border-line p-3">
                <p className="font-semibold">{i + 1}. <EnonceQuiz texte={c.enonce} /></p>
                <p className="mt-1">
                  <Chip tone={c.est_correcte ? 'ok' : 'danger'}>{c.est_correcte === null ? 'Sans réponse' : c.est_correcte ? 'Juste' : 'À revoir'}</Chip>{' '}
                  Bonne réponse : <b><EnonceQuiz texte={c.bonne_reponse} /></b>
                </p>
                {c.explication && <p className="mt-1 text-muted"><EnonceQuiz texte={c.explication} /></p>}
              </li>
            ))}
          </ol>
        </Card>
      )}
    </>
  )
}
