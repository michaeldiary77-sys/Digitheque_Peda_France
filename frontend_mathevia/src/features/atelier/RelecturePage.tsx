import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Textarea } from '@/shared/ui/Field'
import { dateCourte, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { EnonceQuiz } from '@/shared/components/TexteMath'
import { conceptionApi, RELECTURE_KEY, useRessourcesARelire } from './api'

/** Relecture : valider ou refuser un contenu soumis (C29, C31). */
export function RelecturePage() {
  const { data, isLoading } = useRessourcesARelire()
  const qc = useQueryClient()
  const [selection, setSelection] = useState<string | null>(null)
  const [motif, setMotif] = useState('')
  const [erreur, setErreur] = useState<string>()
  const { data: detail } = useQuery({
    queryKey: ['relecture', 'ressource', selection],
    queryFn: () => conceptionApi.aRelireDetail(selection!),
    enabled: !!selection,
  })

  const decider = useMutation({
    mutationFn: (decision: 'VALIDE' | 'REFUSE') => conceptionApi.decider(selection!, decision, decision === 'REFUSE' ? motif : null),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: RELECTURE_KEY })
      await qc.invalidateQueries({ queryKey: ['relecture', 'ressource', selection] })
      setMotif('')
      setSelection(null)
    },
  })

  async function refuser() {
    setErreur(undefined)
    if (motif.trim().length < 10) return setErreur('Un refus doit être motivé (10 caractères au moins).')
    try {
      await decider.mutateAsync('REFUSE')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La décision a échoué.')
    }
  }

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Contenus à relire</h1>
      <p className="mb-4 text-muted">Vérifiez l’alignement au référentiel, la correction et les droits avant de valider.</p>

      <div className="grid gap-5 lg:grid-cols-[1fr_1.4fr]">
        <Card title="File de relecture">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {data?.length === 0 && <p className="text-muted">Aucun contenu en attente.</p>}
          <ul className="flex flex-col gap-2.5">
            {data?.map((r) => (
              <li key={r.id_ressource}>
                <button
                  type="button"
                  onClick={() => { setSelection(r.id_ressource); setErreur(undefined) }}
                  className={`w-full rounded-lg border p-3 text-left ${selection === r.id_ressource ? 'border-brand bg-tint' : 'border-line bg-surface'}`}
                >
                  <p className="flex flex-wrap items-center gap-2">
                    <span className="flex-1 font-semibold">{r.titre}</span>
                    {r.dans_mes_niveaux && <Chip tone="ok">Mon niveau</Chip>}
                  </p>
                  <p className="text-sm text-muted">
                    {TYPE_RESSOURCE_LABELS[r.type_ressource]} · {r.niveau.libelle} · soumis le {dateCourte(r.date_soumission)}
                    {r.numero_version ? ` · version ${r.numero_version}` : ''}
                  </p>
                </button>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Contenu sélectionné">
          {!selection && <p className="text-muted">Sélectionnez un contenu à relire.</p>}
          {detail && (
            <>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="flex-1 text-xl font-bold">{detail.titre}</h2>
                <Chip tone="plain">{TYPE_RESSOURCE_LABELS[detail.type_ressource]}</Chip>
              </div>
              <p className="mt-1 text-sm text-muted">{detail.niveau.libelle} · notions : {detail.notions.map((n) => n.libelle).join(', ')}</p>
              <p className="mt-2">{detail.resume}</p>
              <dl className="mt-3 grid grid-cols-2 gap-2 text-sm">
                <div><dt className="font-bold">Accès</dt><dd>{detail.acces}</dd></div>
                <div><dt className="font-bold">Licence</dt><dd>{detail.licence}</dd></div>
                <div><dt className="font-bold">Source</dt><dd>{detail.source ?? '—'}</dd></div>
              </dl>

              {detail.contenu_latex && (
                <div className="mt-3">
                  <p className="mb-1 font-bold">Source LaTeX</p>
                  <pre className="max-h-72 overflow-auto rounded-lg bg-paper p-3 text-xs">{detail.contenu_latex}</pre>
                </div>
              )}

              {detail.questions?.length ? (
                <div className="mt-3">
                  <p className="mb-1 font-bold">Questions</p>
                  <ol className="flex flex-col gap-2 text-sm">
                    {detail.questions.map((q) => (
                      <li key={q.id_question} className="rounded-lg border border-line p-2.5">
                        <p className="font-semibold">{q.ordre}. <EnonceQuiz texte={q.enonce} /></p>
                        {q.options && <p className="text-muted">{q.options.join(' · ')}</p>}
                        {q.valeur_attendue !== null && <p className="text-muted">Valeur : {q.valeur_attendue} ± {q.tolerance ?? 0}</p>}
                        {q.reponse_modele && <p className="text-muted">Modèle : {q.reponse_modele}</p>}
                        {q.explication && <p className="mt-1 text-muted">Explication : <EnonceQuiz texte={q.explication} /></p>}
                      </li>
                    ))}
                  </ol>
                </div>
              ) : null}

              <div className="mt-4 flex flex-wrap gap-2">
                {detail.url_pdf && <Button size="sm" variant="secondary" onClick={() => conceptionApi.pdfRelecture(detail.id_ressource)}>Télécharger le PDF</Button>}
              </div>

              <div className="mt-4 border-t border-line pt-4">
                <Field label="Motif (obligatoire pour un refus)" htmlFor="relecture-motif">
                  <Textarea id="relecture-motif" rows={3} value={motif} onChange={(e) => setMotif(e.target.value)} />
                </Field>
                {erreur && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur}</p>}
                <div className="mt-3 flex flex-wrap gap-2">
                  <Button size="sm" disabled={decider.isPending} onClick={() => decider.mutate('VALIDE')}>Valider</Button>
                  <Button size="sm" variant="secondary" disabled={decider.isPending} onClick={refuser}>Refuser</Button>
                </div>
              </div>
            </>
          )}
        </Card>
      </div>
      <Notice>Un refus doit indiquer au concepteur ce qui doit être corrigé (motif de 10 caractères minimum).</Notice>
    </>
  )
}
