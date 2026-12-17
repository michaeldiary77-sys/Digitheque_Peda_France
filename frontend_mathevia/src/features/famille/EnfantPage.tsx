import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AccessDenied } from '@/shared/components/AccessDenied'
import { toDecision } from '@/shared/api/client'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { dateCourte, STATUT_LIEN_LABELS } from '@/shared/lib/libelles'
import { libelleNiveau } from '@/shared/lib/niveaux'
import { ListeSuggestions } from '@/features/suivi/Suggestions'
import { SuiviEleveVue } from '@/features/suivi/SuiviEleveVue'
import { familleApi, PARENT_KEY } from './api'

/** Suivi complet d'un enfant par son parent (C19, H12). */
export function EnfantPage() {
  const { id = '' } = useParams()
  const navigate = useNavigate()
  const qc = useQueryClient()
  const { data, error, isLoading } = useQuery({ queryKey: [...PARENT_KEY, 'suivi', id], queryFn: () => familleApi.suiviEnfant(id), enabled: !!id, retry: false })
  const retirer = useMutation({
    mutationFn: () => familleApi.retirerEnfant(id),
    onSuccess: async () => {
      navigate('/app/parent')
      await qc.invalidateQueries({ queryKey: [...PARENT_KEY, 'tableau-de-bord'] })
    },
  })
  const refus = toDecision(error)

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (refus) return <AccessDenied decision={refus} />
  if (!data) return <Notice tone="warn">Le suivi de cet enfant n’a pas pu être chargé.</Notice>

  return (
    <>
      <Link to="/app/parent" className="text-sm">← Mes enfants</Link>
      <h1 className="mt-1 text-[32px] font-extrabold">{data.prenom} {data.nom}</h1>
      <p className="mb-4 text-muted">{data.niveau ? `Niveau ${libelleNiveau(data.niveau)}` : 'Niveau non renseigné'}</p>
      <SuiviEleveVue suivi={data}>
        <Card title={`Comment aider ${data.prenom}`}>
          {data.suggestions.length ? (
            <>
              <p className="mb-3 text-muted">Exercices proposés à votre enfant dans son menu « S’entraîner », à faire ensemble si besoin.</p>
              <ListeSuggestions suggestions={data.suggestions} />
            </>
          ) : <p className="text-muted">Pas de proposition pour le moment.</p>}
        </Card>
        <Card title="Conseils des enseignants">
          {data.conseils.length === 0 && <p className="text-muted">Aucun conseil reçu.</p>}
          <ul className="flex flex-col gap-2.5">
            {data.conseils.map((c) => (
              <li key={c.id_orientation} className="rounded-lg border border-line p-3">
                <p className="whitespace-pre-line">{c.message}</p>
                <p className="mt-1 text-sm text-muted">
                  {c.tuteur} · {dateCourte(c.date_orientation)}
                  {c.titre_ressource ? ` · ressource : ${c.titre_ressource}` : ''}
                  {c.date_lecture ? ' · lu par votre enfant' : ' · pas encore lu'}
                </p>
              </li>
            ))}
          </ul>
        </Card>
        <Tuteurs idEnfant={id} />
      </SuiviEleveVue>
      <div className="mt-6">
        <Button
          variant="secondary"
          size="sm"
          disabled={retirer.isPending}
          onClick={() => { if (confirm(`Ne plus suivre ${data.prenom} ? Son compte n’est pas supprimé.`)) retirer.mutate() }}
        >
          Ne plus suivre cet enfant
        </Button>
        {retirer.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">Le retrait a échoué. Réessayez.</p>}
      </div>
    </>
  )
}

function Tuteurs({ idEnfant }: { idEnfant: string }) {
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: [...PARENT_KEY, 'tuteurs', idEnfant], queryFn: () => familleApi.tuteursEnfant(idEnfant) })
  const repondre = useMutation({
    mutationFn: ({ id, accepte }: { id: string; accepte: boolean }) => (accepte ? familleApi.accepterTuteur(id) : familleApi.refuserTuteur(id)),
    onSuccess: () => qc.invalidateQueries({ queryKey: PARENT_KEY }),
  })
  return (
    <Card title="Enseignants tuteurs">
      {data?.length === 0 && <p className="text-muted">Aucun enseignant ne suit votre enfant en tutorat.</p>}
      <ul className="flex flex-col gap-2.5">
        {data?.map((t) => (
          <li key={t.id_rattachement} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
            <span className="flex-1 font-semibold">{t.prenom} {t.nom}</span>
            <Chip tone={t.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[t.statut]}</Chip>
            {t.statut === 'EN_ATTENTE' && (
              <>
                <Button size="sm" disabled={repondre.isPending} onClick={() => repondre.mutate({ id: t.id_rattachement, accepte: true })}>Accepter</Button>
                <Button variant="secondary" size="sm" disabled={repondre.isPending} onClick={() => repondre.mutate({ id: t.id_rattachement, accepte: false })}>Refuser</Button>
              </>
            )}
          </li>
        ))}
      </ul>
      {repondre.isError && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{repondre.error instanceof Error ? repondre.error.message : 'La réponse a échoué.'}</p>}
    </Card>
  )
}
