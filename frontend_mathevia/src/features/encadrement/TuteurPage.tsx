import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Textarea } from '@/shared/ui/Field'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { dateCourte, STATUT_LIEN_LABELS } from '@/shared/lib/libelles'
import { encadrementApi, TUTEUR_APPRENANTS_KEY, useApprenantsTuteur } from './api'
import { messageErreur } from './messages'

/** Tutorat : l'enseignant suit un élève, même hors de ses classes, avec son accord (H12, C28). */
export function TuteurPage() {
  const qc = useQueryClient()
  const { data: apprenants, isLoading } = useApprenantsTuteur()
  const [email, setEmail] = useState('')
  const [erreurDemande, setErreurDemande] = useState<string>()
  const [selection, setSelection] = useState<string | null>(null)
  const [message, setMessage] = useState('')
  const [erreur, setErreur] = useState<string>()
  const enfant = apprenants?.find((a) => a.id_apprenant === selection)

  const { data: suivi } = useQuery({
    queryKey: ['tuteur', 'suivi', selection],
    queryFn: () => encadrementApi.suiviTuteur(selection!),
    enabled: !!selection && enfant?.statut === 'VERIFIE',
  })
  const { data: orientations } = useQuery({
    queryKey: ['tuteur', 'orientations', selection],
    queryFn: () => encadrementApi.orientationsTuteur(selection!),
    enabled: !!selection,
  })
  const orienter = useMutation({
    mutationFn: () => encadrementApi.orienter(selection!, { message: message.trim() }),
    onSuccess: async () => {
      setMessage('')
      await qc.invalidateQueries({ queryKey: ['tuteur', 'orientations', selection] })
    },
  })
  const actualiser = () => qc.invalidateQueries({ queryKey: TUTEUR_APPRENANTS_KEY })
  const demander = useMutation({ mutationFn: encadrementApi.demanderSuivi, onSuccess: actualiser })
  const arreter = useMutation({
    mutationFn: encadrementApi.arreterSuivi,
    onSuccess: async () => {
      setSelection(null)
      await actualiser()
    },
  })

  async function envoyerDemande() {
    setErreurDemande(undefined)
    if (!email.trim()) return setErreurDemande("Indiquez l'adresse e-mail de l'élève.")
    try {
      await demander.mutateAsync(email.trim())
      setEmail('')
    } catch (e) {
      setErreurDemande(messageErreur(e, 'La demande a échoué.'))
    }
  }

  async function envoyer() {
    setErreur(undefined)
    if (!message.trim()) return setErreur('Écrivez un message.')
    try {
      await orienter.mutateAsync()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'envoi a échoué.")
    }
  }

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Tutorat</h1>
      <p className="mb-4 text-muted">Suivez un élève en particulier et envoyez-lui des conseils. Vous voyez sa progression une fois votre demande acceptée.</p>

      <div className="grid gap-5 lg:grid-cols-[1fr_1.3fr]">
        <Card title="Élèves suivis">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {apprenants?.length === 0 && <p className="text-muted">Aucun élève suivi pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {apprenants?.map((a) => (
              <li key={a.id_apprenant}>
                <button
                  type="button"
                  onClick={() => setSelection(a.id_apprenant)}
                  className={`flex w-full flex-wrap items-center gap-2 rounded-lg border p-3 text-left ${
                    selection === a.id_apprenant ? 'border-brand bg-tint' : 'border-line bg-surface'
                  }`}
                >
                  <span className="flex-1 font-semibold">{a.prenom} {a.nom}</span>
                  <Chip tone={a.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[a.statut]}</Chip>
                </button>
              </li>
            ))}
          </ul>
          <div className="mt-4 flex flex-col gap-2.5 border-t border-line pt-4">
            <Field label="Demander à suivre un élève" htmlFor="tutorat-email" hint="L'élève (ou son parent s'il a moins de 15 ans) accepte depuis son espace.">
              <Input id="tutorat-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="eleve@exemple.fr" />
            </Field>
            {erreurDemande && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreurDemande}</p>}
            <Button size="sm" disabled={demander.isPending} onClick={envoyerDemande}>Envoyer la demande</Button>
          </div>
        </Card>

        <Card title={enfant ? `Suivi de ${enfant.prenom}` : 'Suivi'}>
          {!enfant && <p className="text-muted">Sélectionnez un élève.</p>}
          {enfant && enfant.statut !== 'VERIFIE' && (
            <Notice tone="warn">Le suivi sera visible après acceptation de l’élève (ou de son parent).</Notice>
          )}
          {enfant && enfant.statut === 'VERIFIE' && (
            <>
              {suivi?.notions.length ? (
                <div className="flex flex-col gap-3">
                  {suivi.notions.map((n) => (
                    <div key={n.code}>
                      <div className="flex justify-between text-sm font-semibold">
                        <span>{n.notion}</span>
                        <span>{n.pourcentage} %</span>
                      </div>
                      <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} /></div>
                    </div>
                  ))}
                </div>
              ) : <p className="text-muted">Aucune progression enregistrée.</p>}

              <div className="mt-5">
                <Field label="Conseil à envoyer" htmlFor="orientation-message">
                  <Textarea id="orientation-message" rows={3} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Travaillez les fractions avant le prochain contrôle." />
                </Field>
                {erreur && <p role="alert" className="mt-2 text-sm font-semibold text-danger-ink">{erreur}</p>}
                <Button size="sm" className="mt-2" disabled={orienter.isPending} onClick={envoyer}>Envoyer</Button>
              </div>
            </>
          )}
          {enfant && (
            <Button
              variant="secondary"
              size="sm"
              className="mt-5"
              disabled={arreter.isPending}
              onClick={() => { if (confirm(`Arrêter le suivi de ${enfant.prenom} ?`)) arreter.mutate(enfant.id_apprenant) }}
            >
              {enfant.statut === 'VERIFIE' ? 'Arrêter le suivi' : 'Annuler la demande'}
            </Button>
          )}
        </Card>
      </div>

      {enfant && (
        <Card title="Conseils envoyés" className="mt-5">
          {orientations?.length ? (
            <ul className="flex flex-col gap-2">
              {orientations.map((o) => (
                <li key={o.id_orientation} className="rounded-lg border border-line p-3">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="flex-1">{o.message}</span>
                    <span className="text-sm text-muted">{dateCourte(o.date_orientation)}</span>
                  </div>
                  <p className="mt-1 text-sm text-muted">
                    {o.date_lecture ? 'Lu' : 'Non lu'}
                    {o.titre_ressource ? ` · ressource : ${o.titre_ressource}` : ''}
                  </p>
                </li>
              ))}
            </ul>
          ) : <p className="text-muted">Aucun conseil envoyé.</p>}
        </Card>
      )}

      <p className="mt-4 text-sm text-muted">
        Besoin d’une ressource ? <Link to="/app/ressources">Parcourir le catalogue</Link>.
      </p>
    </>
  )
}
