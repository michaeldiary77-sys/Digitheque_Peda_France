import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Textarea } from '@/shared/ui/Field'
import { dateHeure, STATUT_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { conceptionApi, CONCEPTION_KEY } from './api'

const cle = (id: string) => ['conception', 'ressource', id] as const

/** Détail d'un brouillon : versions, compilation, soumission. */
export function AtelierDetailPage() {
  const { id = '' } = useParams()
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({ queryKey: cle(id), queryFn: () => conceptionApi.ressource(id), enabled: !!id })
  const [numero, setNumero] = useState<number | null>(null)
  const [contenu, setContenu] = useState('')
  const [commentaire, setCommentaire] = useState('')

  useEffect(() => {
    if (data && numero === null) {
      const dernier = data.versions[data.versions.length - 1]?.numero ?? 1
      setNumero(dernier)
    }
  }, [data, numero])
  const { data: version } = useQuery({
    queryKey: [...cle(id), 'version', numero],
    queryFn: () => conceptionApi.version(id, numero!),
    enabled: !!id && numero !== null,
  })
  useEffect(() => {
    if (version) setContenu(version.contenu_latex)
  }, [version])

  const invalider = async () => {
    await qc.invalidateQueries({ queryKey: cle(id) })
    await qc.invalidateQueries({ queryKey: CONCEPTION_KEY })
  }
  const enregistrer = useMutation({
    mutationFn: () => conceptionApi.nouvelleVersion(id, contenu, commentaire),
    onSuccess: async (v) => { setNumero(v.numero); setCommentaire(''); await invalider() },
  })
  const compiler = useMutation({
    mutationFn: () => conceptionApi.compiler(id, numero!),
    onSuccess: invalider,
  })
  const soumettre = useMutation({ mutationFn: () => conceptionApi.soumettre(id), onSuccess: invalider })

  const derniereCompilation = version?.derniere_compilation ?? data?.versions.find((v) => v.numero === numero)?.derniere_compilation ?? null

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (!data) return <Notice tone="warn">Ce contenu est introuvable.</Notice>

  return (
    <>
      <Link to="/app/atelier" className="text-sm">← Atelier</Link>
      <div className="mb-4 mt-1 flex flex-wrap items-center gap-2">
        <h1 className="flex-1 text-[32px] font-extrabold">{data.titre}</h1>
        <Chip tone={data.statut === 'PUBLIE' ? 'ok' : data.statut === 'REFUSE' ? 'danger' : 'brand'}>{STATUT_RESSOURCE_LABELS[data.statut]}</Chip>
      </div>

      <div className="grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <Card title="Source LaTeX">
          <div className="mb-3 flex flex-wrap items-center gap-2">
            <label htmlFor="version-select" className="text-sm font-bold">Version</label>
            <select
              id="version-select"
              className="rounded-[10px] border-[1.5px] border-[#8FA3CC] bg-surface px-3 py-2"
              value={numero ?? ''}
              onChange={(e) => setNumero(Number(e.target.value))}
            >
              {data.versions.map((v) => <option key={v.numero} value={v.numero}>Version {v.numero}</option>)}
            </select>
            <Button size="sm" variant="secondary" disabled={compiler.isPending || numero === null} onClick={() => compiler.mutate()}>Compiler</Button>
            {derniereCompilation?.url_pdf && derniereCompilation.statut === 'COMPILE' && (
              <Button size="sm" variant="secondary" onClick={() => conceptionApi.pdf(derniereCompilation.id_compilation)}>Télécharger le PDF</Button>
            )}
          </div>
          <Textarea aria-label="Contenu LaTeX" rows={16} value={contenu} onChange={(e) => setContenu(e.target.value)} className="font-mono" />
          <div className="mt-3 flex flex-col gap-2">
            <Field label="Commentaire de version (facultatif)" htmlFor="version-commentaire">
              <Textarea id="version-commentaire" rows={2} value={commentaire} onChange={(e) => setCommentaire(e.target.value)} />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" disabled={enregistrer.isPending} onClick={() => enregistrer.mutate()}>Enregistrer une nouvelle version</Button>
              <Button size="sm" variant="secondary" disabled={soumettre.isPending || data.statut === 'EN_ATTENTE_RELECTURE'} onClick={() => soumettre.mutate()}>
                Soumettre à la relecture
              </Button>
            </div>
          </div>
        </Card>

        <div className="flex flex-col gap-5">
          <Card title="Compilation">
            {derniereCompilation ? (
              <>
                <p className="flex flex-wrap items-center gap-2">
                  <Chip tone={derniereCompilation.statut === 'COMPILE' ? 'ok' : 'danger'}>{derniereCompilation.statut === 'COMPILE' ? 'Réussie' : 'Erreurs'}</Chip>
                  <span className="text-sm text-muted">{dateHeure(derniereCompilation.date_compilation)} · {derniereCompilation.duree_ms} ms</span>
                </p>
                {derniereCompilation.erreurs.length > 0 && (
                  <ul className="mt-2 flex flex-col gap-1 text-sm text-danger-ink">
                    {derniereCompilation.erreurs.map((e, i) => <li key={i}>{e}</li>)}
                  </ul>
                )}
                {!derniereCompilation.erreurs.length && <p className="mt-2 text-muted">Aucune erreur signalée.</p>}
              </>
            ) : <p className="text-muted">Cette version n’a pas encore été compilée.</p>}
          </Card>

          <Card title="Informations">
            <p className="text-sm"><b>Type :</b> {data.type_ressource === 'LIVRE' ? 'Livre' : 'Fiche méthode'}</p>
            <p className="text-sm"><b>Niveau :</b> {data.niveau.libelle}</p>
            <p className="text-sm"><b>Notions :</b> {data.notions.map((n) => n.libelle).join(', ') || '—'}</p>
            <p className="text-sm"><b>Accès :</b> {data.acces}</p>
            <p className="mt-2 text-sm text-muted">{data.resume}</p>
          </Card>

          <Card title="Relectures">
            {data.relectures.length ? (
              <ul className="flex flex-col gap-2 text-sm">
                {data.relectures.map((r, i) => (
                  <li key={i} className="rounded-lg border border-line p-2.5">
                    <span className="font-semibold">{r.numero_version ? `Version ${r.numero_version}` : 'Quiz'}</span>
                    <span className="ml-2 text-muted">
                      {r.decision === 'VALIDE' ? 'Validé' : r.decision === 'REFUSE' ? 'Refusé' : 'En attente'}
                    </span>
                    {r.motif && <p className="mt-1 text-muted">{r.motif}</p>}
                  </li>
                ))}
              </ul>
            ) : <p className="text-muted">Aucune relecture pour le moment.</p>}
          </Card>
        </div>
      </div>
    </>
  )
}
