import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Field, Input } from '@/shared/ui/Field'
import { Notice } from '@/shared/ui/Notice'
import { authApi } from '@/features/auth/api'
import { STATUT_CONSENTEMENT_LABELS, dateHeure } from '@/shared/lib/libelles'
import { useInvalidateSession, useSession } from '@/features/auth/useSession'

/** Compte d'un apprenant de moins de 15 ans, en attente de l'accord parental (C7, C8). */
export function WaitingPage() {
  const { data: user } = useSession()
  const invalidate = useInvalidateSession()
  const [emailParent, setEmailParent] = useState('')
  const { data } = useQuery({ queryKey: ['consentements'], queryFn: authApi.consentements })
  const renvoyer = useMutation({
    mutationFn: () => authApi.demanderAccordParental(emailParent),
    onSuccess: () => { setEmailParent(''); void invalidate() },
  })
  const demande = data?.demande_parentale

  return (
    <div className="mx-auto max-w-[560px]">
      <h1 className="mb-4 text-3xl font-extrabold">Compte en attente</h1>
      <Notice tone="warn">
        Votre compte sera activé dès la confirmation de l'accord parental.
      </Notice>

      <Card className="mt-5" title="Demande d'accord parental">
        {demande ? (
          <>
            <p>Demande envoyée à <b>{demande.email_parent}</b> le {dateHeure(demande.date_demande)}.</p>
            <p className="mt-1">Statut : <b>{STATUT_CONSENTEMENT_LABELS[demande.statut]}</b>.</p>
            {demande.lien_valable_jusqu_au && (
              <p className="mt-1 text-sm text-muted">Lien valable jusqu'au {dateHeure(demande.lien_valable_jusqu_au)}.</p>
            )}
            {demande.statut === 'REFUSE' && (
              <Notice tone="warn">
                L'accord a été refusé. Vous pouvez envoyer une nouvelle demande à une autre adresse.
              </Notice>
            )}
          </>
        ) : (
          <p className="text-muted">Aucune demande d'accord parental n'a encore été envoyée.</p>
        )}

        <form
          className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end"
          onSubmit={(e) => { e.preventDefault(); if (emailParent.trim()) renvoyer.mutate() }}
        >
          <div className="flex-1">
            <Field label="E-mail du parent ou responsable légal" htmlFor="email_parent">
              <Input
                id="email_parent"
                type="email"
                value={emailParent}
                onChange={(e) => setEmailParent(e.target.value)}
                placeholder="parent@exemple.fr"
              />
            </Field>
          </div>
          <Button type="submit" disabled={!emailParent.trim() || renvoyer.isPending}>
            {demande ? 'Renvoyer la demande' : 'Envoyer la demande'}
          </Button>
        </form>
        {renvoyer.isError && (
          <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">
            {renvoyer.error instanceof Error ? renvoyer.error.message : "L'envoi a échoué."}
          </p>
        )}
        {renvoyer.isSuccess && <p className="mt-2 text-sm text-ok">Demande enregistrée.</p>}
      </Card>

      {user && <p className="mt-4 text-sm text-muted">Connecté en tant que {user.prenom} ({user.email}).</p>}
    </div>
  )
}
