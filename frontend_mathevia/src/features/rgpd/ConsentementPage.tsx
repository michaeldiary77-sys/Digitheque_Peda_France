import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Field, Input } from '@/shared/ui/Field'
import { useSession } from '@/features/auth/useSession'
import { ROLE_HOME } from '@/shared/lib/roles'
import { STATUT_CONSENTEMENT_LABELS } from '@/shared/lib/libelles'
import { useConsentements, useConsentementMutations } from './api'

/** Consentement RGPD obligatoire avant l'entrée dans l'espace (C1, C64). */
export function ConsentementPage() {
  const { data: user } = useSession()
  const { data, isLoading } = useConsentements()
  const { redonner, demanderParental } = useConsentementMutations()
  const navigate = useNavigate()
  const [emailParent, setEmailParent] = useState('')
  const [erreur, setErreur] = useState<string>()

  if (!user) return <Navigate to="/connexion" replace />
  if (user.consentement_rgpd && user.etape_suivante !== 'CONSENTEMENT_RGPD') {
    return <Navigate to={ROLE_HOME[user.role]} replace />
  }

  async function accepter() {
    setErreur(undefined)
    try {
      await redonner.mutateAsync()
      navigate(user && user.profil_complet ? ROLE_HOME[user.role] : '/profil/completer')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'enregistrement a échoué.")
    }
  }

  async function envoyerDemande() {
    setErreur(undefined)
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(emailParent)) {
      setErreur('Indiquez une adresse e-mail valide.')
      return
    }
    try {
      await demanderParental.mutateAsync(emailParent.trim())
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'envoi de la demande a échoué.")
    }
  }

  const demande = data?.demande_parentale

  return (
    <div className="mx-auto max-w-[660px]">
      <Chip>Étape obligatoire</Chip>
      <h1 className="mb-3 mt-2.5 text-3xl font-extrabold">Vos consentements</h1>
      {isLoading && <p className="text-muted" role="status">Chargement…</p>}

      <Card title="Protection des données">
        <p className="text-muted">
          Mathévia conserve vos données pour assurer votre suivi pédagogique. Elles ne sont jamais
          revendues. Vous pouvez retirer votre accord à tout moment depuis « Mes droits ».
        </p>
        {data?.historique_rgpd?.length ? (
          <p className="mt-3 text-sm text-muted">
            Dernière décision : {data.historique_rgpd[0].decision ? 'accord donné' : 'accord retiré'} le{' '}
            {new Date(data.historique_rgpd[0].date_heure).toLocaleDateString('fr-FR')}.
          </p>
        ) : null}
        {erreur && <p role="alert" className="mt-3 text-sm font-semibold text-danger-ink">{erreur}</p>}
        <div className="mt-4 flex flex-wrap gap-3">
          <Button disabled={redonner.isPending} onClick={accepter}>
            {data?.consentement_rgpd ? 'Continuer' : 'J’accepte et je continue'}
          </Button>
        </div>
      </Card>

      {user.role === 'APPRENANT' && data?.consentement_parental_requis && (
        <Card title="Accord d’un parent" className="mt-5">
          {demande ? (
            <p className="flex flex-wrap items-center gap-2">
              Demande envoyée à <b>{demande.email_parent}</b>
              <Chip tone={demande.statut === 'CONFIRME' ? 'ok' : demande.statut === 'REFUSE' ? 'danger' : 'plain'}>
                {STATUT_CONSENTEMENT_LABELS[demande.statut]}
              </Chip>
            </p>
          ) : (
            <p className="text-muted">
              Parce que vous avez moins de 15 ans, un parent doit autoriser la création de votre compte.
            </p>
          )}
          <div className="mt-4 flex max-w-[420px] flex-col gap-3">
            <Field label="Adresse e-mail du parent" htmlFor="email-parent">
              <Input
                id="email-parent"
                type="email"
                value={emailParent}
                onChange={(e) => setEmailParent(e.target.value)}
                placeholder="parent@exemple.fr"
              />
            </Field>
            <Button variant="secondary" disabled={demanderParental.isPending} onClick={envoyerDemande}>
              {demande ? 'Renvoyer la demande' : 'Envoyer la demande'}
            </Button>
          </div>
        </Card>
      )}
    </div>
  )
}
