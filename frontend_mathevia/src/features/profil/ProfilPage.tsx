import { useState } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import type { FieldValues } from 'react-hook-form'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { ROLE_HOME, ROLE_LABELS } from '@/shared/lib/roles'
import { api } from '@/shared/api/client'
import { useInvalidateSession, useSession } from '@/features/auth/useSession'
import { PROFILE_FORMS } from './config'
import { ProfileForm } from './ProfileForm'

/** Formulaire de profil du rôle courant (C64). Bloquant tant que le profil est incomplet. */
export function ProfilPage() {
  const { data: user } = useSession()
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [erreur, setErreur] = useState<string>()
  if (!user) return <Navigate to="/connexion" replace />
  if (user.profilComplet) return <Navigate to={ROLE_HOME[user.role]} replace />

  const { role } = user
  const def = PROFILE_FORMS[role]

  async function envoyer(values: FieldValues) {
    setErreur(undefined)
    try {
      await api('/profil', { method: 'PUT', json: { role, values } })
      await invalidate() // le garde RequireProfile redirige ensuite (attente d'accord parental, par exemple)
      navigate(ROLE_HOME[role])
    } catch {
      setErreur("L'enregistrement a échoué. Réessayez.")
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
        <ProfileForm role={role} userEmail={user.email} onSubmit={envoyer} />
      </div>
    </div>
  )
}
