import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Textarea } from '@/shared/ui/Field'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { TexteCours, TexteMath } from '@/shared/components/TexteMath'
import { ApiError, toDecision } from '@/shared/api/client'
import { dateCourte, STATUT_AFFECTATION_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import type { TravailVue } from '@/shared/api/types'
import { AppreciationsCopie } from '@/features/suivi/Criteres'
import { AFFECTATIONS_KEY, travailApi } from './api'
import { LancerQuiz } from './LancerQuiz'
import { noteSur20 } from './note'
import { adressesPages } from './pages'
import { PagesPhoto } from './PagesPhoto'
import { PhotosCopie } from './PhotosCopie'

/** Travail donné par un enseignant : lire le cours, rendre l'exercice, faire le quiz. */
export function TravailPage() {
  const { id = '' } = useParams()
  const { data, error, isLoading } = useQuery({ queryKey: [...AFFECTATIONS_KEY, id], queryFn: () => travailApi.ouvrir(id), enabled: !!id, retry: false })
  const refus = toDecision(error)

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (refus) return <AccessDenied decision={refus} />
  if (!data) return <Notice tone="warn">Ce travail est introuvable. Votre enseignant l’a peut-être retiré.</Notice>

  return (
    <div className="max-w-[820px]">
      <Link to="/app/progression" className="text-sm">← Travail donné</Link>
      <h1 className="mb-2 mt-1 text-[32px] font-extrabold">{data.titre}</h1>
      <p className="flex flex-wrap items-center gap-2">
        <Chip>{data.type_ressource ? TYPE_RESSOURCE_LABELS[data.type_ressource] : 'Parcours'}</Chip>
        <Chip tone={data.statut === 'FAIT' ? 'ok' : data.statut === 'EN_RETARD' ? 'danger' : 'plain'}>{STATUT_AFFECTATION_LABELS[data.statut]}</Chip>
        <span className="text-sm text-muted">
          {data.enseignant} · {data.groupe}
          {data.date_echeance ? ` · à faire pour le ${dateCourte(data.date_echeance)}` : ''}
        </span>
      </p>
      {data.consigne && <div className="mt-4"><Notice><b>Consigne :</b> {data.consigne}</Notice></div>}

      <div className="mt-5 flex flex-col gap-5">
        {data.texte && <Card title={data.type_ressource === 'COURS' ? undefined : 'Énoncé'}>{data.type_ressource === 'COURS' ? <TexteCours texte={data.texte} /> : <TexteMath texte={data.texte} />}</Card>}
        {data.type_ressource === 'EXERCICE' && <Exercice key={data.id_affectation} travail={data} />}
        {data.type_ressource === 'QUIZ' && data.id_ressource && <LancerQuiz idRessource={data.id_ressource} />}
        {data.id_parcours && <Parcours id={data.id_parcours} />}
      </div>
    </div>
  )
}

function Exercice({ travail }: { travail: TravailVue }) {
  const { copie } = travail
  const qc = useQueryClient()
  const [texte, setTexte] = useState(copie?.texte ?? '')
  const [erreur, setErreur] = useState<string>()
  const rendre = useMutation({
    mutationFn: () => travailApi.rendre(travail.id_affectation, texte.trim()),
    onSuccess: async (t) => {
      qc.setQueryData([...AFFECTATIONS_KEY, travail.id_affectation], t)
      await qc.invalidateQueries({ queryKey: AFFECTATIONS_KEY, exact: true })
    },
    onError: (e) => {
      setErreur(e instanceof Error ? e.message : "L'envoi a échoué.")
      // Corrigée entre-temps : on affiche la correction.
      if (e instanceof ApiError && e.status === 409) void qc.invalidateQueries({ queryKey: [...AFFECTATIONS_KEY, travail.id_affectation] })
    },
  })

  if (copie?.date_correction) {
    return (
      <>
        <Card title="Correction de votre enseignant">
          {copie.note !== null && <p className="text-[28px] font-extrabold">{noteSur20(copie.note)}</p>}
          {copie.commentaire && <p className="mt-1"><TexteMath texte={copie.commentaire} /></p>}
          <AppreciationsCopie copie={copie} />
        </Card>
        <Card title="Votre copie">
          {copie.texte && <p className="mb-3"><TexteMath texte={copie.texte} /></p>}
          <PhotosCopie adresses={adressesPages(travail)} />
        </Card>
        {travail.corrige && <Card title="Corrigé"><TexteMath texte={travail.corrige} /></Card>}
      </>
    )
  }

  function envoyer() {
    setErreur(undefined)
    if (!texte.trim() && !travail.pages.length) return setErreur('Écrivez votre réponse ou ajoutez une photo de votre copie.')
    rendre.mutate()
  }

  return (
    <>
      {travail.indication && (
        <details className="rounded-2xl border border-line bg-surface p-5">
          <summary className="cursor-pointer font-bold">Besoin d’une indication ?</summary>
          <p className="mt-2"><TexteMath texte={travail.indication} /></p>
        </details>
      )}
      <Card title="Votre copie">
        {copie && (
          <div className="mb-3">
            <Notice tone="ok">
              Copie rendue le {dateCourte(copie.date_rendu)}{copie.en_retard ? ', en retard' : ''}. Vous pouvez la modifier tant qu’elle n’est pas corrigée.
            </Notice>
          </div>
        )}
        <PagesPhoto travail={travail} />
        <Field label={travail.pages.length ? 'Texte (facultatif)' : 'Votre réponse'} htmlFor="copie-texte" hint="Détaillez votre raisonnement. Pour une formule, mettez-la entre deux dollars : $\frac{1}{2}$ ou $x^2$.">
          <Textarea id="copie-texte" rows={10} maxLength={20000} value={texte} onChange={(e) => setTexte(e.target.value)} />
        </Field>
        {texte.includes('$') && (
          <div className="mt-3 rounded-lg bg-tint px-4 py-3">
            <p className="mb-1 text-sm font-bold">Aperçu</p>
            <TexteMath texte={texte} />
          </div>
        )}
        {erreur && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur}</p>}
        <Button className="mt-3" disabled={rendre.isPending || texte.trim() === copie?.texte} onClick={envoyer}>
          {copie ? 'Rendre la copie modifiée' : 'Rendre ma copie'}
        </Button>
      </Card>
    </>
  )
}

function Parcours({ id }: { id: string }) {
  const { data } = useQuery({ queryKey: ['parcours', id], queryFn: () => travailApi.parcours(id) })
  if (!data) return null
  return (
    <Card title="Étapes du parcours">
      {data.description && <p className="mb-3 text-muted">{data.description}</p>}
      <ol className="flex flex-col gap-2">
        {data.etapes.map((e) => (
          <li key={e.ordre} className="flex flex-wrap items-center gap-2">
            <span className="flex-1">{e.ordre}. <Link to={`/app/ressources/${e.id_ressource}`}>{e.titre}</Link></span>
            <Chip tone="plain">{TYPE_RESSOURCE_LABELS[e.type_ressource]}</Chip>
            {e.statut && <Chip tone={e.statut === 'FAIT' ? 'ok' : 'plain'}>{STATUT_AFFECTATION_LABELS[e.statut]}</Chip>}
          </li>
        ))}
      </ol>
    </Card>
  )
}
