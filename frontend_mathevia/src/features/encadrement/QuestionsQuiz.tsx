import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select, Textarea } from '@/shared/ui/Field'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import type { ContenuDetail, QuestionConception } from '@/shared/api/types'
import { encadrementApi, type QuestionPayload } from './api'
import { messageErreur } from './messages'

type Saisie = { type: 'QCM' | 'NUMERIQUE'; enonce: string; options: { texte: string; bonne: boolean }[]; valeur: string; tolerance: string; explication: string; points: string }

const vide = (): Saisie => ({
  type: 'QCM', enonce: '', options: [{ texte: '', bonne: false }, { texte: '', bonne: false }], valeur: '', tolerance: '', explication: '', points: '1',
})

const decimal = (v: string | number | null) => (v === null ? '' : String(Number(v)).replace('.', ','))

const depuis = (q: QuestionConception): Saisie => ({
  type: q.type_question === 'NUMERIQUE' ? 'NUMERIQUE' : 'QCM',
  enonce: q.enonce,
  options: q.options?.map((texte, i) => ({ texte, bonne: !!q.bonnes_reponses?.includes(i + 1) })) ?? vide().options,
  valeur: decimal(q.valeur_attendue),
  tolerance: Number(q.tolerance) ? decimal(q.tolerance) : '',
  explication: q.explication ?? '',
  points: decimal(q.points),
})

const nombre = (v: string) => v.trim().replace(',', '.')
const estNombre = (v: string) => nombre(v) !== '' && Number.isFinite(Number(nombre(v)))

/** Vérifie la saisie ; rend la question à envoyer ou le message à afficher. */
function preparer(s: Saisie): QuestionPayload | string {
  if (!s.enonce.trim()) return 'Écrivez la question.'
  if (!estNombre(s.points) || Number(nombre(s.points)) <= 0) return 'Indiquez le nombre de points.'
  const options = s.options.filter((o) => o.texte.trim())
  if (s.type === 'QCM') {
    if (options.length < 2) return 'Proposez au moins deux réponses.'
    if (!options.some((o) => o.bonne)) return 'Cochez la bonne réponse.'
  } else if (!estNombre(s.valeur)) return 'Indiquez la valeur attendue (un nombre).'
  else if (s.tolerance.trim() && !estNombre(s.tolerance)) return 'La marge acceptée est un nombre.'
  const qcm = s.type === 'QCM'
  return {
    type_question: s.type,
    enonce: s.enonce.trim(),
    options: qcm ? options.map((o) => o.texte.trim()) : null,
    bonnes_reponses: qcm ? options.flatMap((o, i) => (o.bonne ? [i + 1] : [])) : null,
    valeur_attendue: qcm ? null : nombre(s.valeur),
    tolerance: qcm ? null : nombre(s.tolerance) || '0',
    explication: s.explication.trim() || null,
    points: nombre(s.points),
  }
}

/** Questions d'un quiz de classe : elles ne changent plus une fois le quiz donné. */
export function QuestionsQuiz({ contenu, onChange }: { contenu: ContenuDetail; onChange: (c: ContenuDetail) => Promise<void> }) {
  const id = contenu.id_ressource
  const modifiables = contenu.questions_modifiables
  const [enEdition, setEnEdition] = useState<string | null>(null)
  const [saisie, setSaisie] = useState<Saisie>(vide)
  const [erreur, setErreur] = useState<string>()
  const change = (champs: Partial<Saisie>) => setSaisie((s) => ({ ...s, ...champs }))

  const action = useMutation({
    mutationFn: (executer: () => Promise<ContenuDetail>) => executer(),
    onSuccess: onChange,
    onError: (e) => setErreur(messageErreur(e, "L'enregistrement a échoué.")),
  })

  function fermer() {
    setEnEdition(null)
    setSaisie(vide())
    setErreur(undefined)
  }

  function enregistrer() {
    setErreur(undefined)
    const payload = preparer(saisie)
    if (typeof payload === 'string') return setErreur(payload)
    action.mutate(
      () => (enEdition ? encadrementApi.modifierQuestion(id, enEdition, payload) : encadrementApi.ajouterQuestion(id, payload)),
      { onSuccess: fermer },
    )
  }

  function deplacer(i: number, pas: number) {
    const ordre = contenu.questions.map((q) => q.id_question)
    ;[ordre[i], ordre[i + pas]] = [ordre[i + pas], ordre[i]]
    action.mutate(() => encadrementApi.ordreQuestions(id, ordre))
  }

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[1.3fr_1fr]">
      <Card title="Questions">
        {contenu.questions.length === 0 && <p className="text-muted">Ajoutez au moins une question avant de donner le quiz à une classe.</p>}
        <ol className="flex flex-col gap-2.5">
          {contenu.questions.map((q, i) => (
            <li key={q.id_question} className="rounded-lg border border-line p-3">
              <div className="flex flex-wrap items-start gap-2">
                <b>{q.ordre}.</b>
                <span className="min-w-[160px] flex-1 font-semibold"><EnonceQuiz texte={q.enonce} /></span>
                <Chip tone="plain">{decimal(q.points)} pt</Chip>
              </div>
              {q.options ? (
                <ul className="mt-1 text-sm">
                  {q.options.map((o, k) => {
                    const bonne = q.bonnes_reponses?.includes(k + 1)
                    return <li key={k} className={bonne ? 'font-bold text-ok' : 'text-muted'}>{bonne ? '✓' : '–'} <EnonceQuiz texte={o} />{bonne && <span className="sr-only"> (bonne réponse)</span>}</li>
                  })}
                </ul>
              ) : (
                <p className="mt-1 text-sm">Réponse : <b>{decimal(q.valeur_attendue)}</b>{Number(q.tolerance) ? ` (à ${decimal(q.tolerance)} près)` : ''}</p>
              )}
              {modifiables && (
                <div className="mt-2 flex flex-wrap gap-2">
                  <Button variant="secondary" size="sm" onClick={() => { setErreur(undefined); setEnEdition(q.id_question); setSaisie(depuis(q)) }}>Modifier</Button>
                  <Button variant="secondary" size="sm" aria-label={`Monter la question ${q.ordre}`} disabled={i === 0 || action.isPending} onClick={() => deplacer(i, -1)}>↑</Button>
                  <Button variant="secondary" size="sm" aria-label={`Descendre la question ${q.ordre}`} disabled={i === contenu.questions.length - 1 || action.isPending} onClick={() => deplacer(i, 1)}>↓</Button>
                  <Button
                    variant="secondary"
                    size="sm"
                    disabled={action.isPending}
                    onClick={() => action.mutate(() => encadrementApi.supprimerQuestion(id, q.id_question), { onSuccess: () => { if (enEdition === q.id_question) fermer() } })}
                  >
                    Supprimer
                  </Button>
                </div>
              )}
            </li>
          ))}
        </ol>
      </Card>

      {modifiables ? (
        <Card title={enEdition ? 'Modifier la question' : 'Ajouter une question'}>
          <div className="flex flex-col gap-2.5">
            <Field label="Type de question" htmlFor="q-type">
              <Select id="q-type" value={saisie.type} onChange={(e) => change({ type: e.target.value as Saisie['type'] })}>
                <option value="QCM">Choix de réponses</option>
                <option value="NUMERIQUE">Réponse par un nombre</option>
              </Select>
            </Field>
            <Field label="Question" htmlFor="q-enonce" hint="Formules entre deux dollars : $\frac{1}{2}$">
              <Textarea id="q-enonce" rows={2} value={saisie.enonce} onChange={(e) => change({ enonce: e.target.value })} />
            </Field>
            {saisie.type === 'QCM' ? (
              <fieldset className="m-0 border-0 p-0">
                <legend className="mb-1.5 p-0 text-sm font-bold">Réponses proposées (cochez la ou les bonnes)</legend>
                <div className="flex flex-col gap-2">
                  {saisie.options.map((o, i) => {
                    const modifier = (champs: Partial<typeof o>) => change({ options: saisie.options.map((x, k) => (k === i ? { ...x, ...champs } : x)) })
                    return (
                      <div key={i} className="flex items-center gap-2">
                        <input type="checkbox" className="h-5 w-5 flex-none accent-brand" aria-label={`La réponse ${i + 1} est bonne`} checked={o.bonne} onChange={(e) => modifier({ bonne: e.target.checked })} />
                        <Input aria-label={`Réponse ${i + 1}`} value={o.texte} onChange={(e) => modifier({ texte: e.target.value })} />
                      </div>
                    )
                  })}
                </div>
                {saisie.options.length < 6 && (
                  <Button variant="ghost" size="sm" onClick={() => change({ options: [...saisie.options, { texte: '', bonne: false }] })}>+ Ajouter une réponse</Button>
                )}
              </fieldset>
            ) : (
              <>
                <Field label="Valeur attendue" htmlFor="q-valeur"><Input id="q-valeur" inputMode="decimal" value={saisie.valeur} onChange={(e) => change({ valeur: e.target.value })} placeholder="3,5" /></Field>
                <Field label="Marge acceptée (facultatif)" htmlFor="q-tolerance"><Input id="q-tolerance" inputMode="decimal" value={saisie.tolerance} onChange={(e) => change({ tolerance: e.target.value })} placeholder="0" /></Field>
              </>
            )}
            <Field label="Points" htmlFor="q-points"><Input id="q-points" inputMode="decimal" value={saisie.points} onChange={(e) => change({ points: e.target.value })} /></Field>
            <Field label="Explication montrée après la réponse (facultatif)" htmlFor="q-explication">
              <Textarea id="q-explication" rows={2} value={saisie.explication} onChange={(e) => change({ explication: e.target.value })} />
            </Field>
            {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
            <div className="flex flex-wrap gap-2">
              <Button disabled={action.isPending} onClick={enregistrer}>{enEdition ? 'Enregistrer' : 'Ajouter la question'}</Button>
              {enEdition && <Button variant="secondary" onClick={fermer}>Annuler</Button>}
            </div>
          </div>
        </Card>
      ) : (
        <Notice>
          Ce quiz est donné à une classe, ou des élèves y ont déjà répondu : ses questions ne changent plus, pour que toute la classe réponde au même quiz.
        </Notice>
      )}
    </div>
  )
}
