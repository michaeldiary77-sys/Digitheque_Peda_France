import { useEffect, useRef, useState } from 'react'
import { Navigate, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { ApiError } from '@/shared/api/client'
import { Button, ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Input } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import { ChoixQcm } from '@/features/quiz/ChoixQcm'
import { messageErreur } from '@/features/encadrement/messages'
import type { RetourBattle } from '@/shared/api/types'
import { BATTLES_KEY, battleApi } from './api'

/** Jeu : une question à la fois. Le temps est mesuré par le serveur ; ici, il est seulement affiché. */
export function JouerPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const [choix, setChoix] = useState<number[]>([])
  const [saisie, setSaisie] = useState('')
  const [manque, setManque] = useState(false)
  const [repondue, setRepondue] = useState<{ question: string; retour: RetourBattle } | null>(null)
  const { data, dataUpdatedAt, error, refetch, isFetching } = useQuery({
    queryKey: ['battle-question', id],
    queryFn: () => battleApi.question(id),
    gcTime: 0,
    staleTime: Infinity,
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
    retry: 1,
  })
  const question = data?.question
  // Attaché à sa question : il disparaît quand la suivante arrive, jamais avant.
  const retour = repondue && repondue.question === question?.id_question ? repondue.retour : null
  const fin = question && !retour ? dataUpdatedAt + data.restant_ms : null

  const envoyer = useMutation({
    mutationFn: (passer: boolean) =>
      battleApi.repondre(id, {
        id_question: question!.id_question,
        ...(!passer && choix.length > 0 ? { choix: choix.map((k) => k + 1) } : {}),
        ...(!passer && saisie.trim() ? { valeur: saisie.trim() } : {}),
      }),
    onSuccess: (r) => {
      setRepondue({ question: question!.id_question, retour: r })
      vider()
    },
    onError: (e, passer) => {
      // Question déjà passée (autre onglet, temps dépassé) : on repart de l'état du serveur.
      if (e instanceof ApiError && e.status === 409) {
        vider()
        void suivante()
      }
      // Réponse illisible au bout du temps : la question est passée.
      else if (!passer && fin !== null && Date.now() >= fin) envoyer.mutate(true)
    },
  })

  function vider() {
    setChoix([])
    setSaisie('')
    setManque(false)
  }

  async function suivante() {
    const { data: suite } = await refetch()
    if (suite?.question === null) await qc.invalidateQueries({ queryKey: BATTLES_KEY })
  }

  const restant = useCompteARebours(fin, () => {
    if (!envoyer.isPending) envoyer.mutate(false)
  })

  async function resultat() {
    await qc.invalidateQueries({ queryKey: BATTLES_KEY })
    navigate(`/app/battles/${id}`, { replace: true })
  }

  if (error && !data)
    return <main className="p-8"><Notice tone="warn">{messageErreur(error, 'Cette Battle est introuvable.')}</Notice><p className="mt-4"><ButtonLink to="/app/battles">Revenir aux Battles</ButtonLink></p></main>
  if (!data) return <p className="p-8 text-muted" role="status">Chargement…</p>
  if (!question && !retour) return <Navigate to={`/app/battles/${id}`} replace />

  const pret = choix.length > 0 || saisie.trim() !== ''
  return (
    <main className="mx-auto max-w-[760px] px-4 py-8">
      <div className="mb-4 flex flex-wrap items-center gap-3">
        <b className="flex-1 text-lg">Question {data.ordre} sur {data.total}</b>
        {!retour && (
          <span role="timer" aria-label="Temps restant" className={`rounded-full px-4 py-1.5 text-xl font-extrabold tabular-nums ${restant <= 10 ? 'bg-danger/10 text-danger-ink' : 'bg-tint text-brand'}`}>
            {restant} s
          </span>
        )}
      </div>

      <Card className="!p-6">
        {retour ? (
          <div aria-live="polite">
            <Chip tone={retour.est_correcte ? 'ok' : 'danger'}>{retour.est_correcte ? 'Juste' : restant <= 0 ? 'Temps écoulé' : 'Raté'}</Chip>
            <p className="mt-3 text-2xl font-extrabold">+{retour.points} points</p>
            <p className="text-muted">Total : {retour.total_points} points. La correction s’affichera à la fin de la Battle.</p>
            {error && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">{messageErreur(error, 'La question suivante n’est pas arrivée. Réessayez.')}</p>}
            <p className="mt-6">
              {retour.fini ? (
                <Button autoFocus onClick={resultat}>Voir le résultat</Button>
              ) : (
                <Button autoFocus disabled={isFetching} onClick={suivante}>Question suivante</Button>
              )}
            </p>
          </div>
        ) : question ? (
          <form
            onSubmit={(e) => {
              e.preventDefault()
              if (pret) envoyer.mutate(false)
              else setManque(true)
            }}
          >
            <fieldset className="m-0 border-0 p-0">
              <legend className="mb-4 p-0 text-[24px] font-extrabold"><EnonceQuiz texte={question.enonce} /></legend>
              {question.type_question === 'QCM' ? (
                <>
                  {question.plusieurs_reponses && <p className="mb-3 text-sm text-muted">Plusieurs réponses possibles</p>}
                  <ChoixQcm question={question} choix={choix} onChange={setChoix} />
                </>
              ) : (
                <Input aria-label="Votre réponse numérique" autoComplete="off" inputMode="text" maxLength={40} value={saisie} onChange={(e) => setSaisie(e.target.value)} placeholder="Votre réponse" />
              )}
            </fieldset>
            {manque && !pret && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">Donnez une réponse, ou passez la question.</p>}
            {envoyer.isError && (
              <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">{messageErreur(envoyer.error, 'La réponse n’est pas partie. Réessayez.')}</p>
            )}
            <div className="mt-6 flex flex-wrap gap-3">
              <Button type="submit" disabled={envoyer.isPending}>Valider</Button>
              <Button variant="ghost" disabled={envoyer.isPending} onClick={() => envoyer.mutate(true)}>Passer</Button>
            </div>
          </form>
        ) : null}
      </Card>
    </main>
  )
}

/** Secondes restantes jusqu'à `fin` ; `auBout` est appelé une seule fois par échéance. */
function useCompteARebours(fin: number | null, auBout: () => void): number {
  const [, battre] = useState(0)
  const action = useRef(auBout)
  action.current = auBout
  const dernier = useRef(0)
  useEffect(() => {
    if (fin === null) return
    const minuterie = setInterval(() => {
      battre((n) => n + 1)
      if (Date.now() >= fin) {
        clearInterval(minuterie)
        action.current()
      }
    }, 250)
    return () => clearInterval(minuterie)
  }, [fin])
  if (fin !== null) dernier.current = Math.max(0, Math.ceil((fin - Date.now()) / 1000))
  return dernier.current
}
