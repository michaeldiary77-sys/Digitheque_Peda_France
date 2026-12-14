import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate } from 'react-router-dom'
import { useState } from 'react'
import { Button } from '@/shared/ui/Button'
import { CheckboxCard, Field, Input, Select } from '@/shared/ui/Field'
import { ApiError } from '@/shared/api/client'
import { ROLES_LIBRES, ROLE_LABELS, type Role } from '@/shared/lib/roles'
import { authApi } from '../api'
import { inscriptionSchema, type InscriptionValues } from '../schemas'
import { useInvalidateSession } from '../useSession'

export function RegisterPage() {
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [erreur, setErreur] = useState<string>()
  const { register, handleSubmit, formState } = useForm<InscriptionValues>({ resolver: zodResolver(inscriptionSchema) })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setErreur(undefined)
    try {
      await authApi.register({ ...v, role: v.role as Role, consentementRgpd: true })
    } catch (err) {
      setErreur(err instanceof ApiError && err.status === 409 ? 'Un compte existe déjà avec cette adresse e-mail.' : "L'inscription a échoué. Réessayez.")
      return
    }
    try {
      // L'inscription n'ouvre pas de session côté backend : on connecte l'utilisateur
      // avec les identifiants qu'il vient de saisir, puis on l'envoie compléter son profil.
      await authApi.login(v.email, v.motDePasse)
      await invalidate()
      navigate('/profil/completer') // formulaire de profil du rôle choisi (C64)
    } catch {
      // Le compte existe : il reste à se connecter à la main.
      navigate('/connexion', { state: { message: 'Votre compte est créé. Connectez-vous pour compléter votre profil.' } })
    }
  })

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      <h1 className="text-[32px] font-extrabold">Créer un compte</h1>
      <Field label="Prénom" htmlFor="prenom" error={e.prenom?.message}>
        <Input id="prenom" autoComplete="given-name" {...register('prenom')} />
      </Field>
      <Field label="Nom" htmlFor="nom" error={e.nom?.message}>
        <Input id="nom" autoComplete="family-name" {...register('nom')} />
      </Field>
      <Field label="Adresse e-mail" htmlFor="email" error={e.email?.message}>
        <Input id="email" type="email" autoComplete="email" {...register('email')} />
      </Field>
      <Field label="Mot de passe (10 caractères minimum)" htmlFor="mdp" error={e.motDePasse?.message}>
        <Input id="mdp" type="password" autoComplete="new-password" {...register('motDePasse')} />
      </Field>
      <Field label="Je suis" htmlFor="role" error={e.role?.message}>
        <Select id="role" defaultValue="" {...register('role')}>
          <option value="" disabled>Choisir un rôle</option>
          {ROLES_LIBRES.map((r) => <option key={r} value={r}>{ROLE_LABELS[r]}</option>)}
        </Select>
      </Field>
      {/* C1 : informations à afficher avant décision (données collectées, durée de conservation, hébergement UE). Texte final à fournir. */}
      <CheckboxCard error={e.consentementRgpd?.message} {...register('consentementRgpd')}>
        J'accepte le traitement de mes données personnelles (RGPD).
      </CheckboxCard>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={formState.isSubmitting} className="w-full !py-3.5">Créer mon compte</Button>
      <p className="text-sm">Déjà inscrit ? <Link to="/connexion">Se connecter</Link></p>
    </form>
  )
}
