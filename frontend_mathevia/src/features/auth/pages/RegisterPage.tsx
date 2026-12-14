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
import { emailSchema, inscriptionSchema, type InscriptionValues } from '../schemas'
import { useInvalidateSession } from '../useSession'

type Etape = 'email' | 'code' | 'formulaire'

/** Message du backend (en français) quand il y en a un, sinon un message générique. */
const messageErreur = (err: unknown, defaut: string) =>
  err instanceof ApiError && err.message && !err.message.startsWith('Erreur API') ? err.message : defaut

/**
 * Inscription en trois étapes : l'adresse e-mail est d'abord prouvée par un code à 6 chiffres
 * envoyé par e-mail ; le formulaire du compte ne s'affiche qu'ensuite.
 */
export function RegisterPage() {
  const [etape, setEtape] = useState<Etape>('email')
  const [email, setEmail] = useState('')
  const [jeton, setJeton] = useState('')
  const [info, setInfo] = useState<string>()

  if (etape === 'email')
    return (
      <EtapeEmail
        emailInitial={email}
        info={info}
        onEnvoye={(adresse, message) => {
          setEmail(adresse)
          setInfo(message)
          setEtape('code')
        }}
      />
    )
  if (etape === 'code')
    return (
      <EtapeCode
        email={email}
        info={info}
        onVerifie={(j) => {
          setJeton(j)
          setInfo(undefined)
          setEtape('formulaire')
        }}
        onChangerAdresse={() => {
          setInfo(undefined)
          setEtape('email')
        }}
      />
    )
  return (
    <EtapeFormulaire
      email={email}
      jeton={jeton}
      onVerificationExpiree={(message) => {
        setJeton('')
        setInfo(message)
        setEtape('email')
      }}
    />
  )
}

function Entete({ etape, titre }: { etape: number; titre: string }) {
  return (
    <>
      <p className="text-sm font-semibold text-muted">Étape {etape} sur 3</p>
      <h1 className="text-[32px] font-extrabold">{titre}</h1>
    </>
  )
}

function EtapeEmail({ emailInitial, info, onEnvoye }: { emailInitial: string; info?: string; onEnvoye: (email: string, message: string) => void }) {
  const [valeur, setValeur] = useState(emailInitial)
  const [erreurChamp, setErreurChamp] = useState<string>()
  const [erreur, setErreur] = useState<string>()
  const [envoi, setEnvoi] = useState(false)

  async function envoyer(ev: FormEvent) {
    ev.preventDefault()
    setErreur(undefined)
    const verifie = emailSchema.safeParse(valeur)
    if (!verifie.success) return setErreurChamp(verifie.error.issues[0]?.message)
    setErreurChamp(undefined)
    setEnvoi(true)
    try {
      await authApi.demanderCodeEmail(verifie.data)
      onEnvoye(verifie.data, `Un code à 6 chiffres a été envoyé à ${verifie.data}.`)
    } catch (err) {
      setErreur(messageErreur(err, "Le code n'a pas pu être envoyé. Réessayez."))
    } finally {
      setEnvoi(false)
    }
  }

  return (
    <form onSubmit={envoyer} className="flex flex-col gap-4" noValidate>
      <Entete etape={1} titre="Créer un compte" />
      {info && <Notice tone="warn">{info}</Notice>}
      <p className="text-sm text-muted">Indiquez votre adresse e-mail : nous y envoyons un code pour vérifier qu'elle est bien la vôtre.</p>
      <Field label="Adresse e-mail" htmlFor="email" error={erreurChamp}>
        <Input id="email" type="email" autoComplete="email" value={valeur} onChange={(e) => setValeur(e.target.value)} />
      </Field>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={envoi} className="w-full !py-3.5">Recevoir un code</Button>
      <p className="text-sm">Déjà inscrit ? <Link to="/connexion">Se connecter</Link></p>
    </form>
  )
}

function EtapeCode({ email, info, onVerifie, onChangerAdresse }: { email: string; info?: string; onVerifie: (jeton: string) => void; onChangerAdresse: () => void }) {
  const [code, setCode] = useState('')
  const [message, setMessage] = useState(info)
  const [erreur, setErreur] = useState<string>()
  const [occupe, setOccupe] = useState(false)

  async function verifier(ev: FormEvent) {
    ev.preventDefault()
    setErreur(undefined)
    if (!/^[0-9]{6}$/.test(code)) return setErreur('Saisissez les 6 chiffres du code reçu.')
    setOccupe(true)
    try {
      const { jeton_verification_email } = await authApi.confirmerCodeEmail(email, code)
      onVerifie(jeton_verification_email)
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
    <form onSubmit={verifier} className="flex flex-col gap-4" noValidate>
      <Entete etape={2} titre="Vérifiez votre adresse" />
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
      <Button type="submit" disabled={occupe} className="w-full !py-3.5">Vérifier le code</Button>
      <div className="flex flex-wrap justify-between gap-2 text-sm">
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={renvoyer}>Renvoyer le code</button>
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={onChangerAdresse}>Changer d'adresse</button>
      </div>
    </form>
  )
}

function EtapeFormulaire({ email, jeton, onVerificationExpiree }: { email: string; jeton: string; onVerificationExpiree: (message: string) => void }) {
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [erreur, setErreur] = useState<string>()
  const { register, handleSubmit, formState } = useForm<InscriptionValues>({ resolver: zodResolver(inscriptionSchema), defaultValues: { email } })
  const e = formState.errors

  const onSubmit = handleSubmit(async (v) => {
    setErreur(undefined)
    try {
      await authApi.register({ ...v, email, role: v.role as Role, consentementRgpd: true, jetonVerificationEmail: jeton })
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) return setErreur('Un compte existe déjà avec cette adresse e-mail.')
      if (err instanceof ApiError && err.status === 400 && /vérifi/i.test(err.message))
        return onVerificationExpiree('La vérification de votre adresse a expiré : demandez un nouveau code.')
      return setErreur("L'inscription a échoué. Réessayez.")
    }
    try {
      // L'inscription n'ouvre pas de session côté backend : on connecte l'utilisateur
      // avec les identifiants qu'il vient de saisir, puis on l'envoie compléter son profil.
      await authApi.login(email, v.motDePasse)
      await invalidate()
      navigate('/profil/completer') // formulaire de profil du rôle choisi (C64)
    } catch {
      // Le compte existe : il reste à se connecter à la main.
      navigate('/connexion', { state: { message: 'Votre compte est créé. Connectez-vous pour compléter votre profil.' } })
    }
  })

  return (
    <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
      <Entete etape={3} titre="Vos informations" />
      <Notice tone="ok">Adresse vérifiée : {email}</Notice>
      <input type="hidden" {...register('email')} />
      <Field label="Prénom" htmlFor="prenom" error={e.prenom?.message}>
        <Input id="prenom" autoComplete="given-name" {...register('prenom')} />
      </Field>
      <Field label="Nom" htmlFor="nom" error={e.nom?.message}>
        <Input id="nom" autoComplete="family-name" {...register('nom')} />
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
    </form>
  )
}
