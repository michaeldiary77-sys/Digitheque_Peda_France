import { useState } from 'react'
import { Link } from 'react-router-dom'
import { Button } from '@/shared/ui/Button'
import { Field, Input } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { authApi } from '../api'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [envoye, setEnvoye] = useState(false)

  // C72 : le message est identique que l'adresse existe ou non.
  async function envoyer(e: React.FormEvent) {
    e.preventDefault()
    try { await authApi.demanderReset(email) } finally { setEnvoye(true) }
  }

  return (
    <div className="mx-auto max-w-[520px]">
      <h1 className="mb-4 text-3xl font-extrabold">Réinitialiser le mot de passe</h1>
      {envoye ? (
        <>
          <Notice tone="ok">Si un compte existe avec cette adresse, un lien de réinitialisation vient d'être envoyé. Il est valable 30 minutes.</Notice>
          <p className="mt-4"><Link to="/connexion">Retour à la connexion</Link></p>
        </>
      ) : (
        <form onSubmit={envoyer} className="flex flex-col gap-4">
          <Field label="Adresse e-mail" htmlFor="email">
            <Input id="email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
          </Field>
          <div><Button type="submit">Envoyer le lien</Button></div>
        </form>
      )}
    </div>
  )
}
