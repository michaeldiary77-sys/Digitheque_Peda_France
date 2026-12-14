import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { Field, Input, Select, Textarea } from '@/shared/ui/Field'
import {
  dateCourte,
  dateHeure,
  euros,
  MOTIF_REMBOURSEMENT_LABELS,
  STATUT_LITIGE_LABELS,
  STATUT_PAIEMENT_LABELS,
  STATUT_REMBOURSEMENT_LABELS,
} from '@/shared/lib/libelles'
import type { MotifRemboursement } from '@/shared/api/types'
import { adminApi } from './api'

const FINANCES_KEY = ['admin', 'finances'] as const

/** Onglet « Abonnements et finances » : paiements, remboursements, factures, avoirs, litiges, CGV. */
export function FinancesTab() {
  const qc = useQueryClient()
  const [erreur, setErreur] = useState<string>()
  const [message, setMessage] = useState<string>()
  const { data: offres } = useQuery({ queryKey: ['admin', 'offres'], queryFn: adminApi.offres })
  const { data: abonnements } = useQuery({ queryKey: ['admin', 'abonnements'], queryFn: adminApi.abonnements })
  const { data: paiements } = useQuery({ queryKey: ['admin', 'paiements'], queryFn: adminApi.paiements })
  const { data: remboursements } = useQuery({ queryKey: FINANCES_KEY, queryFn: adminApi.remboursements })
  const { data: factures } = useQuery({ queryKey: ['admin', 'factures'], queryFn: adminApi.factures })
  const { data: avoirs } = useQuery({ queryKey: ['admin', 'avoirs'], queryFn: adminApi.avoirs })
  const { data: litiges } = useQuery({ queryKey: ['admin', 'litiges'], queryFn: adminApi.litiges })
  const { data: cgv } = useQuery({ queryKey: ['admin', 'cgv'], queryFn: adminApi.cgv })

  const [paiementCible, setPaiementCible] = useState<string | null>(null)
  const [montant, setMontant] = useState('')
  const [motif, setMotif] = useState<MotifRemboursement>('GESTE_COMMERCIAL')
  const [commentaire, setCommentaire] = useState('')

  const [versionCgv, setVersionCgv] = useState('')
  const [juriste, setJuriste] = useState('')
  const [dateValidation, setDateValidation] = useState('')
  const [contenuCgv, setContenuCgv] = useState('')

  const invalider = async () => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: FINANCES_KEY }),
      qc.invalidateQueries({ queryKey: ['admin', 'paiements'] }),
      qc.invalidateQueries({ queryKey: ['admin', 'factures'] }),
      qc.invalidateQueries({ queryKey: ['admin', 'avoirs'] }),
      qc.invalidateQueries({ queryKey: ['admin', 'litiges'] }),
      qc.invalidateQueries({ queryKey: ['admin', 'cgv'] }),
      qc.invalidateQueries({ queryKey: ['admin', 'abonnements'] }),
    ])
  }

  const rembourser = useMutation({
    mutationFn: () =>
      adminApi.rembourser(paiementCible!, {
        montant_centimes: montant ? Math.round(Number(montant.replace(',', '.')) * 100) : null,
        motif,
        commentaire: commentaire.trim() || null,
      }),
    onSuccess: async () => {
      setPaiementCible(null)
      setMontant('')
      setCommentaire('')
      setMessage('Remboursement enregistré.')
      await invalider()
    },
  })
  const cloturer = useMutation({
    mutationFn: ({ id, issue }: { id: string; issue: 'GAGNE' | 'PERDU' }) => adminApi.cloturerLitige(id, issue),
    onSuccess: invalider,
  })
  const publierCgv = useMutation({
    mutationFn: () =>
      adminApi.publierCgv({
        version: versionCgv.trim(),
        contenu: contenuCgv.trim(),
        juriste: juriste.trim(),
        date_validation_juridique: new Date(dateValidation).toISOString(),
      }),
    onSuccess: async () => {
      setVersionCgv('')
      setJuriste('')
      setDateValidation('')
      setContenuCgv('')
      setMessage('Nouvelle version des CGV publiée.')
      await invalider()
    },
  })

  async function validerRemboursement() {
    setErreur(undefined)
    setMessage(undefined)
    if (!paiementCible) return
    if (montant && !/^\d+([.,]\d{1,2})?$/.test(montant)) return setErreur('Montant invalide (ex. 12,50).')
    try {
      await rembourser.mutateAsync()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'Le remboursement a échoué.')
    }
  }

  async function validerCgv() {
    setErreur(undefined)
    setMessage(undefined)
    if (!versionCgv.trim() || !juriste.trim() || !dateValidation) return setErreur('Version, juriste et date de validation sont requis.')
    if (contenuCgv.trim().length < 100) return setErreur('Le texte des CGV doit contenir au moins 100 caractères.')
    try {
      await publierCgv.mutateAsync()
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La publication a échoué.')
    }
  }

  return (
    <div className="flex flex-col gap-5">
      {erreur && <p role="alert" className="text-sm font-semibold text-danger-ink">{erreur}</p>}
      {message && <Notice tone="ok">{message}</Notice>}

      <Card title="Offres">
        {offres?.length === 0 && <p className="text-muted">Aucune offre.</p>}
        <ul className="flex flex-col gap-2">
          {offres?.map((o) => (
            <OffreLigne key={o.id_offre} offre={o} onAction={invalider} onErreur={setErreur} />
          ))}
        </ul>
      </Card>

      <Card title="Abonnements">
        {abonnements?.length === 0 && <p className="text-muted">Aucun abonnement.</p>}
        <ul className="flex flex-col gap-2">
          {abonnements?.map((a) => (
            <li key={a.id_abonnement} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5 text-sm">
              <span className="flex-1 font-semibold">{a.libelle_offre}</span>
              <Chip tone={a.statut === 'ACTIF' ? 'ok' : 'plain'}>{a.statut}</Chip>
              <span className="text-muted">{a.prix_affiche} · {a.places_attribuees}/{a.nombre_places} places</span>
              <span className="text-muted">depuis {dateCourte(a.date_souscription)}</span>
            </li>
          ))}
        </ul>
      </Card>

      <Card title="Paiements">
        {paiements?.length === 0 && <p className="text-muted">Aucun paiement.</p>}
        <ul className="flex flex-col gap-2">
          {paiements?.map((p) => (
            <li key={p.id_paiement} className="rounded-lg border border-line p-2.5 text-sm">
              <div className="flex flex-wrap items-center gap-2">
                <span className="flex-1 font-semibold">{p.reference}</span>
                <Chip tone={p.statut === 'REUSSI' ? 'ok' : p.statut === 'REFUSE' ? 'danger' : 'plain'}>
                  {STATUT_PAIEMENT_LABELS[p.statut]}
                </Chip>
                <span className="text-muted">{euros(p.montant_ttc_centimes)}</span>
                <span className="text-muted">{dateHeure(p.date_creation)}</span>
                {p.statut === 'REUSSI' && (
                  <Button size="sm" variant="secondary" onClick={() => setPaiementCible(p.id_paiement)}>
                    Rembourser
                  </Button>
                )}
              </div>
              {paiementCible === p.id_paiement && (
                <div className="mt-2 grid gap-2 rounded-lg bg-tint p-3 sm:grid-cols-3">
                  <Field label="Montant (€, vide = tout)" htmlFor={`montant-${p.id_paiement}`}>
                    <Input id={`montant-${p.id_paiement}`} value={montant} onChange={(e) => setMontant(e.target.value)} placeholder="12,50" />
                  </Field>
                  <Field label="Motif" htmlFor={`motif-${p.id_paiement}`}>
                    <Select id={`motif-${p.id_paiement}`} value={motif} onChange={(e) => setMotif(e.target.value as MotifRemboursement)}>
                      {Object.entries(MOTIF_REMBOURSEMENT_LABELS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
                    </Select>
                  </Field>
                  <Field label="Commentaire" htmlFor={`commentaire-${p.id_paiement}`}>
                    <Input id={`commentaire-${p.id_paiement}`} value={commentaire} onChange={(e) => setCommentaire(e.target.value)} />
                  </Field>
                  <div className="flex gap-2 sm:col-span-3">
                    <Button size="sm" disabled={rembourser.isPending} onClick={validerRemboursement}>Confirmer</Button>
                    <Button size="sm" variant="secondary" onClick={() => setPaiementCible(null)}>Annuler</Button>
                  </div>
                </div>
              )}
            </li>
          ))}
        </ul>
      </Card>

      <div className="grid gap-5 lg:grid-cols-2">
        <Card title="Remboursements">
          {remboursements?.length === 0 && <p className="text-muted">Aucun remboursement.</p>}
          <ul className="flex flex-col gap-2 text-sm">
            {remboursements?.map((r) => (
              <li key={r.id_remboursement} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="flex-1 font-semibold">{r.reference}</span>
                <Chip tone={r.statut === 'REUSSI' ? 'ok' : r.statut === 'REFUSE' ? 'danger' : 'plain'}>
                  {STATUT_REMBOURSEMENT_LABELS[r.statut]}
                </Chip>
                <span className="text-muted">{euros(r.montant_centimes)} · {MOTIF_REMBOURSEMENT_LABELS[r.motif]}</span>
              </li>
            ))}
          </ul>
        </Card>

        <Card title="Factures et avoirs">
          <p className="mb-1 text-sm font-bold">Factures</p>
          {factures?.length === 0 && <p className="text-muted">Aucune facture.</p>}
          <ul className="mb-3 flex flex-col gap-1.5 text-sm">
            {factures?.map((f) => (
              <li key={f.id_facture} className="flex flex-wrap gap-2">
                <span className="font-semibold">{f.numero}</span>
                <span className="text-muted">{dateCourte(f.date_emission)} · {euros(f.montant_ttc_centimes)}</span>
              </li>
            ))}
          </ul>
          <p className="mb-1 text-sm font-bold">Avoirs</p>
          {avoirs?.length === 0 && <p className="text-muted">Aucun avoir.</p>}
          <ul className="flex flex-col gap-1.5 text-sm">
            {avoirs?.map((a) => (
              <li key={a.id_avoir} className="flex flex-wrap gap-2">
                <span className="font-semibold">{a.numero}</span>
                <span className="text-muted">{dateCourte(a.date_emission)} · {euros(a.montant_ttc_centimes)}</span>
              </li>
            ))}
          </ul>
        </Card>
      </div>

      <Card title="Litiges">
        {litiges?.length === 0 && <p className="text-muted">Aucun litige.</p>}
        <ul className="flex flex-col gap-2 text-sm">
          {litiges?.map((l) => (
            <li key={l.id_litige} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
              <span className="flex-1 font-semibold">{l.motif}</span>
              <Chip tone={l.statut === 'OUVERT' ? 'danger' : l.statut === 'GAGNE' ? 'ok' : 'plain'}>
                {STATUT_LITIGE_LABELS[l.statut]}
              </Chip>
              <span className="text-muted">{euros(l.montant_centimes)} · {dateCourte(l.date_ouverture)}</span>
              {l.statut === 'OUVERT' && (
                <>
                  <Button size="sm" disabled={cloturer.isPending} onClick={() => cloturer.mutate({ id: l.id_litige, issue: 'GAGNE' })}>Gagné</Button>
                  <Button size="sm" variant="secondary" disabled={cloturer.isPending} onClick={() => cloturer.mutate({ id: l.id_litige, issue: 'PERDU' })}>Perdu</Button>
                </>
              )}
            </li>
          ))}
        </ul>
      </Card>

      <Card title="Conditions générales de vente">
        {cgv?.length === 0 && <p className="text-muted">Aucune version publiée.</p>}
        <ul className="mb-4 flex flex-col gap-1.5 text-sm">
          {cgv?.map((c) => (
            <li key={c.id_cgv} className="flex flex-wrap gap-2">
              <span className="font-semibold">Version {c.version}</span>
              <span className="text-muted">validée par {c.juriste} le {dateCourte(c.date_validation_juridique)} · publiée le {dateCourte(c.date_publication)}</span>
            </li>
          ))}
        </ul>
        <div className="grid gap-2.5 sm:grid-cols-3">
          <Field label="Version" htmlFor="cgv-version">
            <Input id="cgv-version" value={versionCgv} onChange={(e) => setVersionCgv(e.target.value)} placeholder="2027-01" />
          </Field>
          <Field label="Juriste" htmlFor="cgv-juriste">
            <Input id="cgv-juriste" value={juriste} onChange={(e) => setJuriste(e.target.value)} />
          </Field>
          <Field label="Validation juridique" htmlFor="cgv-date">
            <Input id="cgv-date" type="date" value={dateValidation} onChange={(e) => setDateValidation(e.target.value)} />
          </Field>
          <div className="sm:col-span-3">
            <Field label="Contenu" htmlFor="cgv-contenu">
              <Textarea id="cgv-contenu" rows={6} value={contenuCgv} onChange={(e) => setContenuCgv(e.target.value)} />
            </Field>
          </div>
          <div className="sm:col-span-3">
            <Button size="sm" disabled={publierCgv.isPending} onClick={validerCgv}>Publier la version</Button>
          </div>
        </div>
      </Card>
    </div>
  )
}

function OffreLigne({
  offre,
  onAction,
  onErreur,
}: {
  offre: { id_offre: string; libelle: string; prix_affiche: string; active: boolean; type_titulaire: string; nombre_places: number }
  onAction: () => Promise<void>
  onErreur: (message?: string) => void
}) {
  const basculer = useMutation({
    mutationFn: () => adminApi.basculerOffre(offre.id_offre, offre.active ? 'desactivation' : 'activation'),
    onSuccess: onAction,
  })
  return (
    <li className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5 text-sm">
      <span className="flex-1 font-semibold">{offre.libelle}</span>
      <Chip tone={offre.active ? 'ok' : 'plain'}>{offre.active ? 'Active' : 'Inactive'}</Chip>
      <span className="text-muted">{offre.prix_affiche}</span>
      <Button
        size="sm"
        variant="secondary"
        disabled={basculer.isPending}
        onClick={() => {
          onErreur(undefined)
          basculer.mutate()
        }}
      >
        {offre.active ? 'Désactiver' : 'Activer'}
      </Button>
    </li>
  )
}
