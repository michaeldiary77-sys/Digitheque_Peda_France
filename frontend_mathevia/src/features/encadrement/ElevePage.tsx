import { Link, useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import { Notice } from '@/shared/ui/Notice'
import { libelleNiveau } from '@/shared/lib/niveaux'
import { SuiviEleveVue } from '@/features/suivi/SuiviEleveVue'
import { encadrementApi } from './api'

/** Résultats d'un élève de la classe (EN-07) : le travail de cette classe seulement. */
export function ElevePage() {
  const { id = '', idApprenant = '' } = useParams()
  const { data, error, isLoading } = useQuery({
    queryKey: ['groupes', id, 'eleves', idApprenant],
    queryFn: () => encadrementApi.suiviEleve(id, idApprenant),
    retry: false,
  })
  const refus = toDecision(error)
  return (
    <>
      <Link to={`/app/enseignant/${id}`} className="text-sm">← Retour à la classe</Link>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}
      {refus && <AccessDenied decision={refus} />}
      {!refus && error && <Notice tone="warn">Le suivi de cet élève n’a pas pu être chargé.</Notice>}
      {data && (
        <>
          <h1 className="mt-1 text-[32px] font-extrabold">{data.prenom} {data.nom}</h1>
          <p className="mb-4 text-muted">{data.niveau ? `Niveau ${libelleNiveau(data.niveau)}` : 'Niveau non renseigné'}</p>
          <SuiviEleveVue
            suivi={data}
            actionTravail={(t) => t.id_copie && <Link className="mt-1 inline-block text-sm" to={`/app/copies/${t.id_copie}`}>{t.note === null && !t.commentaire ? 'Corriger la copie' : 'Voir la copie'}</Link>}
          />
        </>
      )}
    </>
  )
}
