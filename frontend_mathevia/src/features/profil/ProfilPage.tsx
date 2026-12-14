import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import type { FieldValues } from 'react-hook-form'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { ROLE_HOME, ROLE_LABELS } from '@/shared/lib/roles'
import { api } from '@/shared/api/client'
import type { EtatCompte } from '@/shared/api/types'
import { useInvalidateSession, useSession } from '@/features/auth/useSession'
import { PROFILE_FORMS } from './config'
import { ProfileForm } from './ProfileForm'
import { ROUTE_PROFIL, payloadProfil } from './schema'

/** Formulaire de profil du rôle courant (C64). Bloquant tant que le profil est incomplet. */
export function ProfilPage() {
  const { data: user } = useSession()
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [erreur, setErreur] = useState<string>()
  if (!user) return <Navigate to="/connexion" replace />
  if (user.profil_complet) return <Navigate to={ROLE_HOME[user.role]} replace />

  const { role } = user
  const def = PROFILE_FORMS[role]
  const route = ROUTE_PROFIL[role]

  async function envoyer(values: FieldValues) {
    setErreur(undefined)
    const payload = payloadProfil(role, values)
    if (!route || !payload) {
      setErreur("Ce profil ne peut pas être complété depuis l'application.")
      return
    }
    try {
      await api<EtatCompte>(route, { method: 'PUT', json: payload })
      await invalidate() // le garde RequireProfile redirige ensuite (attente d'accord parental, par exemple)
      navigate(ROLE_HOME[role])
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'enregistrement a échoué. Réessayez.")
    }
  }

  return (
    <div className="mx-auto max-w-[660px]">
      <Chip>{def.attribue ? 'Première connexion' : 'Étape 2 sur 2'}</Chip>
      <h1 className="mb-3 mt-2.5 text-3xl font-extrabold">Votre profil : {ROLE_LABELS[role]}</h1>
      <Notice>
        {def.attribue && "Rôle attribué par l'Administrateur : ce formulaire s'affiche à la première connexion. "}
        Aucune autre fonction n'est accessible avant l'envoi. {def.note}
      </Notice>
      <div className="mt-5">
        {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{erreur}</p>}
        {route ? (
          <ProfileForm role={role} userEmail={user.email} onSubmit={envoyer} />
        ) : (
          <Notice tone="warn">
            Ce profil est créé par un administrateur hors de l'application. Contactez l'administrateur
            de la plateforme pour terminer sa mise en place.
          </Notice>
        )}
      </div>
    </div>
  )
}
