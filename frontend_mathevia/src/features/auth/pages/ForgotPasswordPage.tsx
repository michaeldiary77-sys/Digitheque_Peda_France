import { useState, type FormEvent } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { Link, useNavigate } from 'react-router-dom'
import { ApiError } from '@/shared/api/client'
import { Button } from '@/shared/ui/Button'
import { CodeSaisie } from '@/shared/ui/CodeSaisie'
import { Field, Input, PasswordInput } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { authApi } from '../api'
import { messageErreur } from '../messageErreur'
import { emailSchema, reinitialisationSchema, type ReinitialisationValues } from '../schemas'
import { useInvalidateSession } from '../useSession'

// C72 : le message est identique que l'adresse ait un compte ou non.
const ENVOYE = "Si un compte existe avec cette adresse, un code à 6 chiffres vient d'être envoyé."

/** Mot de passe oublié : adresse e-mail, puis code reçu et nouveau mot de passe. */
export function ForgotPasswordPage() {
  const [saisie, setSaisie] = useState('')
  const [email, setEmail] = useState<string>()
  const [info, setInfo] = useState(ENVOYE)
  const [erreur, setErreur] = useState<string>()
  const [occupe, setOccupe] = useState(false)

  async function envoyer(ev: FormEvent) {
    ev.preventDefault()
    setErreur(undefined)
    const adresse = emailSchema.safeParse(saisie)
    if (!adresse.success) return setErreur('Adresse e-mail invalide')
    setOccupe(true)
    try {
      await authApi.demanderReset(adresse.data)
      setInfo(ENVOYE)
      setEmail(adresse.data)
    } catch (err) {
      // Code demandé il y a moins d'une minute : il reste valable, on passe à sa saisie.
      if (err instanceof ApiError && err.status === 429 && err.code === 'CODE_RECENT') {
        setInfo(err.message)
        setEmail(adresse.data)
      } else setErreur(messageErreur(err, "Le code n'a pas pu être envoyé. Réessayez."))
    } finally {
      setOccupe(false)
    }
  }

  return (
    <div className="mx-auto max-w-[520px]">
      <h1 className="mb-4 text-3xl font-extrabold">Réinitialiser le mot de passe</h1>
      {email ? (
        <NouveauMotDePasse email={email} info={info} onModifier={() => setEmail(undefined)} />
      ) : (
        <form onSubmit={envoyer} className="flex flex-col gap-4" noValidate>
          <Field label="Adresse e-mail" htmlFor="email" error={erreur}>
            <Input id="email" type="email" autoComplete="email" value={saisie} onChange={(e) => setSaisie(e.target.value)} />
          </Field>
          <div><Button type="submit" disabled={occupe}>Recevoir le code</Button></div>
        </form>
      )}
      <p className="mt-4 text-sm"><Link to="/connexion">Retour à la connexion</Link></p>
    </div>
  )
}

function NouveauMotDePasse({ email, info, onModifier }: { email: string; info: string; onModifier: () => void }) {
  const navigate = useNavigate()
  const invalidate = useInvalidateSession()
  const [code, setCode] = useState('')
  const [message, setMessage] = useState(info)
  const [erreur, setErreur] = useState<string>()
  const [renvoi, setRenvoi] = useState(false)
  const { register, handleSubmit, formState } = useForm<ReinitialisationValues>({ resolver: zodResolver(reinitialisationSchema) })
  const e = formState.errors
  const occupe = formState.isSubmitting || renvoi

  const valider = handleSubmit(async ({ motDePasse }) => {
    setErreur(undefined)
    if (!/^[0-9]{6}$/.test(code)) return setErreur('Saisissez les 6 chiffres du code reçu.')
    try {
      await authApi.reinitialiser(email, code, motDePasse)
    } catch (err) {
      return setErreur(messageErreur(err, "Le mot de passe n'a pas pu être modifié. Réessayez."))
    }
    await invalidate() // toutes les sessions du compte sont fermées par le backend
    navigate('/connexion', { state: { message: 'Votre mot de passe est modifié. Connectez-vous avec le nouveau.' } })
  })

  async function renvoyer() {
    setErreur(undefined)
    setRenvoi(true)
    try {
      await authApi.demanderReset(email)
      setCode('')
      setMessage(ENVOYE)
    } catch (err) {
      setErreur(messageErreur(err, "Le code n'a pas pu être renvoyé. Réessayez."))
    } finally {
      setRenvoi(false)
    }
  }

  return (
    <form onSubmit={valider} className="flex flex-col gap-4" noValidate>
      <Notice>{message}</Notice>
      <p className="text-sm text-muted">Adresse : {email}. Le code est valable 15 minutes. Pensez à regarder dans les courriers indésirables.</p>
      <CodeSaisie libelle="Code reçu par e-mail" valeur={code} onChange={setCode} erreur={Boolean(erreur)} desactive={occupe} />
      <Field label="Nouveau mot de passe (10 caractères minimum)" htmlFor="mdp" error={e.motDePasse?.message}>
        <PasswordInput id="mdp" autoComplete="new-password" {...register('motDePasse')} />
      </Field>
      <Field label="Confirmez le mot de passe" htmlFor="mdp2" error={e.confirmation?.message}>
        <PasswordInput id="mdp2" autoComplete="new-password" {...register('confirmation')} />
      </Field>
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      <Button type="submit" disabled={occupe} className="w-full !py-3.5">Changer mon mot de passe</Button>
      <div className="flex flex-wrap justify-between gap-2 text-sm">
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={renvoyer}>Renvoyer le code</button>
        <button type="button" className="font-semibold underline" disabled={occupe} onClick={onModifier}>Modifier l'adresse</button>
      </div>
    </form>
  )
}
