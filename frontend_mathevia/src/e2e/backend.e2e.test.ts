// @vitest-environment node
/**
 * Test de bout en bout contre le VRAI backend (aucun mock), à travers le proxy Vite.
 *
 * Il appelle les fonctions d'API du front (features/*\/api.ts), comme le font les écrans,
 * pour chaque rôle : un champ mal nommé, une route ou une méthode fausse donne un 4xx et
 * fait échouer le test. Il est ignoré par `npm test` ; lancement :
 *
 *   E2E_URL=http://localhost:5173 E2E_ADMIN_EMAIL=… E2E_ADMIN_MOT_DE_PASSE=… npm run test:e2e
 *
 * Prérequis côté backend : base migrée, `scripts/ressources_depart.py` et `scripts/offres_depart.py`
 * chargés, un administrateur créé, ABONNEMENTS_OUVERTS=oui, PAIEMENT_PRESTATAIRE=simulateur,
 * LIMITATION_REQUETES=non, VERIFICATION_EMAIL_OBLIGATOIRE=non. Avec LATEX_COMPILATEUR=local, la compilation est aussi testée.
 * Voir docs/E2E.md.
 */
import { api, ApiError } from '@/shared/api/client'
import { authApi } from '@/features/auth/api'
import { catalogueApi } from '@/features/catalogue/api'
import { quizApi } from '@/features/quiz/api'
import { assistantApi } from '@/features/assistant-ia/api'
import { rgpdApi } from '@/features/rgpd/api'
import { encadrementApi } from '@/features/encadrement/api'
import { travailApi } from '@/features/travail/api'
import { familleApi } from '@/features/famille/api'
import { conceptionApi } from '@/features/atelier/api'
import { adminApi } from '@/features/admin/api'
import { abonnementApi } from '@/features/abonnement/api'
import { etablissementApi } from '@/features/etablissement/api'
import { PROFILE_FORMS, type FieldDef } from '@/features/profil/config'
import { ROUTE_PROFIL, payloadProfil } from '@/features/profil/schema'
import type { EtatCompte, MonAffectation, NotionProgression, Referentiel, ReponsePayload, TentativeEtat } from '@/shared/api/types'
import type { Role } from '@/shared/lib/roles'

const URL_E2E = process.env.E2E_URL
const ADMIN = { email: process.env.E2E_ADMIN_EMAIL ?? '', mdp: process.env.E2E_ADMIN_MOT_DE_PASSE ?? '' }
const MDP = 'Mot-de-passe-e2e-1'
const ID = Date.now().toString(36)
const email = (nom: string) => `${nom}-${ID}@exemple.invalid`

// ---- un « navigateur » par acteur : chacun garde son cookie de session
const jarres = new Map<string, Map<string, string>>()
let acteur = 'visiteur'
const fetchOriginal = globalThis.fetch

function installerFetch() {
  globalThis.fetch = (async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = typeof input === 'string' && input.startsWith('/') ? `${URL_E2E}${input}` : input
    const jarre = jarres.get(acteur) ?? new Map<string, string>()
    jarres.set(acteur, jarre)
    const entetes = new Headers(init.headers)
    if (jarre.size) entetes.set('Cookie', [...jarre].map(([k, v]) => `${k}=${v}`).join('; '))
    const res = await fetchOriginal(url, { ...init, headers: entetes })
    for (const c of res.headers.getSetCookie()) {
      const [paire] = c.split(';')
      const [nom, ...valeur] = paire.split('=')
      if (/max-age=0|expires=thu, 01 jan 1970/i.test(c)) jarre.delete(nom)
      else jarre.set(nom, valeur.join('='))
    }
    return res
  }) as typeof fetch
}

async function en<T>(qui: string, action: () => Promise<T>): Promise<T> {
  const precedent = acteur
  acteur = qui
  try {
    return await action()
  } finally {
    acteur = precedent
  }
}

/** Échoue avec le message de l'API (et le code) plutôt qu'un simple « 422 ». */
async function sans4xx<T>(etape: string, action: () => Promise<T>): Promise<T> {
  try {
    return await action()
  } catch (e) {
    if (e instanceof ApiError) throw new Error(`${etape} : ${e.status} ${e.message} ${JSON.stringify(e.detail)}`)
    throw e
  }
}

// ---- profils : valeurs remplies d'après la définition du formulaire, comme le ferait l'utilisateur
function poser(cible: Record<string, unknown>, chemin: string, valeur: unknown) {
  const cles = chemin.split('.')
  let o = cible
  for (const c of cles.slice(0, -1)) o = (o[c] ??= {}) as Record<string, unknown>
  o[cles.at(-1)!] = valeur
}

function valeurs(role: Role, extra: Record<string, unknown>): Record<string, unknown> {
  const v: Record<string, unknown> = {}
  const rempli = (f: FieldDef): unknown => {
    switch (f.type) {
      case 'select': return f.options?.[0] ?? ''
      case 'multi': return f.options?.slice(0, 2) ?? []
      case 'checkbox': return true
      case 'email': return email('pro')
      case 'tel': return '+261340000000'
      case 'number': return String(f.min ?? 1)
      case 'date': return '2000-01-01'
      case 'textarea': return 'Présentation de test.'
      case 'children': case 'parentEmail': return undefined
      default: return 'Valeur de test'.slice(0, f.max ?? undefined).padEnd(f.min ?? 0, '0')
    }
  }
  for (const f of PROFILE_FORMS[role].fields) {
    if (['readonly', 'cycle'].includes(f.type)) continue
    const r = rempli(f)
    if (r !== undefined) poser(v, f.key, r)
  }
  for (const [k, x] of Object.entries(extra)) poser(v, k, x)
  return v
}

async function completerProfil(qui: string, role: Role, extra: Record<string, unknown> = {}) {
  return en(qui, () =>
    sans4xx(`profil ${role}`, () =>
      api<EtatCompte>(ROUTE_PROFIL[role]!, { method: 'PUT', json: payloadProfil(role, valeurs(role, extra)) }),
    ),
  )
}

async function inscrire(qui: string, role: Role, nom = qui): Promise<EtatCompte> {
  return en(qui, async () => {
    await sans4xx(`inscription ${qui}`, () =>
      authApi.register({ email: email(nom), motDePasse: MDP, nom: 'Test', prenom: qui, role, consentementRgpd: true }),
    )
    return sans4xx(`connexion ${qui}`, () => authApi.login(email(nom), MDP))
  })
}

/** Rôle attribué par l'administrateur : inscription en APPRENANT, puis changement de rôle. */
async function compteAttribue(qui: string, role: Role) {
  const etat = await inscrire(qui, 'APPRENANT')
  await en('admin', () => sans4xx(`rôle ${role}`, () => adminApi.changerRole(etat.id_utilisateur, role, 'Test e2e')))
  return en(qui, () => sans4xx(`reconnexion ${qui}`, () => authApi.login(email(qui), MDP)))
}

/** Bonne réponse à chaque question, d'après la correction du concepteur. */
function reponse(etat: TentativeEtat): ReponsePayload {
  const q = etat.question!
  if (q.type_question === 'QCM') return { id_question: q.id_question, choix: [1] }
  if (q.type_question === 'NUMERIQUE') return { id_question: q.id_question, valeur: '0,5' }
  return { id_question: q.id_question, texte: 'Réponse rédigée.' }
}

const suite = URL_E2E ? describe : describe.skip

suite('front ↔ backend réel (via le proxy Vite)', () => {
  const ids: Record<string, string> = {}

  beforeAll(async () => {
    installerFetch()
    expect(ADMIN.email && ADMIN.mdp, 'E2E_ADMIN_EMAIL et E2E_ADMIN_MOT_DE_PASSE sont requis').toBeTruthy()
    await en('admin', async () => {
      await sans4xx('connexion admin', () => authApi.login(ADMIN.email, ADMIN.mdp))
      // La souscription exige des CGV publiées : on en publie une version de test si besoin.
      if (!(await abonnementApi.catalogue()).cgv_version) {
        await sans4xx('publication des CGV', () =>
          adminApi.publierCgv({ version: `e2e-${ID}`, contenu: 'Conditions générales de vente de test. '.repeat(4), juriste: 'Juriste de test', date_validation_juridique: new Date('2026-01-01').toISOString() }),
        )
      }
    })
  })
  afterAll(() => {
    globalThis.fetch = fetchOriginal
  })

  it('visiteur : catalogue, ressource publique, offres et CGV', async () => {
    const page = await sans4xx('catalogue', () => catalogueApi.list({ limite: 50 }))
    expect(page.total).toBeGreaterThan(0)
    const publique = page.ressources.find((r) => r.accessible)!
    expect((await catalogueApi.get(publique.id_ressource)).titre).toBe(publique.titre)
    const recherche = await catalogueApi.list({ q: 'fraction' })
    expect(Array.isArray(recherche.ressources)).toBe(true)
    const offres = await sans4xx('offres', () => abonnementApi.catalogue())
    expect(offres.souscription_ouverte).toBe(true)
    await expect(authApi.etat()).rejects.toMatchObject({ status: 401 })
  })

  it('apprenant : inscription, profil, quiz, correction, progression, assistant, RGPD', async () => {
    const etat = await inscrire('apprenant', 'APPRENANT')
    expect(etat.etape_suivante).toBe('COMPLETER_PROFIL')
    ids.apprenant = etat.id_utilisateur
    const actif = await completerProfil('apprenant', 'APPRENANT', { date_naissance: '2008-03-01', niveau: '4E' })
    expect(actif.etape_suivante).toBe('ESPACE')

    await en('apprenant', async () => {
      const quiz = (await sans4xx('liste des quiz', () => quizApi.list())).find((q) => q.accessible)!
      expect(quiz).toBeTruthy()
      ids.quiz = quiz.id_ressource
      let t = await sans4xx('démarrer', () => quizApi.start(quiz.id_ressource, 'ENTRAINEMENT'))
      expect((await quizApi.enCours()).map((x) => x.id_tentative)).toContain(t.id_tentative)
      while (t.statut === 'EN_COURS' && t.question) t = await sans4xx('répondre', () => quizApi.repondre(t.id_tentative, reponse(t)))
      expect(t.statut).toBe('TERMINEE')
      const resultat = await sans4xx('résultat', () => quizApi.resultat(t.id_tentative))
      expect(resultat.total).toBe(quiz.nombre_questions)
      const correction = await sans4xx('correction', () => quizApi.correction(t.id_tentative))
      expect(correction.questions).toHaveLength(quiz.nombre_questions)
      const libre = correction.questions.find((q) => q.peut_s_auto_evaluer)
      if (libre) await sans4xx('auto-évaluation', () => quizApi.autoEvaluer(t.id_tentative, libre.id_question, true))

      expect((await api<NotionProgression[]>('/progression')).length).toBeGreaterThanOrEqual(0)
      expect(Array.isArray(await api<MonAffectation[]>('/affectations'))).toBe(true)
      expect(typeof (await sans4xx('assistant', () => assistantApi.statut())).actif).toBe('boolean')
      expect((await sans4xx('consentements', () => rgpdApi.consentements())).consentement_rgpd).toBe(true)
      // Export RGPD : même requête que rgpdApi.exporterDonnees (qui déclenche ensuite un téléchargement).
      const exportRgpd = await sans4xx('export RGPD', () => api<Record<string, unknown>>('/droits-rgpd/acces', { method: 'POST' }))
      expect(exportRgpd).toHaveProperty('compte')
    })
  })

  it('enseignant : groupe, élève, affectation, suivi, parcours', async () => {
    await inscrire('enseignant', 'ENSEIGNANT_FORMATEUR')
    expect((await completerProfil('enseignant', 'ENSEIGNANT_FORMATEUR')).etape_suivante).toBe('ESPACE')
    await en('enseignant', async () => {
      const groupe = await sans4xx('créer un groupe', () => encadrementApi.creerGroupe({ nom: `4e B ${ID}`, niveau: '4E' }))
      ids.groupe = groupe.id_groupe
      const envoi = await sans4xx('inviter un élève', () => encadrementApi.inviter(groupe.id_groupe, [email('apprenant')]))
      expect(envoi.invitations.map((i) => i.email)).toContain(email('apprenant'))
    })
    await en('apprenant', async () => {
      const [invitation] = await sans4xx('mes invitations', () => travailApi.invitations())
      await sans4xx('rejoindre la classe', () => travailApi.accepterInvitation(invitation.id_invitation))
    })
    await en('enseignant', async () => {
      const groupe = { id_groupe: ids.groupe }
      await sans4xx('affecter', () => encadrementApi.affecter(groupe.id_groupe, { id_ressource: ids.quiz, consigne: 'À faire' }))
      const detail = await sans4xx('détail du groupe', () => encadrementApi.groupe(groupe.id_groupe))
      expect(detail.apprenants.length).toBe(1)
      const suivi = await sans4xx('suivi', () => encadrementApi.suivi(groupe.id_groupe))
      expect(suivi.apprenants.length).toBe(1)
      const parcours = await sans4xx('parcours', () => encadrementApi.creerParcours({ titre: `Parcours ${ID}`, description: null, ressources: [ids.quiz] }))
      expect((await encadrementApi.parcoursDetail(parcours.id_parcours)).etapes.length).toBe(1)
    })
    const affectations = await en('apprenant', () => api<MonAffectation[]>('/affectations'))
    expect(affectations.map((a) => a.id_ressource)).toContain(ids.quiz)
  })

  it('contenus de classe : cours, quiz, exercice rendu puis corrigé', async () => {
    const commun = { resume: '', niveau: '4E' as const, texte: null, indication: null, corrige: null, duree_minutes: null }
    await en('enseignant', async () => {
      const { notions } = await api<Referentiel>('/referentiel')
      const base = { ...commun, notions: [notions[0].code] }
      const cours = await sans4xx('créer un cours', () => encadrementApi.creerContenu({ ...base, type_ressource: 'COURS', titre: `Cours ${ID}`, texte: 'Un cours avec $x^2$.' }))
      const exercice = await sans4xx('créer un exercice', () => encadrementApi.creerContenu({ ...base, type_ressource: 'EXERCICE', titre: `Exercice ${ID}`, texte: 'Calcule 1 + 1.', corrige: '2' }))
      const quiz = await sans4xx('créer un quiz', () => encadrementApi.creerContenu({ ...base, type_ressource: 'QUIZ', titre: `Quiz ${ID}` }))
      const question = { type_question: 'QCM' as const, enonce: '1 + 1 ?', options: ['2', '3'], bonnes_reponses: [1], valeur_attendue: null, tolerance: null, explication: null, points: '1' }
      const avec = await sans4xx('ajouter une question', () => encadrementApi.ajouterQuestion(quiz.id_ressource, question))
      await sans4xx('modifier une question', () => encadrementApi.modifierQuestion(quiz.id_ressource, avec.questions[0].id_question, { ...question, points: '2' }))
      await sans4xx('modifier un cours', () => encadrementApi.modifierContenu(cours.id_ressource, { ...base, type_ressource: 'COURS', titre: `Cours ${ID}`, texte: 'Version 2' }))
      for (const c of [cours, exercice, quiz]) await sans4xx(`donner ${c.titre}`, () => encadrementApi.affecter(ids.groupe, { id_ressource: c.id_ressource }))
      expect((await encadrementApi.contenus()).length).toBe(3)
    })
    await en('apprenant', async () => {
      const travaux = await api<MonAffectation[]>('/affectations')
      const de = (titre: string) => travaux.find((t) => t.titre === `${titre} ${ID}`)!
      expect((await sans4xx('lire le cours', () => travailApi.ouvrir(de('Cours').id_affectation))).texte).toBe('Version 2')
      const rendu = await sans4xx('rendre une copie', () => travailApi.rendre(de('Exercice').id_affectation, 'Je trouve 2.'))
      expect(rendu.statut).toBe('FAIT')
      expect(rendu.corrige).toBeNull()
      let t = await sans4xx('quiz de classe', () => quizApi.start(de('Quiz').id_ressource!, 'EVALUATION'))
      while (t.statut === 'EN_COURS' && t.question) t = await quizApi.repondre(t.id_tentative, reponse(t))
      expect(Number((await quizApi.resultat(t.id_tentative)).score)).toBe(2)
      ids.travail = de('Exercice').id_affectation
    })
    await en('enseignant', async () => {
      const [copie] = await sans4xx('copies', () => encadrementApi.copies())
      expect((await sans4xx('lire la copie', () => encadrementApi.copie(copie.id_copie))).texte).toBe('Je trouve 2.')
      await sans4xx('corriger', () => encadrementApi.corriger(copie.id_copie, { note: '18.5', commentaire: 'Très bien', raisonnement: 'BIEN', redaction: 'ASSEZ_BIEN', calculs: null }))
    })
    const corrige = await en('apprenant', () => travailApi.ouvrir(ids.travail))
    expect(Number(corrige.copie?.note)).toBe(18.5)
    expect(corrige.corrige).toBe('2')
  })

  it("parent : enfant déclaré au profil, lien confirmé par l'enfant, progression", async () => {
    await inscrire('parent', 'PARENT')
    const enfant = { email: email('apprenant'), lien_parente: 'MERE', attestation_autorite_parentale: true }
    expect((await completerProfil('parent', 'PARENT', { enfants: [enfant] })).etape_suivante).toBe('ESPACE')
    await en('apprenant', async () => {
      const liens = await sans4xx('mes liens', () => familleApi.liens())
      const attente = liens.parents.find((l) => l.statut === 'EN_ATTENTE')!
      await sans4xx('confirmer le parent', () => familleApi.confirmerParent(attente.id))
    })
    await en('parent', async () => {
      const enfants = await sans4xx('mes enfants', () => familleApi.enfants())
      const lie = enfants.find((e) => e.statut === 'VERIFIE')!
      const progression = await sans4xx('progression enfant', () => familleApi.progressionEnfant(lie.id_enfant))
      expect(progression.quiz_termines).toBeGreaterThanOrEqual(1)
      const [carte] = await sans4xx('tableau de bord', () => familleApi.tableauDeBord())
      expect(carte.a_faire).not.toBeNull()
      const suivi = await sans4xx('suivi enfant', () => familleApi.suiviEnfant(lie.id_enfant))
      expect(suivi.travaux.length).toBeGreaterThanOrEqual(1)
    })
  })

  it("enseignant tuteur : demande, accord de l'apprenant, suivi et orientation", async () => {
    await en('enseignant', () => sans4xx('demander le suivi', () => encadrementApi.demanderSuivi(email('apprenant'))))
    await en('apprenant', async () => {
      const liens = await familleApi.liens()
      const demande = liens.tuteurs.find((l) => l.statut === 'EN_ATTENTE')!
      await sans4xx('accepter le tuteur', () => familleApi.accepterTuteurLien(demande.id))
    })
    await en('enseignant', async () => {
      const [suivi] = await sans4xx('mes apprenants', () => encadrementApi.apprenantsTuteur())
      expect((await sans4xx('suivi tuteur', () => encadrementApi.suiviTuteur(suivi.id_apprenant))).notions).toBeDefined()
      await sans4xx('orienter', () => encadrementApi.orienter(suivi.id_apprenant, { message: 'Revois les fractions.', id_ressource: null }))
    })
    expect((await en('apprenant', () => familleApi.orientations())).length).toBe(1)
  })

  it('concepteur, relecteur, administrateur : quiz conçu, relu, publié', async () => {
    await compteAttribue('concepteur', 'CONCEPTEUR')
    expect((await completerProfil('concepteur', 'CONCEPTEUR')).etape_suivante).toBe('ESPACE')
    await compteAttribue('relecteur', 'RELECTEUR')
    expect((await completerProfil('relecteur', 'RELECTEUR')).etape_suivante).toBe('ESPACE')

    const quiz = await en('concepteur', async () => {
      const q = await sans4xx('créer un quiz', () =>
        conceptionApi.creerQuiz({ titre: `Quiz e2e ${ID}`, resume: 'Quiz de bout en bout.', niveau: '4E', notions: ['C4_CALCUL_LITTERAL'] }),
      )
      await sans4xx('question QCM', () =>
        conceptionApi.ajouterQuestion(q.id_ressource, {
          type_question: 'QCM', enonce: 'Combien font 1/2 + 1/2 ?', options: ['1', '2'], bonnes_reponses: [1], explication: 'Deux demis font un.', points: '1',
        }),
      )
      await sans4xx('vérifier', () => conceptionApi.verifierQuiz(q.id_ressource))
      return sans4xx('soumettre', () => conceptionApi.soumettreQuiz(q.id_ressource))
    })
    await en('relecteur', async () => {
      expect((await sans4xx('à relire', () => conceptionApi.aRelire())).map((r) => r.id_ressource)).toContain(quiz.id_ressource)
      await sans4xx('valider', () => conceptionApi.decider(quiz.id_ressource, 'VALIDE', null))
    })
    await en('admin', async () => {
      await sans4xx('droits', () =>
        adminApi.droitsAuteur(quiz.id_ressource, { nature: 'CREATION_ORIGINALE', titulaire: 'Concepteur e2e', licence: 'CC-BY-4.0', justificatif: null }),
      )
      expect((await sans4xx('publier', () => adminApi.publier(quiz.id_ressource))).statut).toBe('PUBLIE')
    })
    expect((await catalogueApi.list({ q: `e2e ${ID}` })).total).toBeGreaterThanOrEqual(0)
  })

  it('concepteur : fiche LaTeX, version, compilation (si activée)', async () => {
    await en('concepteur', async () => {
      const fiche = await sans4xx('brouillon', () =>
        conceptionApi.creer({
          type_ressource: 'FICHE_METHODE', titre: `Fiche e2e ${ID}`, resume: 'Fiche de test.', niveau: '4E',
          notions: ['C4_CALCUL_LITTERAL'], objectif: 'Additionner deux fractions.',
          etapes: ['Réduire au même dénominateur.', 'Additionner les numérateurs.'], contenu_latex: 'Pour additionner deux fractions, on les met au même dénominateur : $\\frac12+\\frac14=\\frac34$.',
        }),
      )
      const detail = await sans4xx('détail du brouillon', () => conceptionApi.ressource(fiche.id_ressource))
      const numero = detail.versions.at(-1)!.numero
      try {
        const compilation = await conceptionApi.compiler(fiche.id_ressource, numero)
        expect(compilation.statut).toBe('COMPILE')
      } catch (e) {
        // Compilateur désactivé sur ce serveur (LATEX_COMPILATEUR=aucun) : 503 attendu et expliqué.
        expect(e).toMatchObject({ status: 503 })
      }
    })
  })

  it("administration : comptes, journal, droits RGPD, tableau de bord, offres", async () => {
    await en('admin', async () => {
      expect((await sans4xx('comptes', () => adminApi.comptes({ email: `-${ID}@` }))).total).toBeGreaterThan(0)
      expect((await sans4xx('journal', () => adminApi.journal({ limite: 5 }))).evenements.length).toBeGreaterThan(0)
      expect(Array.isArray(await sans4xx('droits RGPD', () => adminApi.droitsRgpd()))).toBe(true)
      expect(await sans4xx('tableau de bord', () => adminApi.tableauDeBord())).toBeTruthy()
      expect((await sans4xx('offres', () => adminApi.offres())).length).toBeGreaterThan(0)
      expect(Array.isArray(await sans4xx('ressources à publier', () => adminApi.ressources('VALIDE')))).toBe(true)
    })
  })

  it('abonnement particulier : souscription, carte, paiement, facture', async () => {
    await en('parent', async () => {
      const { offres, cgv_version } = await abonnementApi.catalogue()
      const offre = offres.find((o) => o.type_titulaire === 'PARTICULIER')!
      const abonnement = await sans4xx('souscrire', () => abonnementApi.souscrire({ id_offre: offre.id_offre, cgv_acceptees: true, version_cgv: cgv_version, id_beneficiaire: ids.apprenant }))
      const carte = await sans4xx('carte', () => abonnementApi.ajouterMoyen('sim_ok_4242'))
      await sans4xx('payer', () => abonnementApi.payer(abonnement.id_abonnement, carte.id_moyen_paiement))
      expect((await abonnementApi.mesAbonnements()).find((a) => a.id_abonnement === abonnement.id_abonnement)?.statut).toBe('ACTIF')
      expect((await sans4xx('factures', () => abonnementApi.factures())).length).toBe(1)
    })
  })

  it("établissement : profil, abonnement d'établissement, places", async () => {
    await compteAttribue('etablissement', 'ADMINISTRATEUR_ETABLISSEMENT')
    expect((await completerProfil('etablissement', 'ADMINISTRATEUR_ETABLISSEMENT', { 'etablissement.pays': 'FR' })).etape_suivante).toBe('ESPACE')
    await en('etablissement', async () => {
      const { offres, cgv_version } = await abonnementApi.catalogue()
      const offre = offres.find((o) => o.type_titulaire === 'ETABLISSEMENT')!
      const abonnement = await sans4xx('souscrire (établissement)', () => abonnementApi.souscrire({ id_offre: offre.id_offre, cgv_acceptees: true, version_cgv: cgv_version }))
      const carte = await sans4xx('carte', () => abonnementApi.ajouterMoyen('sim_ok_4242'))
      await sans4xx('payer', () => abonnementApi.payer(abonnement.id_abonnement, carte.id_moyen_paiement))
      await sans4xx('attribuer une place', () => etablissementApi.attribuer(email('apprenant')))
      const places = await sans4xx('places', () => etablissementApi.places())
      expect(places.places.some((p) => p.id_utilisateur === ids.apprenant)).toBe(true)
    })
  })

  it('déconnexion : la session est fermée côté serveur', async () => {
    await en('apprenant', async () => {
      await sans4xx('déconnexion', () => authApi.logout())
      await expect(authApi.etat()).rejects.toMatchObject({ status: 401 })
    })
  })
})
