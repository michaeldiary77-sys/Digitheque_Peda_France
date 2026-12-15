import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { Button } from '@/shared/ui/Button'
import { Field, Input, PasswordInput } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { ApiError } from '@/shared/api/client'
import { ROLE_HOME } from '@/shared/lib/roles'
import { flags } from '@/shared/lib/featureFlags'
import { authApi } from '../api'
import { messageErreur } from '../messageErreur'
import { connexionSchema, type ConnexionValues } from '../schemas'
import { useOuvrirSession } from '../useSession'

export function LoginPage() {
  const navigate = useNavigate()
  const location = useLocation()
  const ouvrirSession = useOuvrirSession()
  const [erreur, setErreur] = useState<string>()
  const { register, handleSubmit, formState } = useForm<ConnexionValues>({ resolver: zodResolver(connexionSchema) })
  const message = (location.state as { message?: string } | null)?.message

  const onSubmit = handleSubmit(async (v) => {
    setErreur(undefined)
    try {
      const user = await authApi.login(v.email, v.motDePasse)
      await ouvrirSession(user)
      const from = (location.state as { from?: string } | null)?.from
      navigate(from ?? ROLE_HOME[user.role]) // RequireProfile redirige si le profil est incomplet (C64)
    } catch (e) {
      // C2 / C70 : un compte suspendu est refusé après validation des identifiants
      if (e instanceof ApiError && e.status === 403) setErreur("Ce compte est suspendu. Contactez l'administrateur.")
      else if (e instanceof ApiError && e.status === 401) setErreur('E-mail ou mot de passe incorrect.')
      else setErreur(messageErreur(e, 'La connexion a échoué. Réessayez.')) // 429 : message du serveur
    }
  })

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      <h1 className="text-[32px] font-extrabold">Se connecter</h1>
      {message && <Notice>{message}</Notice>}
      <Field label="Adresse e-mail" htmlFor="email" error={formState.errors.email?.message}>
        <Input id="email" type="email" autoComplete="email" {...register('email')} />
      </Field>
      <Field label="Mot de passe" htmlFor="mdp" error={formState.errors.motDePasse?.message}>
        <PasswordInput id="mdp" autoComplete="current-password" {...register('motDePasse')} />
      </Field>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={formState.isSubmitting} className="w-full !py-3.5">Se connecter</Button>
      <p className="text-sm">
        <Link to="/mot-de-passe-oublie">Mot de passe oublié</Link>
        {' · '}
        <Link to="/inscription">Créer un compte</Link>
      </p>
      {flags.mocks && (
        <p className="text-[13px] text-muted">
          Mode mocks : tout e-mail et mot de passe fonctionnent. Un e-mail contenant « suspendu » simule un compte suspendu ; « concepteur », « relecteur », « administrateur » ou « etablissement » simule un rôle attribué dont le profil est à compléter.
        </p>
      )}
    </form>
  )
}
