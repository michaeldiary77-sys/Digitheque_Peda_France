import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { CheckboxCard, Field, Select } from '@/shared/ui/Field'
import { dateHeure } from '@/shared/lib/libelles'
import { battleApi } from '@/features/battle/api'
import { Classement } from '@/features/battle/Classement'
import { messageErreur } from './messages'

export interface QuizChoisi { id: string; titre: string }

/** Battles d'une classe : en lancer une sur un quiz, la suivre, la terminer (BT-03). */
export function BattlesCard({ idGroupe, mesQuiz, catalogue }: { idGroupe: string; mesQuiz: QuizChoisi[]; catalogue: QuizChoisi[] }) {
  const qc = useQueryClient()
  const cle = ['groupes', idGroupe, 'battles']
  const [quiz, setQuiz] = useState('')
  const [jours, setJours] = useState(7)
  const [equipes, setEquipes] = useState(false)
  const { data: battles } = useQuery({ queryKey: cle, queryFn: () => battleApi.deClasse(idGroupe) })
  const actualiser = () => qc.invalidateQueries({ queryKey: cle })
  const lancer = useMutation({
    mutationFn: () => battleApi.lancerEnClasse(idGroupe, { id_ressource: quiz, equipes, jours }),
    onSuccess: async () => {
      await actualiser()
      setQuiz('')
    },
  })
  const cloturer = useMutation({ mutationFn: (id: string) => battleApi.cloturer(idGroupe, id), onSuccess: actualiser })
  const options = (liste: QuizChoisi[]) => liste.map((q) => <option key={q.id} value={q.id}>{q.titre}</option>)
  const erreur = lancer.error ?? cloturer.error

  return (
    <Card title="Battles de la classe" className="mt-5">
      {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{messageErreur(erreur, 'L’action a échoué. Réessayez.')}</p>}
      <div className="grid items-start gap-5 lg:grid-cols-[1.3fr_1fr]">
        <div>
          {battles?.length === 0 && <p className="text-muted">Aucune Battle. Choisissez un quiz : chaque élève joue quand il veut, avant la date limite.</p>}
          <ul className="flex flex-col gap-3">
            {battles?.map((b) => (
              <li key={b.id_battle} className="rounded-lg border border-line p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="min-w-[150px] flex-1 font-semibold">{b.titre}</span>
                  {b.format === 'EQUIPES' && <Chip>En équipes</Chip>}
                  {b.terminee ? (
                    <Chip tone="plain">Terminée</Chip>
                  ) : (
                    <Button
                      variant="secondary"
                      size="sm"
                      aria-label={`Terminer la Battle ${b.titre}`}
                      disabled={cloturer.isPending}
                      onClick={() => { if (confirm('Terminer cette Battle ? Les élèves ne pourront plus y jouer.')) cloturer.mutate(b.id_battle) }}
                    >
                      Terminer
                    </Button>
                  )}
                </div>
                <p className="mb-2 text-sm text-muted">
                  {b.questions} questions · {b.joueurs} joueur{b.joueurs > 1 ? 's' : ''}{!b.terminee && ` · jusqu’au ${dateHeure(b.date_limite)}`}
                </p>
                <Classement battle={b} />
              </li>
            ))}
          </ul>
        </div>
        <form
          className="flex flex-col gap-2.5"
          onSubmit={(e) => {
            e.preventDefault()
            lancer.mutate()
          }}
        >
          <Field label="Quiz de la Battle" htmlFor="battle-quiz" hint="3 questions au moins, à choix ou à réponse numérique ; les 10 premières sont jouées.">
            <Select id="battle-quiz" value={quiz} onChange={(e) => setQuiz(e.target.value)}>
              <option value="">Choisir…</option>
              {mesQuiz.length > 0 && <optgroup label="Mes quiz">{options(mesQuiz)}</optgroup>}
              {catalogue.length > 0 && <optgroup label="Catalogue">{options(catalogue)}</optgroup>}
            </Select>
          </Field>
          <Field label="Durée" htmlFor="battle-jours">
            <Select id="battle-jours" value={jours} onChange={(e) => setJours(Number(e.target.value))}>
              {[1, 3, 7, 14].map((n) => <option key={n} value={n}>{n} jour{n > 1 ? 's' : ''}</option>)}
            </Select>
          </Field>
          <CheckboxCard checked={equipes} onChange={(e) => setEquipes(e.target.checked)}>Deux équipes, formées automatiquement ; la moyenne de l’équipe compte</CheckboxCard>
          <Button type="submit" disabled={!quiz || lancer.isPending}>Lancer la Battle</Button>
          <p className="text-sm text-muted">Les élèves participent s’ils le veulent, sous un pseudonyme. Vous seul voyez leur nom.</p>
        </form>
      </div>
    </Card>
  )
}
