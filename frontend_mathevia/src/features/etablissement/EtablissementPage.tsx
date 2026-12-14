import { useState } from 'react'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { ProgressBar } from '@/shared/ui/ProgressBar'
import { Field, Input } from '@/shared/ui/Field'
import { dateCourte, STATUT_ABONNEMENT_LABELS } from '@/shared/lib/libelles'
import { usePlaces, usePlacesActions } from './api'

/** Administration d'établissement : places de l'abonnement et rattachement de groupes (C24). */
export function EtablissementPage() {
  const { data, isLoading, error } = usePlaces()
  const { attribuer, liberer, rattacher, detacher } = usePlacesActions()
  const [email, setEmail] = useState('')
  const [groupe, setGroupe] = useState('')
  const [erreur, setErreur] = useState<string>()
  const [message, setMessage] = useState<string>()

  const groupes = [...new Set((data?.places ?? []).map((p) => p.id_groupe).filter(Boolean))] as string[]

  async function ajouterPlace() {
    setErreur(undefined)
    setMessage(undefined)
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email)) return setErreur('Indiquez l’e-mail d’un apprenant.')
    try {
      await attribuer.mutateAsync(email.trim())
      setEmail('')
      setMessage('Place attribuée.')
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'attribution a échoué.")
    }
  }

  async function ajouterGroupe() {
    setErreur(undefined)
    setMessage(undefined)
    if (!groupe.trim()) return setErreur('Indiquez l’identifiant du groupe fourni par l’enseignant.')
    try {
      const bilan = await rattacher.mutateAsync(groupe.trim())
      setGroupe('')
      setMessage(`${bilan.places} place(s) attribuée(s) au groupe.`)
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'Le rattachement a échoué.')
    }
  }

  if (isLoading) return <p className="text-muted" role="status">Chargement…</p>
  if (error) {
    return (
      <Notice tone="warn">
        Aucun abonnement d’établissement n’est actif sur ce compte. Contactez l’administrateur
        pour souscrire une offre établissement.
      </Notice>
    )
  }
  if (!data) return null

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Mon établissement</h1>
      <p className="mb-4 text-muted">
        Attribuez une place à chaque apprenant, individuellement ou en rattachant un groupe entier.
      </p>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <p className="text-sm text-muted">Statut de l’abonnement</p>
          <p className="mt-1"><Chip tone={data.statut === 'ACTIF' ? 'ok' : 'plain'}>{STATUT_ABONNEMENT_LABELS[data.statut]}</Chip></p>
        </Card>
        <Card>
          <p className="text-sm text-muted">Places attribuées</p>
          <p className="text-2xl font-extrabold">{data.attribuees} / {data.nombre_places}</p>
          <div className="mt-2"><ProgressBar value={(data.attribuees / data.nombre_places) * 100} label="Places attribuées" /></div>
        </Card>
        <Card>
          <p className="text-sm text-muted">Groupes rattachés</p>
          <p className="text-2xl font-extrabold">{groupes.length}</p>
        </Card>
      </div>

      {erreur && <p role="alert" className="mt-4 text-sm font-semibold text-danger-ink">{erreur}</p>}
      {message && <Notice tone="ok">{message}</Notice>}

      <div className="mt-5 grid gap-5 lg:grid-cols-[1.4fr_1fr]">
        <Card title="Places">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-line">
                  <th className="py-2 pr-3">Place</th>
                  <th className="py-2 pr-3">Apprenant</th>
                  <th className="py-2 pr-3">Groupe</th>
                  <th className="py-2 pr-3">Attribuée le</th>
                  <th className="py-2">Action</th>
                </tr>
              </thead>
              <tbody>
                {data.places.map((p) => (
                  <tr key={p.numero} className="border-b border-line last:border-0">
                    <td className="py-2 pr-3 font-semibold">{p.numero}</td>
                    <td className="py-2 pr-3">
                      {p.id_utilisateur ? `${p.prenom ?? ''} ${p.nom ?? ''}`.trim() : <span className="text-muted">Libre</span>}
                    </td>
                    <td className="py-2 pr-3 text-muted">{p.id_groupe ?? '—'}</td>
                    <td className="py-2 pr-3 text-muted">{dateCourte(p.date_attribution)}</td>
                    <td className="py-2">
                      {p.id_utilisateur && (
                        <Button size="sm" variant="secondary" disabled={liberer.isPending} onClick={() => liberer.mutate(p.numero)}>
                          Libérer
                        </Button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {data.places.length === 0 && <p className="mt-3 text-muted">Aucune place dans cet abonnement.</p>}
        </Card>

        <div className="flex flex-col gap-5">
          <Card title="Attribuer une place">
            <Field label="E-mail de l’apprenant" htmlFor="place-email">
              <Input id="place-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="apprenant@exemple.fr" />
            </Field>
            <Button size="sm" className="mt-3" disabled={attribuer.isPending} onClick={ajouterPlace}>
              Attribuer
            </Button>
            <p className="mt-2 text-xs text-muted">
              L’apprenant doit déjà posséder un compte. Un dépassement du nombre de places est refusé.
            </p>
          </Card>

          <Card title="Rattacher un groupe">
            <Field label="Identifiant du groupe" htmlFor="groupe-id">
              <Input id="groupe-id" value={groupe} onChange={(e) => setGroupe(e.target.value)} placeholder="UUID fourni par l’enseignant" />
            </Field>
            <Button size="sm" className="mt-3" disabled={rattacher.isPending} onClick={ajouterGroupe}>
              Rattacher
            </Button>
            {groupes.length > 0 && (
              <ul className="mt-3 flex flex-col gap-2">
                {groupes.map((id) => (
                  <li key={id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2">
                    <span className="flex-1 font-mono text-xs">{id}</span>
                    <Button size="sm" variant="secondary" disabled={detacher.isPending} onClick={() => detacher.mutate(id)}>
                      Détacher
                    </Button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </>
  )
}
