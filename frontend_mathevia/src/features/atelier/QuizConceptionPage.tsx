import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select, Textarea } from '@/shared/ui/Field'
import { STATUT_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { TypeQuestion } from '@/shared/api/types'
import { conceptionApi, CONCEPTION_KEY } from './api'

const cle = (id: string) => ['conception', 'quiz', id] as const

/** Quiz d'un concepteur : questions, vérification et soumission (Sprint 9). */
export function QuizConceptionPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: cle(id), queryFn: () => conceptionApi.quiz(id), enabled: !!id })
  const [type, setType] = useState<TypeQuestion>('QCM')
  const [enonce, setEnonce] = useState('')
  const [options, setOptions] = useState('')
  const [bonnes, setBonnes] = useState('1')
  const [valeur, setValeur] = useState('')
  const [tolerance, setTolerance] = useState('')
  const [modele, setModele] = useState('')
  const [explication, setExplication] = useState('')
  const [erreur, setErreur] = useState<string>()

  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: cle(id) })
    await qc.invalidateQueries({ queryKey: CONCEPTION_KEY })
  }
  const ajouter = useMutation({
    mutationFn: () =>
      conceptionApi.ajouterQuestion(id, {
        type_question: type,
        enonce: enonce.trim(),
        options: type === 'QCM' ? options.split('\n').map((o) => o.trim()).filter(Boolean) : null,
        bonnes_reponses: type === 'QCM' ? bonnes.split(',').map((n) => Number(n.trim())).filter(Boolean) : null,
        valeur_attendue: type === 'NUMERIQUE' ? valeur.trim() : null,
        tolerance: type === 'NUMERIQUE' ? (tolerance.trim() || '0') : null,
        reponse_modele: type === 'TEXTE_LIBRE' ? modele.trim() : null,
        explication: explication.trim() || null,
      }),
    onSuccess: async () => { setEnonce(''); setOptions(''); setModele(''); setExplication(''); await invalider() },
  })
  const supprimer = useMutation({
    mutationFn: (idQuestion: string) => conceptionApi.supprimerQuestion(id, idQuestion),
    onSuccess: invalider,
  })
  const verifier = useMutation({ mutationFn: () => conceptionApi.verifierQuiz(id), onSuccess: invalider })
  const soumettre = useMutation({ mutationFn: () => conceptionApi.soumettreQuiz(id), onSuccess: invalider })

  async function envoyer() {
    setErreur(undefined)
    if (!enonce.trim()) return setErreur('L’énoncé est obligatoire.')
    if (type === 'QCM' && options.split('\n').filter((o) => o.trim()).length < 2) return setErreur('Un QCM demande au moins deux options.')
    try {
      await ajouter.mutateAsync()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'ajout a échoué.")
    }
  }

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <Notice tone="warn">Ce quiz est introuvable.</Notice>

  return (
    <>
      <Link to="/app/atelier" className="text-sm">← Atelier</Link>
      <div className="mb-4 mt-1 flex flex-wrap items-center gap-2">
        <h1 className="flex-1 text-[32px] font-extrabold">{data.titre}</h1>
        <Chip tone={data.statut === 'PUBLIE' ? 'ok' : data.statut === 'REFUSE' ? 'danger' : 'brand'}>{STATUT_RESSOURCE_LABELS[data.statut]}</Chip>
      </div>
      <p className="mb-4 text-muted">
        {data.niveau.libelle} · {data.questions.length} question{data.questions.length > 1 ? 's' : ''} · {data.points_total} point{Number(data.points_total) > 1 ? 's' : ''}
      </p>

      <div className="grid gap-5 lg:grid-cols-[1.3fr_1fr]">
        <Card title="Questions">
          {data.questions.length === 0 && <p className="text-muted">Aucune question pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {data.questions.map((q) => (
              <li key={q.id_question} className="rounded-lg border border-line p-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="font-bold">{q.ordre}.</span>
                  <span className="flex-1 font-semibold">{q.enonce}</span>
                  <Chip tone="plain">{q.type_question}</Chip>
                  <Chip tone={q.correction_validee ? 'ok' : 'plain'}>{q.correction_validee ? 'Correction validée' : 'À valider'}</Chip>
                  <Button variant="secondary" size="sm" disabled={supprimer.isPending} onClick={() => supprimer.mutate(q.id_question)}>Supprimer</Button>
                </div>
                {q.options && <ol className="mt-1 list-inside list-decimal text-sm text-muted">{q.options.map((o, i) => <li key={i}>{o}{q.bonnes_reponses?.includes(i + 1) ? ' ✓' : ''}</li>)}</ol>}
              </li>
            ))}
          </ul>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" disabled={verifier.isPending} onClick={() => verifier.mutate()}>Vérifier le quiz</Button>
            <Button size="sm" disabled={soumettre.isPending || data.statut === 'EN_ATTENTE_RELECTURE'} onClick={() => soumettre.mutate()}>Soumettre à la relecture</Button>
          </div>
        </Card>

        <Card title="Ajouter une question">
          <div className="flex flex-col gap-2.5">
            <Field label="Type" htmlFor="question-type">
              <Select id="question-type" value={type} onChange={(e) => setType(e.target.value as TypeQuestion)}>
                <option value="QCM">QCM</option>
                <option value="NUMERIQUE">Numérique</option>
                <option value="TEXTE_LIBRE">Texte libre</option>
              </Select>
            </Field>
            <Field label="Énoncé" htmlFor="question-enonce"><Textarea id="question-enonce" rows={2} value={enonce} onChange={(e) => setEnonce(e.target.value)} /></Field>
            {type === 'QCM' && (
              <>
                <Field label="Options (une par ligne)" htmlFor="question-options"><Textarea id="question-options" rows={3} value={options} onChange={(e) => setOptions(e.target.value)} /></Field>
                <Field label="Bonnes réponses (numéros, séparés par virgule)" htmlFor="question-bonnes"><Input id="question-bonnes" value={bonnes} onChange={(e) => setBonnes(e.target.value)} /></Field>
              </>
            )}
            {type === 'NUMERIQUE' && (
              <>
                <Field label="Valeur attendue" htmlFor="question-valeur"><Input id="question-valeur" value={valeur} onChange={(e) => setValeur(e.target.value)} placeholder="3,5" /></Field>
                <Field label="Tolérance" htmlFor="question-tolerance"><Input id="question-tolerance" value={tolerance} onChange={(e) => setTolerance(e.target.value)} placeholder="0" /></Field>
              </>
            )}
            {type === 'TEXTE_LIBRE' && (
              <Field label="Réponse modèle" htmlFor="question-modele"><Textarea id="question-modele" rows={2} value={modele} onChange={(e) => setModele(e.target.value)} /></Field>
            )}
            <Field label="Explication (facultatif)" htmlFor="question-explication"><Textarea id="question-explication" rows={2} value={explication} onChange={(e) => setExplication(e.target.value)} /></Field>
            {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
            <Button disabled={ajouter.isPending} onClick={envoyer}>Ajouter la question</Button>
          </div>
        </Card>
      </div>

      {data.relectures.length > 0 && (
        <Card title="Relectures" className="mt-5">
          <ul className="flex flex-col gap-2 text-sm">
            {data.relectures.map((r, i) => (
              <li key={i}>
                {r.decision === 'VALIDE' ? 'Validé' : r.decision === 'REFUSE' ? 'Refusé' : 'En attente'}
                {r.motif ? ` — ${r.motif}` : ''}
              </li>
            ))}
          </ul>
        </Card>
      )}
    </>
  )
}
