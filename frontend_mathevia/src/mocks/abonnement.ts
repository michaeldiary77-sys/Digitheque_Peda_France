import { http, HttpResponse, delay } from 'msw'
import type {
  AbonnementVue,
  AvoirVue,
  BilanPlaces,
  CGVResume,
  FactureVue,
  LitigeVue,
  MoyenPaiementVue,
  OffreAdministration,
  PaiementVue,
  PlaceVue,
  RemboursementVue,
} from '@/shared/api/types'

// Mocks de la zone 7 (abonnement, paiement) et de l'administration des finances.
// État en mémoire : les actions (souscription, paiement, remboursement…) sont réellement appliquées
// pour que les parcours restent cohérents pendant la session de test.

const jour = 86_400_000
const maintenant = () => new Date().toISOString()
const dansJours = (n: number) => new Date(Date.now() + n * jour).toISOString()

const OFFRES: OffreAdministration[] = [
  {
    id_offre: 'offre-college-mensuel',
    code: 'COLLEGE_MENSUEL',
    libelle: 'Mathévia Collège — mensuel',
    description: 'Accès illimité aux ressources et quiz du collège pour un apprenant.',
    type_titulaire: 'PARTICULIER',
    periodicite: 'MENSUELLE',
    nombre_places: 1,
    prix_ht_centimes: 990,
    taux_tva: '20.00',
    prix_ttc_centimes: 1188,
    prix_affiche: '11,88 € / mois',
    active: true,
    date_creation: '2026-01-05T09:00:00Z',
    date_modification: '2026-01-05T09:00:00Z',
  },
  {
    id_offre: 'offre-college-annuel',
    code: 'COLLEGE_ANNUEL',
    libelle: 'Mathévia Collège — annuel',
    description: 'Deux mois offerts par rapport à la formule mensuelle.',
    type_titulaire: 'PARTICULIER',
    periodicite: 'ANNUELLE',
    nombre_places: 1,
    prix_ht_centimes: 9900,
    taux_tva: '20.00',
    prix_ttc_centimes: 11880,
    prix_affiche: '118,80 € / an',
    active: true,
    date_creation: '2026-01-05T09:00:00Z',
    date_modification: '2026-01-05T09:00:00Z',
  },
  {
    id_offre: 'offre-etablissement',
    code: 'ETABLISSEMENT_30',
    libelle: 'Mathévia Établissement — 30 places',
    description: 'Trente places à attribuer aux apprenants, gestion des groupes incluse.',
    type_titulaire: 'ETABLISSEMENT',
    periodicite: 'ANNUELLE',
    nombre_places: 30,
    prix_ht_centimes: 119000,
    taux_tva: '20.00',
    prix_ttc_centimes: 142800,
    prix_affiche: '1 428,00 € / an',
    active: false,
    date_creation: '2026-02-11T09:00:00Z',
    date_modification: '2026-02-11T09:00:00Z',
  },
]

const CGV: CGVResume[] = [
  {
    id_cgv: 'cgv-2026-01',
    version: '2026-01',
    juriste: 'Maître Lambert',
    date_validation_juridique: '2026-01-02T10:00:00Z',
    date_publication: '2026-01-03T08:00:00Z',
  },
]

const moyens: MoyenPaiementVue[] = [
  {
    id_moyen_paiement: 'carte-demo',
    type_moyen: 'CARTE',
    marque: 'Visa',
    derniers_chiffres: '4242',
    mois_expiration: 8,
    annee_expiration: 2028,
    actif: true,
    date_creation: '2026-11-02T12:00:00Z',
  },
]

const places: PlaceVue[] = Array.from({ length: 30 }, (_, i) => ({
  numero: i + 1,
  id_utilisateur: null,
  nom: null,
  prenom: null,
  id_groupe: null,
  date_attribution: null,
}))

const abonnements: AbonnementVue[] = [
  {
    id_abonnement: 'abo-demo',
    id_offre: 'offre-college-mensuel',
    libelle_offre: 'Mathévia Collège — mensuel',
    statut: 'ACTIF',
    id_souscripteur: 'u-dev',
    id_beneficiaire: null,
    id_etablissement: null,
    periodicite: 'MENSUELLE',
    prix_ht_centimes: 990,
    taux_tva: '20.00',
    prix_ttc_centimes: 1188,
    prix_affiche: '11,88 € / mois',
    nombre_places: 1,
    places_attribuees: 0,
    version_cgv: '2026-01',
    date_acceptation_cgv: '2026-11-02T12:00:00Z',
    date_souscription: '2026-11-02T12:00:00Z',
    date_debut: '2026-11-02T12:00:00Z',
    fin_periode: dansJours(12),
    date_fin_grace: dansJours(42),
    date_fin: null,
    renouvellement_auto: true,
    id_offre_suivante: null,
  },
]

const paiements: PaiementVue[] = [
  {
    id_paiement: 'pay-demo',
    id_abonnement: 'abo-demo',
    id_facture: 'fac-demo',
    statut: 'REUSSI',
    motif: 'PREMIERE_PERIODE',
    montant_ttc_centimes: 1188,
    reference: 'pay_demo_001',
    code_refus: null,
    periode_debut: '2026-11-02T12:00:00Z',
    periode_fin: dansJours(12),
    date_creation: '2026-11-02T12:00:00Z',
    date_reglement: '2026-11-02T12:00:05Z',
  },
]

const factures: FactureVue[] = [
  {
    id_facture: 'fac-demo',
    id_paiement: 'pay-demo',
    id_abonnement: 'abo-demo',
    numero: 'FA-2026-0001',
    date_emission: '2026-11-02T12:00:05Z',
    client: 'Camille Test',
    emetteur: 'Mathévia SAS',
    designation: 'Abonnement Mathévia Collège — mensuel',
    quantite: 1,
    montant_ht_centimes: 990,
    montant_tva_centimes: 198,
    montant_ttc_centimes: 1188,
    taux_tva: '20.00',
    mentions: 'TVA acquittée sur les encaissements.',
  },
]

const avoirs: AvoirVue[] = []
const remboursements: RemboursementVue[] = []
const litiges: LitigeVue[] = []

const trouverAbonnement = (id: string) => abonnements.find((a) => a.id_abonnement === id)
const trouverOffre = (id: string) => OFFRES.find((o) => o.id_offre === id)

function abonnementDepuisOffre(idOffre: string, beneficiaire: string | null): AbonnementVue | null {  const offre = trouverOffre(idOffre)
  if (!offre) return null
  return {
    id_abonnement: `abo-${abonnements.length + 1}`,
    id_offre: offre.id_offre,
    libelle_offre: offre.libelle,
    statut: 'EN_ATTENTE_PAIEMENT',
    id_souscripteur: 'u-dev',
    id_beneficiaire: beneficiaire,
    id_etablissement: null,
    periodicite: offre.periodicite,
    prix_ht_centimes: offre.prix_ht_centimes,
    taux_tva: offre.taux_tva,
    prix_ttc_centimes: offre.prix_ttc_centimes,
    prix_affiche: offre.prix_affiche,
    nombre_places: offre.nombre_places,
    places_attribuees: 0,
    version_cgv: CGV[0]?.version ?? '2026-01',
    date_acceptation_cgv: maintenant(),
    date_souscription: maintenant(),
    date_debut: null,
    fin_periode: null,
    date_fin_grace: null,
    date_fin: null,
    renouvellement_auto: true,
    id_offre_suivante: null,
  }
}

export const abonnementHandlers = [
  // ---- offres, CGV et souscriptions
  http.get('/api/offres', async () => {
    await delay(20)
    const publiques = OFFRES.filter((o) => o.active)
    return HttpResponse.json({
      souscription_ouverte: publiques.length > 0,
      cgv_version: CGV[0]?.version ?? null,
      offres: publiques,
    })
  }),

  http.get('/api/cgv', () => {
    const derniere = CGV[CGV.length - 1]
    if (!derniere) return HttpResponse.json({ detail: 'Aucune CGV publiée.' }, { status: 404 })
    return HttpResponse.json({
      version: derniere.version,
      contenu: `Conditions générales de vente — version ${derniere.version} (texte de démonstration).`,
      date_publication: derniere.date_publication,
      date_validation_juridique: derniere.date_validation_juridique,
    })
  }),

  http.get('/api/souscriptions', async () => {
    await delay(20)
    return HttpResponse.json(abonnements)
  }),

  http.post('/api/souscriptions', async ({ request }) => {
    const b = (await request.json()) as {
      id_offre: string
      id_beneficiaire?: string | null
      cgv_acceptees: boolean
      version_cgv?: string | null
    }
    if (!b.cgv_acceptees) {
      return HttpResponse.json({ detail: 'Les conditions générales doivent être acceptées.' }, { status: 422 })
    }
    const offre = trouverOffre(b.id_offre)
    if (!offre || !offre.active) return HttpResponse.json({ detail: 'Offre indisponible.' }, { status: 404 })
    const a = abonnementDepuisOffre(b.id_offre, b.id_beneficiaire ?? null)
    if (!a) return HttpResponse.json({ detail: 'Offre indisponible.' }, { status: 404 })
    abonnements.push(a)
    return HttpResponse.json(a, { status: 201 })
  }),

  http.post('/api/souscriptions/:id/annulation', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    a.statut = 'ANNULE'
    a.date_fin = maintenant()
    return HttpResponse.json(a)
  }),

  http.post('/api/souscriptions/:id/resiliation', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    a.renouvellement_auto = false
    a.date_fin = a.fin_periode ?? maintenant()
    return HttpResponse.json(a)
  }),

  http.post('/api/souscriptions/:id/resiliation/annulation', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    a.renouvellement_auto = true
    a.date_fin = null
    return HttpResponse.json(a)
  }),

  http.post('/api/souscriptions/:id/changement-offre', async ({ params, request }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    const { id_offre } = (await request.json()) as { id_offre: string }
    if (!trouverOffre(id_offre)) return HttpResponse.json({ detail: 'Offre indisponible.' }, { status: 404 })
    a.id_offre_suivante = id_offre
    return HttpResponse.json(a)
  }),

  http.post('/api/souscriptions/:id/changement-offre/annulation', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    a.id_offre_suivante = null
    return HttpResponse.json(a)
  }),

  http.put('/api/souscriptions/:id/moyen-paiement', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    return HttpResponse.json(a)
  }),

  // ---- paiements et moyens de paiement
  http.get('/api/moyens-paiement', () => HttpResponse.json(moyens)),

  http.post('/api/moyens-paiement', async ({ request }) => {
    const { jeton } = (await request.json()) as { jeton: string }
    if (/^\d{12,}$/.test(jeton.replace(/-/g, ''))) {
      return HttpResponse.json(
        { detail: 'Ne transmettez jamais de numéro de carte : seulement le jeton.' },
        { status: 422 },
      )
    }
    const moyen: MoyenPaiementVue = {
      id_moyen_paiement: `carte-${moyens.length + 1}`,
      type_moyen: 'CARTE',
      marque: 'Visa',
      derniers_chiffres: '4242',
      mois_expiration: 8,
      annee_expiration: 2028,
      actif: true,
      date_creation: maintenant(),
    }
    moyens.push(moyen)
    return HttpResponse.json(moyen, { status: 201 })
  }),

  http.post('/api/moyens-paiement/:id/desactivation', ({ params }) => {
    const moyen = moyens.find((m) => m.id_moyen_paiement === params.id)
    if (!moyen) return HttpResponse.json({ detail: 'Moyen de paiement introuvable.' }, { status: 404 })
    moyen.actif = false
    return HttpResponse.json(moyen)
  }),

  http.post('/api/souscriptions/:id/paiement', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    const paiement: PaiementVue = {
      id_paiement: `pay-${paiements.length + 1}`,
      id_abonnement: a.id_abonnement,
      id_facture: null,
      statut: 'REUSSI',
      motif: a.statut === 'EN_ATTENTE_PAIEMENT' ? 'PREMIERE_PERIODE' : 'RENOUVELLEMENT',
      montant_ttc_centimes: a.prix_ttc_centimes,
      reference: `pay_demo_${String(paiements.length + 1).padStart(3, '0')}`,
      code_refus: null,
      periode_debut: maintenant(),
      periode_fin: dansJours(a.periodicite === 'MENSUELLE' ? 30 : 365),
      date_creation: maintenant(),
      date_reglement: maintenant(),
    }
    paiements.push(paiement)

    const facture: FactureVue = {
      id_facture: `fac-${factures.length + 1}`,
      id_paiement: paiement.id_paiement,
      id_abonnement: a.id_abonnement,
      numero: `FA-2026-${String(factures.length + 1).padStart(4, '0')}`,
      date_emission: maintenant(),
      client: 'Camille Test',
      emetteur: 'Mathévia SAS',
      designation: a.libelle_offre,
      quantite: 1,
      montant_ht_centimes: a.prix_ht_centimes,
      montant_tva_centimes: a.prix_ttc_centimes - a.prix_ht_centimes,
      montant_ttc_centimes: a.prix_ttc_centimes,
      taux_tva: a.taux_tva,
      mentions: 'TVA acquittée sur les encaissements.',
    }
    factures.push(facture)
    paiement.id_facture = facture.id_facture

    a.statut = 'ACTIF'
    a.date_debut = maintenant()
    a.fin_periode = paiement.periode_fin
    a.date_fin_grace = dansJours(a.periodicite === 'MENSUELLE' ? 60 : 395)
    return HttpResponse.json(paiement, { status: 201 })
  }),

  http.get('/api/souscriptions/:id/paiements', ({ params }) => {
    const liste = paiements.filter((p) => p.id_abonnement === params.id)
    return HttpResponse.json(liste)
  }),

  http.post('/api/souscriptions/:id/retractation', ({ params }) => {
    const a = trouverAbonnement(String(params.id))
    if (!a) return HttpResponse.json({ detail: 'Abonnement introuvable.' }, { status: 404 })
    const paiement = paiements.find((p) => p.id_abonnement === a.id_abonnement && p.statut === 'REUSSI')
    if (!paiement) {
      return HttpResponse.json({ detail: 'Aucun paiement remboursable.' }, { status: 409 })
    }
    const remboursement: RemboursementVue = {
      id_remboursement: `remb-${remboursements.length + 1}`,
      id_paiement: paiement.id_paiement,
      id_avoir: null,
      statut: 'REUSSI',
      motif: 'RETRACTATION',
      montant_centimes: paiement.montant_ttc_centimes,
      reference: `remb_demo_${String(remboursements.length + 1).padStart(3, '0')}`,
      code_refus: null,
      commentaire: 'Rétractation exercée depuis l’espace personnel.',
      date_creation: maintenant(),
      date_reglement: maintenant(),
    }
    remboursements.push(remboursement)

    const facture = factures.find((f) => f.id_facture === paiement.id_facture)
    if (facture) {
      const avoir: AvoirVue = {
        id_avoir: `avr-${avoirs.length + 1}`,
        id_remboursement: remboursement.id_remboursement,
        id_facture: facture.id_facture,
        numero: `AV-2026-${String(avoirs.length + 1).padStart(4, '0')}`,
        date_emission: maintenant(),
        client: facture.client,
        emetteur: facture.emetteur,
        designation: `Avoir sur ${facture.numero}`,
        montant_ht_centimes: facture.montant_ht_centimes,
        montant_tva_centimes: facture.montant_tva_centimes,
        montant_ttc_centimes: facture.montant_ttc_centimes,
        taux_tva: facture.taux_tva,
        mentions: 'Remboursement intégral — rétractation.',
      }
      avoirs.push(avoir)
      remboursement.id_avoir = avoir.id_avoir
    }

    a.statut = 'RESILIE'
    a.date_fin = maintenant()
    a.renouvellement_auto = false
    return HttpResponse.json(remboursement)
  }),

  // ---- factures et avoirs (PDF factices, en-tête correct)
  http.get('/api/factures', () => HttpResponse.json(factures)),
  http.get('/api/avoirs', () => HttpResponse.json(avoirs)),
  http.get('/api/factures/:id/pdf', () =>
    new HttpResponse('%PDF-1.4\n% Facture de démonstration (mock Mathévia)\n%%EOF\n', {
      headers: { 'Content-Type': 'application/pdf' },
    }),
  ),
  http.get('/api/avoirs/:id/pdf', () =>
    new HttpResponse('%PDF-1.4\n% Avoir de démonstration (mock Mathévia)\n%%EOF\n', {
      headers: { 'Content-Type': 'application/pdf' },
    }),
  ),

  // ---- établissement : places et rattachement de groupes
  http.get('/api/etablissement/places', () =>
    HttpResponse.json({
      id_abonnement: 'abo-etablissement',
      statut: 'ACTIF',
      nombre_places: places.length,
      attribuees: places.filter((p) => p.id_utilisateur).length,
      places,
    }),
  ),

  http.post('/api/etablissement/places', async ({ request }) => {
    const { email } = (await request.json()) as { email: string }
    const libre = places.find((p) => !p.id_utilisateur)
    if (!libre) return HttpResponse.json({ detail: 'Toutes les places sont attribuées.' }, { status: 409 })
    const nom = email.split('@')[0] ?? 'Apprenant'
    libre.id_utilisateur = `u-${libre.numero}`
    libre.prenom = nom.charAt(0).toUpperCase() + nom.slice(1)
    libre.nom = 'Élève'
    libre.date_attribution = maintenant()
    return HttpResponse.json(libre, { status: 201 })
  }),

  http.delete('/api/etablissement/places/:numero', ({ params }) => {
    const place = places.find((p) => p.numero === Number(params.numero))
    if (!place) return HttpResponse.json({ detail: 'Place introuvable.' }, { status: 404 })
    place.id_utilisateur = null
    place.nom = null
    place.prenom = null
    place.id_groupe = null
    place.date_attribution = null
    return new HttpResponse(null, { status: 204 })
  }),

  http.post('/api/etablissement/groupes', async ({ request }) => {
    const { id_groupe } = (await request.json()) as { id_groupe: string }
    const libres = places.filter((p) => !p.id_utilisateur)
    if (libres.length === 0) return HttpResponse.json({ detail: 'Toutes les places sont attribuées.' }, { status: 409 })
    const aRattacher = Math.min(3, libres.length)
    for (let i = 0; i < aRattacher; i++) {
      const place = libres[i]!
      place.id_utilisateur = `u-groupe-${place.numero}`
      place.prenom = `Apprenant ${place.numero}`
      place.nom = 'Groupe'
      place.id_groupe = id_groupe
      place.date_attribution = maintenant()
    }
    const bilan: BilanPlaces = { places: aRattacher }
    return HttpResponse.json(bilan)
  }),

  http.delete('/api/etablissement/groupes/:idGroupe', ({ params }) => {
    const duGroupe = places.filter((p) => p.id_groupe === params.idGroupe)
    for (const place of duGroupe) {
      place.id_utilisateur = null
      place.nom = null
      place.prenom = null
      place.id_groupe = null
      place.date_attribution = null
    }
    const bilan: BilanPlaces = { places: duGroupe.length }
    return HttpResponse.json(bilan)
  }),

  // ---- administration : offres, abonnements, finances, CGV
  http.get('/api/admin/offres', () => HttpResponse.json(OFFRES)),

  http.post('/api/admin/offres', async ({ request }) => {
    const b = (await request.json()) as Omit<OffreAdministration, 'id_offre' | 'active' | 'date_creation' | 'date_modification' | 'prix_ttc_centimes' | 'prix_affiche'>
    const ttc = Math.round(b.prix_ht_centimes * (1 + Number(b.taux_tva) / 100))
    const offre: OffreAdministration = {
      ...b,
      id_offre: `offre-${OFFRES.length + 1}`,
      prix_ttc_centimes: ttc,
      prix_affiche: `${(ttc / 100).toFixed(2).replace('.', ',')} €`,
      active: false,
      date_creation: maintenant(),
      date_modification: maintenant(),
    }
    OFFRES.push(offre)
    return HttpResponse.json(offre, { status: 201 })
  }),

  http.post('/api/admin/offres/:id/:action', ({ params }) => {
    const offre = trouverOffre(String(params.id))
    if (!offre) return HttpResponse.json({ detail: 'Offre introuvable.' }, { status: 404 })
    offre.active = params.action === 'activation'
    offre.date_modification = maintenant()
    return HttpResponse.json(offre)
  }),

  http.get('/api/admin/abonnements', () => HttpResponse.json(abonnements)),
  http.get('/api/admin/paiements', () => HttpResponse.json(paiements)),
  http.get('/api/admin/factures', () => HttpResponse.json(factures)),
  http.get('/api/admin/remboursements', () => HttpResponse.json(remboursements)),
  http.get('/api/admin/avoirs', () => HttpResponse.json(avoirs)),
  http.get('/api/admin/litiges', () => HttpResponse.json(litiges)),
  http.get('/api/admin/cgv', () => HttpResponse.json(CGV)),

  http.post('/api/admin/paiements/:id/remboursement', async ({ params, request }) => {
    const paiement = paiements.find((p) => p.id_paiement === params.id)
    if (!paiement) return HttpResponse.json({ detail: 'Paiement introuvable.' }, { status: 404 })
    const b = (await request.json()) as {
      montant_centimes?: number | null
      motif: RemboursementVue['motif']
      commentaire?: string | null
    }
    const remboursement: RemboursementVue = {
      id_remboursement: `remb-${remboursements.length + 1}`,
      id_paiement: paiement.id_paiement,
      id_avoir: null,
      statut: 'REUSSI',
      motif: b.motif,
      montant_centimes: b.montant_centimes ?? paiement.montant_ttc_centimes,
      reference: `remb_demo_${String(remboursements.length + 1).padStart(3, '0')}`,
      code_refus: null,
      commentaire: b.commentaire ?? null,
      date_creation: maintenant(),
      date_reglement: maintenant(),
    }
    remboursements.push(remboursement)
    return HttpResponse.json(remboursement, { status: 201 })
  }),

  http.post('/api/admin/litiges', async ({ request }) => {
    const b = (await request.json()) as {
      id_paiement: string
      reference_prestataire: string
      motif: string
      montant_centimes: number
    }
    const litige: LitigeVue = {
      id_litige: `litige-${litiges.length + 1}`,
      id_paiement: b.id_paiement,
      montant_centimes: b.montant_centimes,
      motif: b.motif,
      reference_prestataire: b.reference_prestataire,
      statut: 'OUVERT',
      date_ouverture: maintenant(),
      date_cloture: null,
    }
    litiges.push(litige)
    return HttpResponse.json(litige, { status: 201 })
  }),

  http.post('/api/admin/litiges/:id/cloture', async ({ params, request }) => {
    const litige = litiges.find((l) => l.id_litige === params.id)
    if (!litige) return HttpResponse.json({ detail: 'Litige introuvable.' }, { status: 404 })
    const { issue } = (await request.json()) as { issue: 'GAGNE' | 'PERDU' }
    litige.statut = issue
    litige.date_cloture = maintenant()
    return HttpResponse.json(litige)
  }),

  http.post('/api/admin/cgv', async ({ request }) => {
    const b = (await request.json()) as {
      version: string
      contenu: string
      juriste: string
      date_validation_juridique: string
    }
    const cgv: CGVResume = {
      id_cgv: `cgv-${b.version}`,
      version: b.version,
      juriste: b.juriste,
      date_validation_juridique: b.date_validation_juridique,
      date_publication: maintenant(),
    }
    CGV.push(cgv)
    return HttpResponse.json(cgv, { status: 201 })
  }),
]
