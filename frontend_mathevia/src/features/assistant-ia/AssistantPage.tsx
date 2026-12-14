import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Input } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import type { DecisionAcces, ReponseAssistant } from '@/shared/api/types'
import { useCurrentAttempt } from '@/features/quiz/api'
import { assistantApi, useAssistantStatut } from './api'

type Message =
  | { role: 'u'; text: string }
  | { role: 'a'; text: string; sources: ReponseAssistant['sources']; absent: boolean }

/**
 * Assistant IA (ADR-11). L'IA peut être désactivée : on affiche alors le message du serveur.
 * Les sources sont toujours citées (C15, C16) ; l'assistant est bloqué en évaluation (C60, C62).
 */
export function AssistantPage() {
  const { data: statut, isLoading: chargementStatut } = useAssistantStatut()
  const { data: attempt } = useCurrentAttempt()
  const [messages, setMessages] = useState<Message[]>([])
  const [question, setQuestion] = useState('')
  const [refus, setRefus] = useState<DecisionAcces | null>(null)

  const ask = useMutation({
    mutationFn: (q: string) => assistantApi.ask(q),
    onSuccess: (r) => setMessages((m) => [...m, { role: 'a', text: r.reponse, sources: r.sources, absent: r.statut === 'INFORMATION_ABSENTE' }]),
    onError: (e) =>
      setRefus(toDecision(e) ?? { autorise: false, message: e instanceof Error ? e.message : "L'assistant est momentanément indisponible. Réessayez." }),
  })

  const enEvaluation = attempt?.mode === 'EVALUATION' && attempt.statut === 'EN_COURS'

  function envoyer(e: React.FormEvent) {
    e.preventDefault()
    const q = question.trim()
    if (!q) return
    setRefus(null)
    setMessages((m) => [...m, { role: 'u', text: q }])
    setQuestion('')
    ask.mutate(q)
  }

  return (
    <>
      <div className="flex flex-wrap items-center gap-3.5">
        <h1 className="flex-1 text-[32px] font-extrabold">Assistant IA</h1>
        {statut && <Chip tone={statut.actif ? 'ok' : 'plain'}>{statut.actif ? 'Disponible' : 'Indisponible'}</Chip>}
        {statut && <Chip>{statut.quota_journalier} question{statut.quota_journalier > 1 ? 's' : ''} par jour</Chip>}
      </div>

      {enEvaluation ? (
        <div className="mt-5">
          <AccessDenied
            decision={{
              autorise: false,
              motifRefus: 'EVALUATION_EN_COURS',
              message: "L'assistant est désactivé pendant une évaluation. Terminez ou quittez l'évaluation pour l'utiliser.",
            }}
          />
        </div>
      ) : (
        <Card className="mt-5 flex flex-col gap-4 !p-6">
          {chargementStatut && <p className="text-muted" role="status">Chargement…</p>}
          {!chargementStatut && statut && !statut.actif && (
            <Notice tone="warn">
              <b>Assistant indisponible.</b> {statut.message}
            </Notice>
          )}

          <div className="flex flex-col gap-3.5" aria-live="polite">
            {messages.length === 0 && (
              <p className="text-muted">
                Posez une question de mathématiques. Essayez « Pourquoi on soustrait 3 dans 2x + 3 = 11 ? » ou
                « théorème de Pythagore ».
              </p>
            )}
            {messages.map((m, i) =>
              m.role === 'u' ? (
                <p key={i} className="ml-auto max-w-[640px] rounded-2xl rounded-br bg-brand px-[18px] py-3.5 text-[17px] text-brand-ink">
                  {m.text}
                </p>
              ) : (
                <div key={i} className="max-w-[640px] rounded-2xl rounded-bl bg-tint px-[18px] py-3.5">
                  <p className="text-[17px] whitespace-pre-line">{m.text}</p>
                  {m.sources.length > 0 ? (
                    <>
                      <p className="mb-1.5 mt-3 text-[13px] font-bold text-muted">Sources citées</p>
                      <ul className="flex flex-col gap-2">
                        {m.sources.map((s, j) => (
                          <li key={`${s.titre}-${j}`} className="rounded-lg bg-surface/70 px-3 py-2 text-sm">
                            <b>{s.titre}</b>
                            <span className="mt-0.5 block text-muted">{s.extrait}</span>
                          </li>
                        ))}
                      </ul>
                    </>
                  ) : (
                    <p className="mt-2 text-sm text-muted">Aucune source trouvée.</p>
                  )}
                  {m.absent && <p className="mt-2 text-sm font-semibold text-muted">L'information n'a pas été trouvée dans les ressources.</p>}
                </div>
              ),
            )}
            {ask.isPending && <p className="text-sm text-muted" role="status">L'assistant rédige sa réponse…</p>}
            {refus && <AccessDenied decision={refus} />}
          </div>

          <form onSubmit={envoyer} className="flex flex-wrap gap-3">
            <label htmlFor="question" className="sr-only">Votre question</label>
            <div className="min-w-[200px] flex-1">
              <Input
                id="question"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Posez votre question de mathématiques"
                disabled={!statut?.actif}
              />
            </div>
            <Button type="submit" disabled={ask.isPending || !statut?.actif}>Envoyer</Button>
          </form>
        </Card>
      )}
    </>
  )
}
