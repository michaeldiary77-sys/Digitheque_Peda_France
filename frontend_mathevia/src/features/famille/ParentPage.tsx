import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { CheckboxCard, Field, Input, Select } from '@/shared/ui/Field'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { dateCourte, LIEN_PARENTE_LABELS, STATUT_LIEN_LABELS } from '@/shared/lib/libelles'
import type { LienParente } from '@/shared/api/types'
import { familleApi, useDeclarerEnfant, useEnfants } from './api'

const LIENS: LienParente[] = ['MERE', 'PERE', 'TUTEUR_LEGAL', 'AUTRE_RESPONSABLE']

/** Espace parent : enfants rattachés, progression et demandes des tuteurs (C19, H12). */
export function ParentPage() {
  const { data: enfants, isLoading } = useEnfants()
  const declarer = useDeclarerEnfant()
  const qc = useQueryClient()
  const [selection, setSelection] = useState<string | null>(null)
  const [email, setEmail] = useState('')
  const [lien, setLien] = useState<LienParente>('MERE')
  const [attestation, setAttestation] = useState(false)
  const [erreur, setErreur] = useState<string>()
  const enfant = enfants?.find((e) => e.id_enfant === selection)

  const { data: progression } = useQuery({
    queryKey: ['parent', 'progression', selection],
    queryFn: () => familleApi.progressionEnfant(selection!),
    enabled: !!selection && enfant?.statut === 'VERIFIE',
    retry: false,
  })
  const { data: tuteurs } = useQuery({
    queryKey: ['parent', 'tuteurs', selection],
    queryFn: () => familleApi.tuteursEnfant(selection!),
    enabled: !!selection,
  })

  const accepter = useMutation({
    mutationFn: familleApi.accepterTuteur,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['parent', 'tuteurs', selection] }),
  })
  const refuser = useMutation({
    mutationFn: familleApi.refuserTuteur,
    onSuccess: () => qc.invalidateQueries({ queryKey: ['parent', 'tuteurs', selection] }),
  })

  async function ajouter() {
    setErreur(undefined)
    if (!attestation) return setErreur("L'attestation d'autorité parentale est obligatoire.")
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return setErreur('Indiquez une adresse e-mail valide.')
    try {
      await declarer.mutateAsync({
        email: email.trim(),
        lien_parente: lien,
        attestation_autorite_parentale: attestation,
      })
      setEmail('')
      setAttestation(false)
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'ajout a échoué.")
    }
  }

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Mes enfants</h1>
      <p className="mb-4 text-muted">Suivez la progression de vos enfants et gérez les demandes de tuteurs.</p>

      <div className="grid gap-5 lg:grid-cols-[1fr_1.2fr]">
        <Card title="Enfants rattachés">
          {isLoading && <p className="text-muted" role="status">Chargement…</p>}
          {enfants?.length === 0 && <p className="text-muted">Aucun enfant rattaché pour le moment.</p>}
          <ul className="flex flex-col gap-2.5">
            {enfants?.map((e) => (
              <li key={e.id_enfant}>
                <button
                  type="button"
                  onClick={() => setSelection(e.id_enfant)}
                  className={`flex w-full flex-wrap items-center gap-2 rounded-lg border p-3 text-left ${
                    selection === e.id_enfant ? 'border-brand bg-tint' : 'border-line bg-surface'
                  }`}
                >
                  <span className="flex-1 font-semibold">{e.prenom} {e.nom}</span>
                  <Chip tone={e.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[e.statut]}</Chip>
                  <span className="text-sm text-muted">{LIEN_PARENTE_LABELS[e.lien_parente]}</span>
                </button>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Déclarer un enfant">
          <div className="flex flex-col gap-3">
            <Field label="Adresse e-mail de l’enfant" htmlFor="enfant-email">
              <Input id="enfant-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="enfant@exemple.fr" />
            </Field>
            <Field label="Lien de parenté" htmlFor="enfant-lien">
              <Select id="enfant-lien" value={lien} onChange={(e) => setLien(e.target.value as LienParente)}>
                {LIENS.map((l) => <option key={l} value={l}>{LIEN_PARENTE_LABELS[l]}</option>)}
              </Select>
            </Field>
            <CheckboxCard checked={attestation} onChange={(e) => setAttestation(e.target.checked)}>
              J’atteste disposer de l’autorité parentale sur cet enfant.
            </CheckboxCard>
            {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
            <Button disabled={declarer.isPending} onClick={ajouter}>Déclarer</Button>
            <Notice>Le lien reste « en attente » tant que l’enfant (ou son compte) ne l’a pas confirmé.</Notice>
          </div>
        </Card>
      </div>

      {enfant && (
        <div className="mt-5 grid gap-5 lg:grid-cols-[1.2fr_1fr]">
          <Card title={`Progression de ${enfant.prenom}`}>
            {enfant.statut !== 'VERIFIE' ? (
              <Notice tone="warn">La progression sera visible dès que le lien sera vérifié.</Notice>
            ) : (
              <>
                {progression ? (
                  <>
                    <p className="mb-3 text-sm text-muted">
                      {progression.quiz_termines} quiz terminé{progression.quiz_termines > 1 ? 's' : ''}
                      {progression.pourcentage !== null ? ` · ${progression.pourcentage} % de réussite` : ''}
                    </p>
                    <div className="flex flex-col gap-3">
                      {progression.notions.length === 0 && <p className="text-muted">Aucune notion travaillée.</p>}
                      {progression.notions.map((n) => (
                        <div key={n.code}>
                          <div className="flex justify-between text-sm font-semibold">
                            <span>{n.notion}</span>
                            <span>{n.pourcentage} %</span>
                          </div>
                          <div className="mt-1.5"><ProgressBar value={n.pourcentage} label={n.notion} /></div>
                        </div>
                      ))}
                    </div>
                  </>
                ) : (
                  <p className="text-muted">Chargement…</p>
                )}
              </>
            )}
          </Card>

          <Card title="Tuteurs de cet enfant">
            {tuteurs?.length ? (
              <ul className="flex flex-col gap-2.5">
                {tuteurs.map((t) => (
                  <li key={t.id_rattachement} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-3">
                    <span className="flex-1 font-semibold">{t.prenom} {t.nom}</span>
                    <Chip tone={t.statut === 'VERIFIE' ? 'ok' : 'plain'}>{STATUT_LIEN_LABELS[t.statut]}</Chip>
                    {t.statut === 'EN_ATTENTE' && (
                      <>
                        <Button size="sm" disabled={accepter.isPending} onClick={() => accepter.mutate(t.id_rattachement)}>Accepter</Button>
                        <Button variant="secondary" size="sm" disabled={refuser.isPending} onClick={() => refuser.mutate(t.id_rattachement)}>Refuser</Button>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-muted">Aucun tuteur ne suit cet enfant.</p>
            )}
            {enfant.statut === 'VERIFIE' && progression?.affectations.length ? (
              <div className="mt-4">
                <p className="mb-2 font-semibold">Travail donné</p>
                <ul className="flex flex-col gap-1.5 text-sm">
                  {progression.affectations.map((a) => (
                    <li key={a.id_affectation} className="flex justify-between gap-2">
                      <span>{a.titre}</span>
                      <span className="text-muted">{a.statut.replaceAll('_', ' ').toLowerCase()}</span>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
            {enfant.statut === 'VERIFIE' && (
              <p className="mt-3 text-sm text-muted">Vérifié le {dateCourte(enfant.date_verification)}.</p>
            )}
          </Card>
        </div>
      )}

      {!enfant && enfants?.length ? (
        <p className="mt-4 text-muted">Sélectionnez un enfant pour voir sa progression.</p>
      ) : null}
    </>
  )
}
