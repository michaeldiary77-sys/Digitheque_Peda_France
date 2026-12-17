import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { TexteCours, TexteMath } from '@/shared/components/TexteMath'
import { toDecision } from '@/shared/api/client'
import { useSession } from '@/features/auth/useSession'
import { ACCES_LABELS, TYPE_RESSOURCE_LABELS } from '@/shared/lib/libelles'
import { LancerQuiz } from '@/features/travail/LancerQuiz'
import { catalogueApi } from './api'

/** Consultation d'une ressource (US-32). Les refus d'accès passent par AccessDenied (US-33, C56). */
export function ResourcePage() {
  const { id = '' } = useParams()
  const { data: user } = useSession()
  const base = useLocation().pathname.startsWith('/app') ? '/app/ressources' : '/ressources'
  const { data, error, isLoading } = useQuery({ queryKey: ['ressource', id, !!user], queryFn: () => catalogueApi.get(id), retry: false })
  const refus = toDecision(error)

  return (
    <div className="max-w-[760px]">
      <p><Link to={base}>&larr; Retour aux ressources</Link></p>
      {isLoading && <p className="mt-4 text-muted" role="status">Chargement…</p>}
      {refus && <div className="mt-4"><AccessDenied decision={refus} /></div>}
      {!refus && error && <p role="alert" className="mt-4 text-danger-ink">Ressource introuvable.</p>}
      {data && (
        <>
          <h1 className="my-3 text-[32px] font-extrabold">{data.titre}</h1>
          <p className="flex flex-wrap gap-2">
            <Chip>{TYPE_RESSOURCE_LABELS[data.type_ressource]}</Chip>
            <Chip tone="plain">{data.niveau.libelle}</Chip>
            <Chip tone="plain">{data.cycle.libelle}</Chip>
            <Chip tone={data.mention === 'GRATUIT' ? 'ok' : 'danger'}>{data.mention === 'GRATUIT' ? 'Gratuit' : 'Abonnés'}</Chip>
            <Chip tone="plain">{ACCES_LABELS[data.acces]}</Chip>
          </p>

          <Card className="mt-5">
            <p className="text-lg leading-relaxed">{data.resume}</p>
            {data.notions.length > 0 && (
              <p className="mt-3 flex flex-wrap gap-1.5">
                {data.notions.map((n) => <Chip key={n.code} tone="plain">{n.libelle}</Chip>)}
              </p>
            )}
          </Card>

          {data.detail && (
            <Card title={'contenu' in data.detail ? undefined : 'Détail'} className="mt-5">
              {'contenu' in data.detail && <TexteCours texte={data.detail.contenu} />}
              {'objectif' in data.detail && (
                <>
                  <p className="font-semibold">{data.detail.objectif}</p>
                  <ol className="mt-2 flex list-decimal flex-col gap-1 pl-5">
                    {data.detail.etapes.map((e, i) => <li key={i}>{e}</li>)}
                  </ol>
                </>
              )}
              {'enonce' in data.detail && (
                <>
                  <p><TexteMath texte={data.detail.enonce} /></p>
                  <p className="mt-2 text-sm text-muted">Difficulté : {data.detail.difficulte}/5</p>
                  {data.detail.indication && (
                    <details className="mt-3">
                      <summary className="cursor-pointer font-bold">Besoin d’une indication ?</summary>
                      <p className="mt-2"><TexteMath texte={data.detail.indication} /></p>
                    </details>
                  )}
                  {data.detail.corrige && (
                    <details className="mt-3">
                      <summary className="cursor-pointer font-bold">Voir le corrigé</summary>
                      <p className="mt-2 rounded-lg bg-tint px-4 py-3"><TexteMath texte={data.detail.corrige} /></p>
                    </details>
                  )}
                  {data.detail.corrige_apres_copie && (
                    <p className="mt-3 text-sm text-muted">Votre enseignant vous a donné cet exercice : le corrigé s’affichera une fois votre copie corrigée.</p>
                  )}
                </>
              )}
              {'nombre_questions' in data.detail && (
                <p className="text-muted">
                  {data.detail.nombre_questions ?? '—'} question{data.detail.nombre_questions === 1 ? '' : 's'}
                  {data.detail.duree_minutes ? ` · ${data.detail.duree_minutes} minutes` : ''}
                </p>
              )}
              {'isbn' in data.detail && (
                <p className="text-muted">
                  {data.detail.nombre_chapitres ?? '—'} chapitres
                  {data.detail.isbn ? ` · ISBN ${data.detail.isbn}` : ''}
                </p>
              )}
            </Card>
          )}

          <p className="mt-4 text-sm text-muted">Licence : {data.licence}{data.source ? ` · Source : ${data.source}` : ''}</p>
          {user?.role === 'APPRENANT' && data.type_ressource === 'QUIZ' && <div className="mt-5"><LancerQuiz idRessource={data.id_ressource} /></div>}
          {user?.role === 'APPRENANT' && (
            <p className="mt-4 flex flex-wrap gap-3">
              <ButtonLink to="/app/assistant" variant="secondary">Poser une question à l'assistant</ButtonLink>
            </p>
          )}
        </>
      )}
    </div>
  )
}
