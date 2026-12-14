import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate } from 'react-router-dom'
import { useState, type FormEvent } from 'react'
import { Button } from '@/shared/ui/Button'
import { CheckboxCard, Field, Input, Select } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { ApiError } from '@/shared/api/client'
import { ROLES_LIBRES, ROLE_LABELS, type Role } from '@/shared/lib/roles'
import { authApi } from '../api'
import { inscriptionSchema, type InscriptionValues } from '../schemas'
import { useInvalidateSession } from '../useSession'

/** Message du backend (en français) quand il y en a un, sinon un message générique. */
const messageErreur = (err: unknown, defaut: string) =>
  err instanceof ApiError && err.message && !err.message.startsWith('Erreur API') ? err.message : defaut

/**
 * Inscription : un seul formulaire (adresse e-mail comprise), puis le code à 6 chiffres reçu
 * par e-mail. Le compte n'est créé qu'une fois le code validé. Les valeurs saisies sont
 * conservées si l'on revient au formulaire pour les corriger.
 */
export function RegisterPage() {
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [etape, setEtape] = useState<'formulaire' | 'code'>('formulaire')
  const [valeurs, setValeurs] = useState<InscriptionValues>()
  const [info, setInfo] = useState<string>()
  const [erreur, setErreur] = useState<string>()
  const { register, handleSubmit, formState } = useForm<InscriptionValues>({ resolver: zodResolver(inscriptionSchema) })
  const e = formState.errors

  const envoyerCode = handleSubmit(async (v) => {
    setErreur(undefined)
    try {
      await authApi.demanderCodeEmail(v.email)
      setInfo(`Un code à 6 chiffres a été envoyé à ${v.email}.`)
    } catch (err) {
      // Code déjà envoyé il y a moins d'une minute à cette adresse : il reste valable.
      if (!(err instanceof ApiError && err.status === 429)) return setErreur(messageErreur(err, "Le code n'a pas pu être envoyé. Réessayez."))
      setInfo(`Un code a déjà été envoyé à ${v.email} il y a moins d'une minute : utilisez-le.`)
    }
    setValeurs(v)
    setEtape('code')
  })

  async function creerCompte(jeton: string): Promise<string | undefined> {
    const v = valeurs!
    try {
      await authApi.register({ ...v, role: v.role as Role, consentementRgpd: true, jetonVerificationEmail: jeton })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setErreur('Un compte existe déjà avec cette adresse e-mail.')
        setEtape('formulaire')
        return
      }
      return messageErreur(err, "L'inscription a échoué. Réessayez.")
    }
    try {
      // L'inscription n'ouvre pas de session côté backend : on connecte l'utilisateur
      // avec les identifiants qu'il vient de saisir, puis on l'envoie compléter son profil.
      await authApi.login(v.email, v.motDePasse)
      await invalidate()
      navigate('/profil/completer') // formulaire de profil du rôle choisi (C64)
    } catch {
      navigate('/connexion', { state: { message: 'Votre compte est créé. Connectez-vous pour compléter votre profil.' } })
    }
  }

  if (etape === 'code' && valeurs)
    return (
      <EtapeCode
        email={valeurs.email}
        info={info}
        onCodeValide={creerCompte}
        onModifier={() => {
          setInfo(undefined)
          setEtape('formulaire')
        }}
      />
    )

  return (
    <form onSubmit={envoyerCode} className="flex flex-col gap-4" noValidate>
      <p className="text-sm font-semibold text-muted">Étape 1 sur 2</p>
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
      <p className="text-sm text-muted">Un code vous sera envoyé par e-mail pour vérifier votre adresse avant la création du compte.</p>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={formState.isSubmitting} className="w-full !py-3.5">Recevoir le code de vérification</Button>
      <p className="text-sm">Déjà inscrit ? <Link to="/connexion">Se connecter</Link></p>
    </form>
  )
}

function EtapeCode({
  email,
  info,
  onCodeValide,
  onModifier,
}: {
  email: string
  info?: string
  /** Crée le compte avec le jeton ; renvoie un message d'erreur à afficher, le cas échéant. */
  onCodeValide: (jeton: string) => Promise<string | undefined>
  onModifier: () => void
}) {
  const [code, setCode] = useState('')
  const [message, setMessage] = useState(info)
  const [erreur, setErreur] = useState<string>()
  const [occupe, setOccupe] = useState(false)

  async function valider(ev: FormEvent) {
    ev.preventDefault()
    setErreur(undefined)
    if (!/^[0-9]{6}$/.test(code)) return setErreur('Saisissez les 6 chiffres du code reçu.')
    setOccupe(true)
    try {
      const { jeton_verification_email } = await authApi.confirmerCodeEmail(email, code)
      const probleme = await onCodeValide(jeton_verification_email)
      if (probleme) setErreur(probleme)
    } catch (err) {
      setErreur(messageErreur(err, 'Code incorrect ou expiré.'))
    } finally {
      setOccupe(false)
    }
  }

  async function renvoyer() {
    setErreur(undefined)
    setOccupe(true)
    try {
      await authApi.demanderCodeEmail(email)
      setCode('')
      setMessage(`Un nouveau code a été envoyé à ${email}.`)
    } catch (err) {
      setErreur(messageErreur(err, "Le code n'a pas pu être renvoyé. Réessayez."))
    } finally {
      setOccupe(false)
    }
  }

  return (
    <form onSubmit={valider} className="flex flex-col gap-4" noValidate>
      <p className="text-sm font-semibold text-muted">Étape 2 sur 2</p>
      <h1 className="text-[32px] font-extrabold">Vérifiez votre adresse</h1>
      {message && <Notice>{message}</Notice>}
      <p className="text-sm text-muted">Le code est valable 15 minutes. Pensez à regarder dans les courriers indésirables.</p>
      <Field label="Code reçu par e-mail" htmlFor="code">
        <Input
          id="code"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
          className="text-lg font-bold tracking-[0.4em]"
        />
      </Field>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={occupe} className="w-full !py-3.5">Valider et créer mon compte</Button>
      <div className="flex flex-wrap justify-between gap-2 text-sm">
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={renvoyer}>Renvoyer le code</button>
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={onModifier}>Modifier mes informations</button>
      </div>
    </form>
  )
}
