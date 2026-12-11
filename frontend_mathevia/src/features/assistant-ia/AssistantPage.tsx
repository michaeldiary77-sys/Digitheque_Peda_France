import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Input, Select } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import type { DecisionAcces } from '@/shared/api/types'
import { useCurrentAttempt } from '@/features/quiz/api'
import { assistantApi, QUOTA_KEY, useQuota } from './api'

type Message = { role: 'u'; text: string } | { role: 'a'; id: string; text: string; sources: string[] }
const MOTIFS = ['Réponse inexacte', 'Source absente ou erronée', 'Réponse incomplète', 'Autre']

/** Assistant IA : sources toujours citées (C15, C16), quota (C18), bloqué en évaluation (C60, C62), signalement avec motif (C13). */
export function AssistantPage() {
  const qc = useQueryClient()
  const { data: quota } = useQuota()
  const { data: attempt } = useCurrentAttempt()
  const [messages, setMessages] = useState<Message[]>([])
  const [question, setQuestion] = useState('')
  const [refus, setRefus] = useState<DecisionAcces | null>(null)
  const [reporting, setReporting] = useState<string | null>(null)
  const [motif, setMotif] = useState('')
  const [reported, setReported] = useState<string[]>([])

  const ask = useMutation({
    mutationFn: assistantApi.ask,
    onSuccess: (r) => {
      setMessages((m) => [...m, { role: 'a', id: r.id, text: r.reponse, sources: r.sources }])
      void qc.invalidateQueries({ queryKey: QUOTA_KEY })
    },
    onError: (e) => setRefus(toDecision(e) ?? { autorise: false, message: "L'assistant est momentanément indisponible. Réessayez." }),
  })
  const report = useMutation({
    mutationFn: ({ id, m }: { id: string; m: string }) => assistantApi.report(id, m),
    onSuccess: (_d, v) => { setReported((r) => [...r, v.id]); setReporting(null); setMotif('') },
  })

  const enEvaluation = attempt?.mode === 'EVALUATION'
  const quotaEpuise = quota?.restant === 0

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
        {quota && <Chip tone="danger">{quota.restant} question{quota.restant > 1 ? 's' : ''} restante{quota.restant > 1 ? 's' : ''}</Chip>}
      </div>
      {enEvaluation ? (
        <div className="mt-5"><AccessDenied decision={{ autorise: false, motifRefus: 'EVALUATION_EN_COURS', message: "L'assistant est désactivé pendant une évaluation. Terminez ou quittez l'évaluation pour l'utiliser." }} /></div>
      ) : (
        <Card className="mt-5 flex flex-col gap-4 !p-6">
          <div className="flex flex-col gap-3.5" aria-live="polite">
            {messages.length === 0 && <p className="text-muted">Posez une question de mathématiques. Essayez « Pourquoi on soustrait 3 dans 2x + 3 = 11 ? » ou « théorème de Pythagore ».</p>}
            {messages.map((m, i) =>
              m.role === 'u' ? (
                <p key={i} className="ml-auto max-w-[640px] rounded-2xl rounded-br bg-brand px-[18px] py-3.5 text-[17px] text-brand-ink">{m.text}</p>
              ) : (
                <div key={m.id} className="max-w-[640px] rounded-2xl rounded-bl bg-tint px-[18px] py-3.5">
                  <p className="text-[17px]">{m.text}</p>
                  {m.sources.length > 0 ? (
                    <>
                      <p className="mb-1.5 mt-3 text-[13px] font-bold text-muted">Sources citées</p>
                      <p className="flex flex-wrap gap-2">{m.sources.map((s) => <Chip key={s} tone="plain">{s}</Chip>)}</p>
                    </>
                  ) : (
                    <p className="mt-2 text-sm text-muted">Aucune source trouvée.</p>
                  )}
                  <div className="mt-3 text-sm">
                    {reported.includes(m.id) ? (
                      <Notice tone="ok">Merci, votre signalement est envoyé.</Notice>
                    ) : reporting === m.id ? (
                      <form className="flex flex-wrap items-center gap-2" onSubmit={(e) => { e.preventDefault(); if (motif) report.mutate({ id: m.id, m: motif }) }}>
                        <label htmlFor="motif" className="sr-only">Motif du signalement</label>
                        <Select id="motif" value={motif} onChange={(e) => setMotif(e.target.value)} className="!w-auto">
                          <option value="">Motif (obligatoire)</option>
                          {MOTIFS.map((x) => <option key={x}>{x}</option>)}
                        </Select>
                        <Button type="submit" size="sm" disabled={!motif || report.isPending}>Envoyer</Button>
                        <Button variant="ghost" size="sm" onClick={() => setReporting(null)}>Annuler</Button>
                      </form>
                    ) : (
                      <Button variant="ghost" size="sm" onClick={() => setReporting(m.id)}>Signaler cette réponse</Button>
                    )}
                  </div>
                </div>
              ),
            )}
            {refus && <AccessDenied decision={refus} />}
          </div>
          {quotaEpuise ? (
            <AccessDenied decision={{ autorise: false, motifRefus: 'QUOTA_ATTEINT', message: "Vous avez utilisé toutes vos questions pour aujourd'hui." }} />
          ) : (
            <form onSubmit={envoyer} className="flex flex-wrap gap-3">
              <label htmlFor="question" className="sr-only">Votre question</label>
              <div className="min-w-[200px] flex-1"><Input id="question" value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Posez votre question de mathématiques" /></div>
              <Button type="submit" disabled={ask.isPending}>Envoyer</Button>
            </form>
          )}
        </Card>
      )}
    </>
  )
}
