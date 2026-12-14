import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Button } from '@/shared/ui/Button'
import { Card } from '@/shared/ui/Card'
import { Chip } from '@/shared/ui/Chip'
import { Notice } from '@/shared/ui/Notice'
import { CheckboxCard, Field, Input, Select } from '@/shared/ui/Field'
import { useSession } from '@/features/auth/useSession'
import { familleApi } from '@/features/famille/api'
import {
  dateCourte,
  euros,
  PERIODICITE_LABELS,
  STATUT_ABONNEMENT_LABELS,
} from '@/shared/lib/libelles'
import type { AbonnementVue } from '@/shared/api/types'
import {
  abonnementApi,
  useAvoirs,
  useCGV,
  useCatalogueOffres,
  useFactures,
  useInvaliderAbonnement,
  useMesAbonnements,
  useMoyensPaiement,
} from './api'

const tonAbonnement = (statut: AbonnementVue['statut']) =>
  statut === 'ACTIF' ? 'ok' : statut === 'SUSPENDU' || statut === 'RESILIE' ? 'danger' : 'plain'

export function AbonnementPage() {
  const { data: user } = useSession()
  const { data: abonnements, isLoading } = useMesAbonnements()
  const { data: moyens } = useMoyensPaiement()
  const { data: factures } = useFactures()
  const { data: avoirs } = useAvoirs()
  const { data: catalogue } = useCatalogueOffres()
  const { data: cgv } = useCGV()
  const invalider = useInvaliderAbonnement()

  const [choixOffre, setChoixOffre] = useState('')
  const [accepteCgv, setAccepteCgv] = useState(false)
  const [beneficiaire, setBeneficiaire] = useState('')
  const [jeton, setJeton] = useState('')
  const [erreur, setErreur] = useState<string>()
  const [message, setMessage] = useState<string>()

  const { data: enfants } = useQuery({
    queryKey: ['parent', 'enfants'],
    queryFn: familleApi.enfants,
    enabled: user?.role === 'PARENT',
  })
  const enfantsVerifies = (enfants ?? []).filter((e) => e.statut === 'VERIFIE')

  const souscrire = useMutation({
    mutationFn: abonnementApi.souscrire,
    onSuccess: async () => {
      setMessage('Votre souscription est enregistrée, il reste à régler la première période.')
      setChoixOffre('')
      setAccepteCgv(false)
      await invalider()
    },
  })

  async function lancerSouscription() {
    setErreur(undefined)
    setMessage(undefined)
    if (!choixOffre) return setErreur('Choisissez une offre.')
    if (!accepteCgv) return setErreur('Vous devez accepter les conditions générales de vente.')
    try {
      await souscrire.mutateAsync({
        id_offre: choixOffre,
        id_beneficiaire: user?.role === 'PARENT' && beneficiaire ? beneficiaire : null,
        cgv_acceptees: true,
        version_cgv: catalogue?.cgv_version ?? cgv?.version ?? null,
      })
    } catch (e) {
      setErreur(e instanceof Error ? e.message : 'La souscription a échoué.')
    }
  }

  const ajouterMoyen = useMutation({
    mutationFn: abonnementApi.ajouterMoyen,
    onSuccess: async () => {
      setJeton('')
      setMessage('Carte enregistrée.')
      await invalider()
    },
  })

  async function enregistrerCarte() {
    setErreur(undefined)
    setMessage(undefined)
    if (jeton.trim().length < 6) return setErreur('Le jeton du prestataire est requis.')
    try {
      await ajouterMoyen.mutateAsync(jeton.trim())
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "L'enregistrement de la carte a échoué.")
    }
  }

  const cartesActives = (moyens ?? []).filter((m) => m.actif)
  const offreCourante = catalogue?.offres.find((o) => o.id_offre === choixOffre)

  return (
    <>
      <h1 className="mb-1 text-[32px] font-extrabold">Mon abonnement</h1>
      <p className="mb-4 text-muted">
        Gérez votre formule, votre moyen de paiement et téléchargez vos factures.
      </p>

      {erreur && <p role="alert" className="mb-3 text-sm font-semibold text-danger-ink">{erreur}</p>}
      {message && <Notice tone="ok">{message}</Notice>}

      {isLoading && <p className="mt-4 text-muted" role="status">Chargement…</p>}

      <div className="mt-4 flex flex-col gap-5">
        {abonnements?.map((a) => (
          <AbonnementCarte key={a.id_abonnement} abonnement={a} cartes={cartesActives} offres={catalogue?.offres ?? []} onErreur={setErreur} />
        ))}
        {!isLoading && abonnements?.length === 0 && (
          <Card title="Aucun abonnement">
            <p className="text-muted">Vous n’avez pas encore de formule. Choisissez une offre ci-dessous.</p>
          </Card>
        )}
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-[1.1fr_1fr]">
        <Card title="Souscrire à une offre">
          {!catalogue?.souscription_ouverte && (
            <Notice tone="warn">Les souscriptions ne sont pas ouvertes pour le moment.</Notice>
          )}
          <div className="mt-3 flex flex-col gap-3">
            <Field label="Offre" htmlFor="offre-choisie">
              <Select id="offre-choisie" value={choixOffre} onChange={(e) => setChoixOffre(e.target.value)}>
                <option value="">Choisir une offre…</option>
                {catalogue?.offres.map((o) => (
                  <option key={o.id_offre} value={o.id_offre}>
                    {o.libelle} — {o.prix_affiche}
                  </option>
                ))}
              </Select>
            </Field>
            {offreCourante && (
              <p className="text-sm text-muted">
                {offreCourante.description ?? ''} · {PERIODICITE_LABELS[offreCourante.periodicite]}
                {offreCourante.nombre_places > 1 ? ` · ${offreCourante.nombre_places} places` : ''}
              </p>
            )}
            {user?.role === 'PARENT' && enfantsVerifies.length > 0 && (
              <Field label="Bénéficiaire (facultatif)" htmlFor="offre-beneficiaire">
                <Select id="offre-beneficiaire" value={beneficiaire} onChange={(e) => setBeneficiaire(e.target.value)}>
                  <option value="">Mon compte</option>
                  {enfantsVerifies.map((e) => (
                    <option key={e.id_enfant} value={e.id_enfant}>{e.prenom} {e.nom}</option>
                  ))}
                </Select>
              </Field>
            )}
            <CheckboxCard checked={accepteCgv} onChange={(e) => setAccepteCgv(e.target.checked)}>
              J’accepte les conditions générales de vente{cgv?.version ? ` (version ${cgv.version})` : ''}.
            </CheckboxCard>
            <Button disabled={souscrire.isPending || !catalogue?.souscription_ouverte} onClick={lancerSouscription}>
              Souscrire
            </Button>
          </div>
        </Card>

        <Card title="Mes cartes">
          {moyens?.length === 0 && <p className="text-muted">Aucune carte enregistrée.</p>}
          <ul className="flex flex-col gap-2">
            {moyens?.map((m) => (
              <li key={m.id_moyen_paiement} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="flex-1 font-semibold">{m.marque} •••• {m.derniers_chiffres}</span>
                <span className="text-sm text-muted">expire {String(m.mois_expiration).padStart(2, '0')}/{m.annee_expiration}</span>
                <Chip tone={m.actif ? 'ok' : 'plain'}>{m.actif ? 'Active' : 'Désactivée'}</Chip>
              </li>
            ))}
          </ul>
          <div className="mt-3 flex flex-col gap-2">
            <Field label="Jeton du prestataire de paiement" htmlFor="jeton-carte">
              <Input id="jeton-carte" value={jeton} onChange={(e) => setJeton(e.target.value)} placeholder="tok_demo_carte" />
            </Field>
            <p className="text-xs text-muted">
              Le numéro de carte ne transite jamais par Mathévia : seul le jeton fourni par le
              prestataire est enregistré. En développement, utilisez un jeton de test.
            </p>
            <Button size="sm" variant="secondary" disabled={ajouterMoyen.isPending} onClick={enregistrerCarte}>
              Enregistrer la carte
            </Button>
          </div>
        </Card>
      </div>

      <div className="mt-5 grid gap-5 lg:grid-cols-2">
        <Card title="Factures">
          {factures?.length === 0 && <p className="text-muted">Aucune facture.</p>}
          <ul className="flex flex-col gap-2">
            {factures?.map((f) => (
              <li key={f.id_facture} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="flex-1 font-semibold">{f.numero}</span>
                <span className="text-sm text-muted">{dateCourte(f.date_emission)} · {euros(f.montant_ttc_centimes)}</span>
                <Button size="sm" variant="secondary" onClick={() => abonnementApi.facturePdf(f.id_facture, f.numero)}>
                  PDF
                </Button>
              </li>
            ))}
          </ul>
        </Card>
        <Card title="Avoirs">
          {avoirs?.length === 0 && <p className="text-muted">Aucun avoir.</p>}
          <ul className="flex flex-col gap-2">
            {avoirs?.map((a) => (
              <li key={a.id_avoir} className="flex flex-wrap items-center gap-2 rounded-lg border border-line p-2.5">
                <span className="flex-1 font-semibold">{a.numero}</span>
                <span className="text-sm text-muted">{dateCourte(a.date_emission)} · {euros(a.montant_ttc_centimes)}</span>
                <Button size="sm" variant="secondary" onClick={() => abonnementApi.avoirPdf(a.id_avoir, a.numero)}>
                  PDF
                </Button>
              </li>
            ))}
          </ul>
        </Card>
      </div>
    </>
  )
}

function AbonnementCarte({
  abonnement,
  cartes,
  offres,
  onErreur,
}: {
  abonnement: AbonnementVue
  cartes: { id_moyen_paiement: string; marque: string; derniers_chiffres: string }[]
  offres: { id_offre: string; libelle: string; prix_affiche: string }[]
  onErreur: (message?: string) => void
}) {
  const invalider = useInvaliderAbonnement()
  const [carte, setCarte] = useState(cartes[0]?.id_moyen_paiement ?? '')
  const [offreSuivante, setOffreSuivante] = useState('')
  const [carteRenouvellement, setCarteRenouvellement] = useState(cartes[0]?.id_moyen_paiement ?? '')

  const payer = useMutation({
    mutationFn: () => abonnementApi.payer(abonnement.id_abonnement, carte),
    onSuccess: async () => { await invalider() },
  })
  const resilier = useMutation({
    mutationFn: () => abonnementApi.resilier(abonnement.id_abonnement),
    onSuccess: invalider,
  })
  const annulerResiliation = useMutation({
    mutationFn: () => abonnementApi.annulerResiliation(abonnement.id_abonnement),
    onSuccess: invalider,
  })
  const changerOffre = useMutation({
    mutationFn: () => abonnementApi.changerOffre(abonnement.id_abonnement, offreSuivante),
    onSuccess: invalider,
  })
  const annulerChangement = useMutation({
    mutationFn: () => abonnementApi.annulerChangementOffre(abonnement.id_abonnement),
    onSuccess: invalider,
  })
  const changerMoyen = useMutation({
    mutationFn: () => abonnementApi.changerMoyen(abonnement.id_abonnement, carteRenouvellement),
    onSuccess: invalider,
  })
  const annulerSouscription = useMutation({
    mutationFn: () => abonnementApi.annulerSouscription(abonnement.id_abonnement),
    onSuccess: invalider,
  })
  const retracter = useMutation({
    mutationFn: () => abonnementApi.retracter(abonnement.id_abonnement),
    onSuccess: invalider,
  })

  async function payerMaintenant() {
    onErreur(undefined)
    try {
      await payer.mutateAsync()
    } catch (e) {
      onErreur(e instanceof Error ? e.message : 'Le paiement a échoué.')
    }
  }

  return (
    <Card title={abonnement.libelle_offre}>
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone={tonAbonnement(abonnement.statut)}>{STATUT_ABONNEMENT_LABELS[abonnement.statut]}</Chip>
        <span className="font-semibold">{abonnement.prix_affiche}</span>
        <span className="text-sm text-muted">
          {PERIODICITE_LABELS[abonnement.periodicite]} · souscrit le {dateCourte(abonnement.date_souscription)}
        </span>
        {abonnement.nombre_places > 1 && (
          <span className="text-sm text-muted">
            {abonnement.places_attribuees}/{abonnement.nombre_places} places attribuées
          </span>
        )}
      </div>
      <p className="mt-2 text-sm text-muted">
        Période en cours : {dateCourte(abonnement.date_debut)} → {dateCourte(abonnement.fin_periode)}
        {abonnement.date_fin_grace ? ` · fin de grâce ${dateCourte(abonnement.date_fin_grace)}` : ''}
        {abonnement.date_fin ? ` · fin ${dateCourte(abonnement.date_fin)}` : ''}
        {abonnement.renouvellement_auto ? ' · renouvellement automatique' : ' · ne se renouvelle pas'}
      </p>
      {abonnement.id_offre_suivante && (
        <Notice tone="info">
          Changement d’offre prévu à la prochaine échéance.
        </Notice>
      )}

      {abonnement.statut === 'EN_ATTENTE_PAIEMENT' && (
        <div className="mt-3 flex flex-wrap items-end gap-2">
          <div className="min-w-[220px] flex-1">
            <Field label="Carte à débiter" htmlFor={`carte-${abonnement.id_abonnement}`}>
              <Select id={`carte-${abonnement.id_abonnement}`} value={carte} onChange={(e) => setCarte(e.target.value)}>
                <option value="">Choisir une carte…</option>
                {cartes.map((c) => (
                  <option key={c.id_moyen_paiement} value={c.id_moyen_paiement}>{c.marque} •••• {c.derniers_chiffres}</option>
                ))}
              </Select>
            </Field>
          </div>
          <Button size="sm" disabled={payer.isPending || !carte} onClick={payerMaintenant}>Payer la première période</Button>
          <Button
            size="sm"
            variant="secondary"
            disabled={annulerSouscription.isPending}
            onClick={() => { if (confirm('Annuler cette souscription ?')) annulerSouscription.mutate() }}
          >
            Annuler la souscription
          </Button>
        </div>
      )}

      {(abonnement.statut === 'ACTIF' || abonnement.statut === 'SUSPENDU') && (
        <div className="mt-4 flex flex-col gap-3 border-t border-line pt-3">
          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-[220px] flex-1">
              <Field label="Changer d’offre à l’échéance" htmlFor={`offre-${abonnement.id_abonnement}`}>
                <Select id={`offre-${abonnement.id_abonnement}`} value={offreSuivante} onChange={(e) => setOffreSuivante(e.target.value)}>
                  <option value="">Choisir une offre…</option>
                  {offres.filter((o) => o.id_offre !== abonnement.id_offre).map((o) => (
                    <option key={o.id_offre} value={o.id_offre}>{o.libelle} — {o.prix_affiche}</option>
                  ))}
                </Select>
              </Field>
            </div>
            <Button size="sm" variant="secondary" disabled={changerOffre.isPending || !offreSuivante} onClick={() => changerOffre.mutate()}>
              Programmer
            </Button>
            {abonnement.id_offre_suivante && (
              <Button size="sm" variant="secondary" disabled={annulerChangement.isPending} onClick={() => annulerChangement.mutate()}>
                Renoncer au changement
              </Button>
            )}
          </div>

          <div className="flex flex-wrap items-end gap-2">
            <div className="min-w-[220px] flex-1">
              <Field label="Carte des renouvellements" htmlFor={`renouv-${abonnement.id_abonnement}`}>
                <Select id={`renouv-${abonnement.id_abonnement}`} value={carteRenouvellement} onChange={(e) => setCarteRenouvellement(e.target.value)}>
                  <option value="">Choisir une carte…</option>
                  {cartes.map((c) => (
                    <option key={c.id_moyen_paiement} value={c.id_moyen_paiement}>{c.marque} •••• {c.derniers_chiffres}</option>
                  ))}
                </Select>
              </Field>
            </div>
            <Button size="sm" variant="secondary" disabled={changerMoyen.isPending || !carteRenouvellement} onClick={() => changerMoyen.mutate()}>
              Utiliser cette carte
            </Button>
          </div>

          <div className="flex flex-wrap gap-2">
            {abonnement.renouvellement_auto ? (
              <Button size="sm" variant="secondary" disabled={resilier.isPending} onClick={() => { if (confirm('Résilier ? L’accès reste ouvert jusqu’à l’échéance.')) resilier.mutate() }}>
                Résilier
              </Button>
            ) : (
              <Button size="sm" disabled={annulerResiliation.isPending} onClick={() => annulerResiliation.mutate()}>
                Annuler la résiliation
              </Button>
            )}
            {abonnement.statut === 'ACTIF' && (
              <Button
                size="sm"
                variant="secondary"
                disabled={retracter.isPending}
                onClick={() => { if (confirm('Exercer votre droit de rétractation ? Le remboursement est intégral.')) retracter.mutate() }}
              >
                Me rétracter
              </Button>
            )}
          </div>
        </div>
      )}

      {abonnement.statut === 'RESILIE' && abonnement.date_fin && (
        <p className="mt-2 text-sm text-muted">Abonnement terminé le {dateCourte(abonnement.date_fin)}.</p>
      )}
    </Card>
  )
}
