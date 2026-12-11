import { useQuery } from '@tanstack/react-query'
import { Link, useLocation, useParams } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import { useSession } from '@/features/auth/useSession'
import { resourcesApi } from './api'

/** Consultation d'une ressource (US-32). Les refus d'accès passent par AccessDenied (US-33, C56). */
export function ResourcePage() {
  const { id = '' } = useParams()
  const { data: user } = useSession()
  const base = useLocation().pathname.startsWith('/app') ? '/app/ressources' : '/ressources'
  const { data, error, isLoading } = useQuery({ queryKey: ['ressource', id, !!user], queryFn: () => resourcesApi.get(id), retry: false })
  const refus = toDecision(error)

  return (
    <div className="max-w-[720px]">
      <p><Link to={base}>&larr; Retour aux ressources</Link></p>
      {isLoading && <p className="mt-4 text-muted" role="status">Chargement…</p>}
      {refus && <div className="mt-4"><AccessDenied decision={refus} /></div>}
      {!refus && error && <p role="alert" className="mt-4 text-danger-ink">Ressource introuvable.</p>}
      {data && (
        <>
          <h1 className="my-3 text-[32px] font-extrabold">{data.titre}</h1>
          <p className="flex gap-2"><Chip>{data.niveau}</Chip><Chip>{data.type}</Chip></p>
          <Card className="mt-5"><p className="text-lg leading-relaxed">{data.contenu}</p></Card>
          {user && <p className="mt-4"><ButtonLink to="/app/assistant" variant="secondary">Poser une question à l'assistant</ButtonLink></p>}
        </>
      )}
    </div>
  )
}
