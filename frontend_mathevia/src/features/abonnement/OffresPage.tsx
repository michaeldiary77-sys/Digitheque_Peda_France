import { Link } from 'react-router-dom'
import { ButtonLink } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { useSession } from '@/features/auth/useSession'
import { PERIODICITE_LABELS, TITULAIRE_LABELS } from '@/shared/lib/libelles'
import { useCatalogueOffres } from './api'

/** Offres publiques (prix TTC affichés) : cible des refus « abonnement requis ». */
export function OffresPage() {
  const { data: user } = useSession()
  const { data, isLoading, isError } = useCatalogueOffres()

  return (
    <div className="mx-auto max-w-[980px] px-4 py-8 md:px-0">
      <h1 className="text-[34px] font-extrabold tracking-tight">Les offres Mathévia</h1>
      <p className="mt-2 max-w-[640px] text-muted">
        Choisissez la formule adaptée à votre situation. Les prix affichés incluent la TVA ;
        le paiement est réalisé chez notre prestataire sécurisé, jamais dans Mathévia.
      </p>

      {isLoading && <p className="mt-6 text-muted" role="status">Chargement des offres…</p>}
      {isError && (
        <Notice tone="warn">
          Les offres sont momentanément indisponibles. Réessayez dans quelques instants.
        </Notice>
      )}
      {data && !data.souscription_ouverte && (
        <Notice tone="warn">
          Les souscriptions ne sont pas encore ouvertes. Vous pouvez consulter le catalogue et
          créer un compte gratuitement en attendant.
        </Notice>
      )}

      <div className="mt-6 grid gap-5 md:grid-cols-2">
        {data?.offres.map((o) => (
          <Card key={o.id_offre}>
            <div className="flex flex-wrap items-start gap-2">
              <div className="min-w-[180px] flex-1">
                <h2 className="text-xl font-extrabold">{o.libelle}</h2>
                <p className="mt-1 flex flex-wrap gap-1.5">
                  <Chip tone="plain">{TITULAIRE_LABELS[o.type_titulaire]}</Chip>
                  <Chip tone="plain">{PERIODICITE_LABELS[o.periodicite]}</Chip>
                  {o.nombre_places > 1 && <Chip tone="brand">{o.nombre_places} places</Chip>}
                </p>
              </div>
              <p className="text-right text-xl font-extrabold text-brand">{o.prix_affiche}</p>
            </div>
            {o.description && <p className="mt-3 text-muted">{o.description}</p>}
            <div className="mt-4">
              {user ? (
                <ButtonLink to="/app/abonnement" size="sm">Choisir cette offre</ButtonLink>
              ) : (
                <ButtonLink to="/connexion" size="sm">Se connecter pour souscrire</ButtonLink>
              )}
            </div>
          </Card>
        ))}
      </div>

      {data?.offres.length === 0 && !isLoading && (
        <p className="mt-6 text-muted">Aucune offre n’est publiée pour le moment.</p>
      )}

      <Card title="Bon à savoir" className="mt-6">
        <ul className="list-inside list-disc text-sm text-muted">
          <li>La souscription vaut acceptation des conditions générales de vente en vigueur.</li>
          <li>Un particulier peut se rétracter dans le délai légal et être remboursé intégralement.</li>
          <li>Un établissement peut rattacher ses groupes et attribuer une place à chaque apprenant.</li>
          <li>
            Les conditions générales sont consultables dans votre espace, rubrique Abonnement.
          </li>
        </ul>
        <p className="mt-3 text-sm">
          Une question ? <Link to="/app/assistant">L’assistant IA</Link> peut vous orienter vers les
          ressources adaptées.
        </p>
      </Card>
    </div>
  )
}
