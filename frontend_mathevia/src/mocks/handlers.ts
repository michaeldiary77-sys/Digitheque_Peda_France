import { http, HttpResponse, delay } from 'msw'
import { ROLES, type Role } from '@/shared/lib/roles'
import type {
  CorrectionDetaillee,
  CorrectionQuestion,
  EtatCompte,
  MonAffectation,
  ModeQuiz,
  NotionProgression,
  QuestionPosee,
  QuizDisponible,
  ReponsePayload,
  Resultat,
  ResultatQuestion,
  TentativeEtat,
  TentativeResume,
} from '@/shared/api/types'
import { flags } from '@/shared/lib/featureFlags'
import { AFFECTATIONS_INITIALES, PROGRESSION_INITIALE, QUIZ_EQUATIONS, QUOTA_TOTAL, RESSOURCES, detailRessource } from './data'
import { abonnementHandlers } from './abonnement'

// Base de données en mémoire : remise à zéro à chaque rechargement de la page.
// Astuce : l'e-mail choisit le rôle à la connexion (« parent@… », « enseignant@… », « concepteur@… », etc.).

interface AttemptRec {
  id: string
  idRessource: string
  mode: ModeQuiz
  answers: Record<string, ReponsePayload>
  done: boolean
  dateDebut: string
}

function etatCompte(role: Role, email = 'camille@test.fr', complet = true): EtatCompte {
  return {
    id_utilisateur: 'u-dev',
    email,
    nom: 'Test',
    prenom: 'Camille',
    role,
    statut_compte: 'ACTIF',
    profil_complet: complet,
    consentement_rgpd: true,
    consentement_parental_requis: false,
    consentement_parental: null,
    etape_suivante: complet ? 'ESPACE' : 'COMPLETER_PROFIL',
  }
}

const roleParDefaut = (ROLES as readonly string[]).includes(import.meta.env.VITE_DEV_ROLE ?? '')
  ? (import.meta.env.VITE_DEV_ROLE as Role)
  : 'APPRENANT'

const db = {
  user: (flags.authDisabled ? etatCompte(roleParDefaut) : null) as EtatCompte | null,
  attempts: [] as AttemptRec[],
  quota: QUOTA_TOTAL,
  progression: PROGRESSION_INITIALE.map((n) => ({ ...n })) as NotionProgression[],
  affectations: AFFECTATIONS_INITIALES.map((a) => ({ ...a })) as MonAffectation[],
  /** Comptes créés par l'inscription, retrouvés à la connexion (comme le vrai backend). */
  inscrits: new Map<string, EtatCompte>(),
}

/** Code de vérification e-mail accepté par les mocks. */
export const CODE_MOCK = '123456'

const nonConnecte = () => HttpResponse.json({ detail: 'Non connecté.' }, { status: 401 })
const introuvable = (quoi = 'Ressource') => HttpResponse.json({ detail: `${quoi} introuvable.` }, { status: 404 })
const refus = (code: string, message: string, statut = 403) =>
  HttpResponse.json({ detail: message }, { status: statut, headers: { 'X-Code-Acces': code, 'X-Code-Refus': code } })

function roleDepuisEmail(email: string): Role | null {
  const e = email.toLowerCase()
  if (e.includes('etablissement')) return 'ADMINISTRATEUR_ETABLISSEMENT'
  if (e.includes('administrateur')) return 'ADMINISTRATEUR'
  if (e.includes('concepteur')) return 'CONCEPTEUR'
  if (e.includes('relecteur')) return 'RELECTEUR'
  if (e.includes('enseignant')) return 'ENSEIGNANT_FORMATEUR'
  if (e.includes('parent')) return 'PARENT'
  return null
}

function questions() {
  return QUIZ_EQUATIONS.questions
}

function qcmCorrecte(q: (typeof QUIZ_EQUATIONS.questions)[number], reponse: ReponsePayload): boolean {
  const attendues = [q.bonne + 1]
  const donnees = [...(reponse.choix ?? [])].sort((a, b) => a - b)
  return donnees.length === attendues.length && donnees.every((c, i) => c === attendues[i])
}

function bonneReponse(q: (typeof QUIZ_EQUATIONS.questions)[number]): string {
  return q.options[q.bonne]
}

function questionPosee(index: number): QuestionPosee | null {
  const q = questions()[index]
  if (!q) return null
  return {
    id_question: q.id,
    ordre: index + 1,
    type_question: 'QCM',
    enonce: q.enonce,
    options: q.options,
    plusieurs_reponses: false,
    points: '1.00',
  }
}

function retourDe(index: number, reponse: ReponsePayload) {
  const q = questions()[index]
  if (!q) return null
  return {
    ordre: index + 1,
    est_correcte: qcmCorrecte(q, reponse),
    bonne_reponse: bonneReponse(q),
    explication: q.explication,
  }
}

function etatTentative(a: AttemptRec, retour?: ReturnType<typeof retourDe> | null): TentativeEtat {
  const repondues = Object.keys(a.answers).length
  const question = a.done ? null : questionPosee(repondues)
  return {
    id_tentative: a.id,
    mode: a.mode,
    date_debut: a.dateDebut,
    id_ressource: a.idRessource,
    titre: QUIZ_EQUATIONS.titre,
    statut: a.done ? 'TERMINEE' : 'EN_COURS',
    total: questions().length,
    repondues,
    question,
    retour: retour ?? null,
  }
}

function resumeTentative(a: AttemptRec): TentativeResume {
  const score = a.done ? resultatDe(a).score : null
  return {
    id_tentative: a.id,
    id_ressource: a.idRessource,
    titre: QUIZ_EQUATIONS.titre,
    mode: a.mode,
    statut: a.done ? 'TERMINEE' : 'EN_COURS',
    date_debut: a.dateDebut,
    date_fin: a.done ? new Date().toISOString() : null,
    score,
    score_max: `${questions().length}.00`,
  }
}

function resultatDe(a: AttemptRec): Resultat {
  let score = 0
  const lignes: ResultatQuestion[] = questions().map((q, i) => {
    const reponse = a.answers[q.id]
    const juste = reponse ? qcmCorrecte(q, reponse) : false
    if (juste) score += 1
    return {
      ordre: i + 1,
      type_question: 'QCM',
      points: '1.00',
      repondue: !!reponse,
      est_correcte: juste,
      points_obtenus: juste ? '1.00' : '0.00',
    }
  })
  return {
    id_tentative: a.id,
    titre: QUIZ_EQUATIONS.titre,
    mode: a.mode,
    date_debut: a.dateDebut,
    date_fin: new Date().toISOString(),
    score: `${score}.00`,
    score_max: `${questions().length}.00`,
    total: lignes.length,
    repondues: lignes.filter((l) => l.repondue).length,
    a_corriger: 0,
    questions: lignes,
  }
}

function correctionDe(a: AttemptRec): CorrectionDetaillee {
  const lignes: CorrectionQuestion[] = questions().map((q, i) => {
    const reponse = a.answers[q.id]
    const juste = reponse ? qcmCorrecte(q, reponse) : false
    return {
      id_question: q.id,
      ordre: i + 1,
      type_question: 'QCM',
      enonce: q.enonce,
      options: q.options,
      votre_reponse: reponse?.choix?.length ? reponse.choix.map((c) => q.options[c - 1]).join(' ; ') : null,
      bonne_reponse: bonneReponse(q),
      explication: q.explication,
      correction_latex: null,
      correction_validee: true,
      points: '1.00',
      est_correcte: juste,
      points_obtenus: juste ? '1.00' : '0.00',
      auto_evaluation: null,
      peut_s_auto_evaluer: false,
    }
  })
  return {
    id_tentative: a.id,
    titre: QUIZ_EQUATIONS.titre,
    mode: a.mode,
    score: `${lignes.filter((l) => l.est_correcte).length}.00`,
    score_max: `${questions().length}.00`,
    auto_evaluation_comptee: a.mode === 'ENTRAINEMENT',
    questions: lignes,
  }
}

function reponseAssistant(q: string): { reponse: string; sources: { titre: string; extrait: string }[] } {
  const l = q.toLowerCase()
  if (/pythagor|hypot|triangle/.test(l)) {
    return {
      reponse: "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme des carrés des deux autres côtés : a² + b² = c².",
      sources: [{ titre: 'Théorème de Pythagore', extrait: 'Fiche méthode 4e — chapitre 3.' }],
    }
  }
  if (/équation|equation|2x|isol|soustrai|inconnue|x\s*=/.test(l)) {
    return {
      reponse: "Pour isoler x, on annule chaque opération par son inverse, des deux côtés, afin de garder l'égalité. Ici : 2x + 3 = 11 donne 2x = 8, puis x = 4.",
      sources: [{ titre: 'Équations du 1er degré', extrait: 'Fiche méthode 4e — page 12.' }],
    }
  }
  return {
    reponse: "Je n'ai pas trouvé cette information dans les ressources disponibles. Reformulez votre question ou consultez les ressources.",
    sources: [],
  }
}

const tentativeEnCours = (idRessource?: string) =>
  db.attempts.find((a) => !a.done && (!idRessource || a.idRessource === idRessource))

async function corps<T>(request: Request): Promise<T> {
  return (await request.json().catch(() => ({}))) as T
}

export const handlers = [
  // ---- authentification et profil
  http.get('/api/profil', async () => {
    await delay(10)
    return db.user ? HttpResponse.json(db.user) : nonConnecte()
  }),

  http.post('/api/auth/connexion', async ({ request }) => {
    const { email } = await corps<{ email: string }>(request)
    if (/suspendu/i.test(email)) return refus('COMPTE_NON_ACTIF', 'Ce compte est suspendu. Contactez l’administrateur.')
    const inscrit = db.inscrits.get(email.toLowerCase())
    const attribue = roleDepuisEmail(email)
    db.user = inscrit ?? etatCompte(attribue ?? 'APPRENANT', email, !attribue)
    return HttpResponse.json(db.user)
  }),

  http.post('/api/auth/deconnexion', () => {
    db.user = flags.authDisabled ? etatCompte(db.user?.role ?? roleParDefaut) : null
    db.attempts = []
    return new HttpResponse(null, { status: 204 })
  }),

  // Vérification de l'adresse : avec les mocks, le code est toujours 123456.
  // Adresse commençant par « trop@ » : limite de 5 codes par heure atteinte.
  http.post('/api/auth/verification-email', async ({ request }) => {
    const { email } = await corps<{ email: string }>(request)
    if (email.startsWith('trop@'))
      return HttpResponse.json(
        { detail: 'Trop de codes demandés pour cette adresse (5 par heure) : réessayez dans 42 min, ou utilisez le dernier code reçu s’il a moins de 15 min.' },
        { status: 429, headers: { 'Retry-After': '2520', 'X-Code-Refus': 'TROP_DE_CODES' } },
      )
    return HttpResponse.json({ message: 'Un code de vérification a été envoyé à cette adresse.', validite_minutes: 15 }, { status: 202 })
  }),
  http.post('/api/auth/verification-email/confirmer', async ({ request }) => {
    const { email, code } = await corps<{ email: string; code: string }>(request)
    if (code !== CODE_MOCK) return HttpResponse.json({ detail: 'Code incorrect. Recopiez les 6 chiffres du dernier e-mail reçu, ou demandez un nouveau code.' }, { status: 400 })
    return HttpResponse.json({ email, jeton_verification_email: `jeton-mock-${email}`, date_expiration: new Date(Date.now() + 30 * 60_000).toISOString() })
  }),

  http.post('/api/auth/inscription', async ({ request }) => {
    const b = await corps<{ email: string; nom: string; prenom: string; role: Role }>(request)
    if (b.email.startsWith('existe@')) return HttpResponse.json({ detail: 'Un compte existe déjà avec cette adresse.' }, { status: 409 })
    // Comme le backend : le compte est créé et sa session est ouverte.
    const compte: EtatCompte = {
      ...etatCompte(ROLES.includes(b.role) ? b.role : 'APPRENANT', b.email, false),
      nom: b.nom,
      prenom: b.prenom,
      statut_compte: 'EN_ATTENTE_ACTIVATION',
      profil_complet: false,
      etape_suivante: 'COMPLETER_PROFIL',
    }
    db.inscrits.set(b.email.toLowerCase(), compte)
    db.user = compte
    return HttpResponse.json(compte, { status: 201 })
  }),

  http.put('/api/profil/:role', async () => {
    if (!db.user) return nonConnecte()
    db.user = { ...db.user, profil_complet: true, statut_compte: 'ACTIF', etape_suivante: 'ESPACE' }
    return HttpResponse.json(db.user)
  }),

  http.post('/api/auth/mot-de-passe/demande', () =>
    HttpResponse.json({ message: "Si un compte existe avec cette adresse, un code vient d'être envoyé.", validite_minutes: 15 }, { status: 202 }),
  ),
  http.post('/api/auth/mot-de-passe/reinitialiser', async ({ request }) => {
    const { code } = await corps<{ code: string }>(request)
    if (code !== CODE_MOCK) return HttpResponse.json({ detail: 'Code incorrect. Recopiez les 6 chiffres du dernier e-mail reçu, ou demandez un nouveau code.' }, { status: 400 })
    return new HttpResponse(null, { status: 204 })
  }),

  http.get('/api/consentements', () =>
    HttpResponse.json({
      consentement_rgpd: true,
      historique_rgpd: [{ decision: true, date_heure: '2026-09-01T08:00:00Z' }],
      consentement_parental_requis: false,
      demande_parentale: null,
    }),
  ),
  http.post('/api/consentements/rgpd', () =>
    HttpResponse.json({ consentement_rgpd: true, historique_rgpd: [], consentement_parental_requis: false, demande_parentale: null }),
  ),
  http.post('/api/consentements/rgpd/retrait', () => new HttpResponse(null, { status: 204 })),
  http.post('/api/consentements/parental/demande', async ({ request }) => {
    const { email_parent } = await corps<{ email_parent: string }>(request)
    return HttpResponse.json({
      consentement_rgpd: true,
      historique_rgpd: [],
      consentement_parental_requis: true,
      demande_parentale: {
        email_parent,
        statut: 'EN_ATTENTE',
        date_demande: new Date().toISOString(),
        date_decision: null,
        lien_valable_jusqu_au: new Date(Date.now() + 7 * 86_400_000).toISOString(),
      },
    })
  }),

  // Mode test : changer de rôle sans se connecter (voir DevToolbar).
  http.post('/api/dev/role', async ({ request }) => {
    const { role } = await corps<{ role: Role }>(request)
    db.user = etatCompte(role)
    db.attempts = []
    return new HttpResponse(null, { status: 204 })
  }),
  http.post('/api/dev/confirm-parent', () => new HttpResponse(null, { status: 204 })),

  // ---- quiz
  http.get('/api/quiz', () => {
    const liste: QuizDisponible[] = [
      {
        id_ressource: QUIZ_EQUATIONS.id,
        titre: QUIZ_EQUATIONS.titre,
        niveau: QUIZ_EQUATIONS.niveau,
        nombre_questions: questions().length,
        duree_minutes: 15,
        mention: 'GRATUIT',
        accessible: true,
      },
      {
        id_ressource: 'q-fractions',
        titre: 'Fractions et proportions',
        niveau: QUIZ_EQUATIONS.niveau,
        nombre_questions: 10,
        duree_minutes: null,
        mention: 'ABONNES',
        accessible: false,
      },
    ]
    return HttpResponse.json(liste)
  }),

  http.get('/api/quiz/tentatives', ({ request }) => {
    const statut = new URL(request.url).searchParams.get('statut')
    const liste = db.attempts.filter((a) => !statut || (statut === 'EN_COURS' ? !a.done : a.done)).map(resumeTentative)
    return HttpResponse.json(liste)
  }),

  http.get('/api/quiz/tentatives/:id', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    return a ? HttpResponse.json(etatTentative(a)) : introuvable('Tentative')
  }),

  http.post('/api/quiz/:id/tentatives', async ({ params, request }) => {
    if (params.id !== QUIZ_EQUATIONS.id) return introuvable('Quiz')
    const { mode } = await corps<{ mode: ModeQuiz }>(request)
    const deja = tentativeEnCours(QUIZ_EQUATIONS.id)
    if (deja) {
      return HttpResponse.json(
        { detail: 'Une tentative de ce quiz est déjà en cours : reprenez-la ou terminez-la.' },
        { status: 409, headers: { 'X-Tentative-En-Cours': deja.id } },
      )
    }
    const a: AttemptRec = {
      id: `t-${db.attempts.length + 1}`,
      idRessource: QUIZ_EQUATIONS.id,
      mode: mode ?? 'ENTRAINEMENT',
      answers: {},
      done: false,
      dateDebut: new Date().toISOString(),
    }
    db.attempts.push(a)
    return HttpResponse.json(etatTentative(a), { status: 201 })
  }),

  http.get('/api/quiz/:id/tentative-en-cours', ({ params }) => {
    const a = tentativeEnCours(String(params.id))
    return a ? HttpResponse.json(etatTentative(a)) : introuvable('Tentative en cours')
  }),

  http.post('/api/quiz/tentatives/:id/reponses', async ({ params, request }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return introuvable('Tentative')
    if (a.done) return HttpResponse.json({ detail: 'La tentative est terminée.' }, { status: 409 })
    const reponse = await corps<ReponsePayload>(request)
    const index = Object.keys(a.answers).length
    if (reponse.id_question !== questions()[index]?.id) {
      return HttpResponse.json({ detail: 'Ce n’est pas la question courante.' }, { status: 422 })
    }
    a.answers[reponse.id_question] = reponse
    const retour = a.mode === 'ENTRAINEMENT' ? retourDe(index, reponse) : null
    return HttpResponse.json(etatTentative(a, retour))
  }),

  http.post('/api/quiz/tentatives/:id/terminer', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return introuvable('Tentative')
    a.done = true
    const r = resultatDe(a)
    const notion = db.progression.find((n) => n.code === 'equations')
    if (notion) notion.pourcentage = Math.round((Number(r.score) / Number(r.score_max)) * 100)
    return HttpResponse.json(r)
  }),

  http.get('/api/quiz/tentatives/:id/resultat', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return introuvable('Tentative')
    if (!a.done) return HttpResponse.json({ detail: 'Le résultat sera disponible à la fin du quiz.' }, { status: 409 })
    return HttpResponse.json(resultatDe(a))
  }),

  http.get('/api/quiz/tentatives/:id/correction', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return introuvable('Tentative')
    if (!a.done) return HttpResponse.json({ detail: 'La correction sera disponible à la fin du quiz.' }, { status: 409 })
    return HttpResponse.json(correctionDe(a))
  }),

  http.post('/api/quiz/tentatives/:id/auto-evaluation', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return introuvable('Tentative')
    return HttpResponse.json(correctionDe(a))
  }),

  // ---- progression et affectations
  http.get('/api/progression', () => HttpResponse.json(db.progression)),
  http.get('/api/progression/criteres', () => HttpResponse.json([])),
  http.get('/api/progression/erreurs', () => HttpResponse.json({ habitudes: [], questions: [] })),
  http.get('/api/affectations', () => HttpResponse.json(db.affectations)),

  // ---- assistant IA
  http.get('/api/assistant/statut', () =>
    HttpResponse.json({
      actif: true,
      fournisseur: 'mock',
      quota_journalier: QUOTA_TOTAL,
      motifs_signalement: ['ERREUR_MATHEMATIQUE', 'SOURCE_ABSENTE_OU_ERRONEE', 'REPONSE_INCOMPLETE', 'AUTRE'],
      message: "L'assistant IA est disponible.",
    }),
  ),
  http.post('/api/assistant/questions', async ({ request }) => {
    const a = tentativeEnCours()
    if (a?.mode === 'EVALUATION') return refus('EVALUATION_EN_COURS', "L'assistant est désactivé pendant une évaluation.")
    if (db.quota <= 0) return refus('QUOTA_ATTEINT', "Vous avez utilisé toutes vos questions pour aujourd'hui.")
    const { question } = await corps<{ question: string }>(request)
    db.quota -= 1
    const r = reponseAssistant(question)
    return HttpResponse.json({ statut: r.sources.length ? 'REPONDUE' : 'INFORMATION_ABSENTE', ...r })
  }),

  // ---- référentiel et ressources (C30 : le visiteur ne voit que les ressources publiques)
  http.get('/api/referentiel', () =>
    HttpResponse.json({
      source: 'Programme officiel (mock)',
      cycles: [{ code: 'CYCLE_4', libelle: 'Cycle 4', niveaux: [QUIZ_EQUATIONS.niveau] }],
      disciplines: [{ code: 'MATHEMATIQUES', libelle: 'Mathématiques' }],
      notions: [{ code: 'equations', libelle: 'Équations', theme: 'Algèbre', cycle: 'CYCLE_4', discipline: 'MATHEMATIQUES' }],
      types_raisonnement: [{ code: 'DEDUCTION', libelle: 'Déduction', description: 'Raisonnement déductif.' }],
    }),
  ),

  http.get('/api/ressources', ({ request }) => {
    const u = new URL(request.url)
    const niveau = u.searchParams.get('niveau')
    const type = u.searchParams.get('type_ressource')
    const mention = u.searchParams.get('mention')
    const q = (u.searchParams.get('q') ?? '').toLowerCase()
    const limite = Number(u.searchParams.get('limite') ?? '20')
    const decalage = Number(u.searchParams.get('decalage') ?? '0')
    const toutes = [...RESSOURCES, detailRessource(QUIZ_EQUATIONS.id)!]
      .filter((r) => db.user || r.acces === 'PUBLIC')
      .filter((r) => !niveau || r.niveau.code === niveau)
      .filter((r) => !type || r.type_ressource === type)
      .filter((r) => !mention || r.mention === mention)
      .filter((r) => !q || `${r.titre} ${r.resume}`.toLowerCase().includes(q))
    return HttpResponse.json({
      total: toutes.length,
      ressources: toutes.slice(decalage, decalage + limite).map(({ id_ressource, type_ressource, titre, resume, discipline, niveau: n, cycle, notions, acces, mention: m, accessible, date_publication }) => ({
        id_ressource, type_ressource, titre, resume, discipline, niveau: n, cycle, notions, acces, mention: m, accessible, date_publication,
      })),
      message: null,
    })
  }),

  http.get('/api/ressources/:id', ({ params }) => {
    const r = detailRessource(String(params.id))
    if (!r) return introuvable('Ressource')
    if (r.mention === 'ABONNES') {
      if (!db.user) return refus('CONNEXION_REQUISE', 'Connectez-vous pour consulter cette ressource.', 401)
      return refus('ABONNEMENT_REQUIS', 'Cette ressource est réservée aux abonnés.')
    }
    if (r.acces !== 'PUBLIC' && !db.user) return refus('CONNEXION_REQUISE', 'Connectez-vous pour consulter cette ressource.', 401)
    return HttpResponse.json(r)
  }),

  // ---- listes des espaces (mocks vides pour permettre la navigation sans backend)
  http.get('/api/parent/enfants', () => HttpResponse.json([])),
  http.get('/api/parent/tableau-de-bord', () => HttpResponse.json([])),
  http.get('/api/entrainement/suggestions', () => HttpResponse.json([])),
  http.get('/api/liens', () => HttpResponse.json({ parents: [], tuteurs: [] })),
  http.get('/api/invitations', () => HttpResponse.json([])),
  http.get('/api/enseignant/etablissements', () => HttpResponse.json([])),
  http.get('/api/etablissement/equipe', () =>
    HttpResponse.json({ etablissement: 'Collège de démonstration', effectif_min: 3, enseignants: 0, eleves: 0, equipe: [], classes: [] }),
  ),
  http.get('/api/groupes', () => HttpResponse.json([])),
  http.get('/api/battles', () =>
    HttpResponse.json({
      pseudonyme: null, niveau: '4E', duel_possible: false, bilan: { jouees: 0, victoires: 0, reussite: null },
      badges: [], a_rejoindre: [], en_cours: [], terminees: [],
    }),
  ),
  http.get('/api/enseignant/contenus', () => HttpResponse.json([])),
  http.get('/api/enseignant/copies', () => HttpResponse.json([])),
  http.get('/api/parcours', () => HttpResponse.json([])),
  http.get('/api/tuteur/apprenants', () => HttpResponse.json([])),
  http.get('/api/orientations', () => HttpResponse.json([])),
  http.get('/api/conception/ressources', () => HttpResponse.json([])),
  http.get('/api/relecture/ressources', () => HttpResponse.json([])),
  http.get('/api/admin/comptes', () => HttpResponse.json({ total: 0, comptes: [] })),
  http.get('/api/admin/journal', () => HttpResponse.json({ total: 0, evenements: [] })),
  http.get('/api/admin/droits-rgpd', () => HttpResponse.json([])),
  http.get('/api/admin/ressources', () => HttpResponse.json([])),
  http.get('/api/admin/tableau-de-bord', () =>
    HttpResponse.json({
      abonnements_par_statut: {},
      encaisse_mois_centimes: 0,
      rembourse_mois_centimes: 0,
      encaisse_total_centimes: 0,
      rembourse_total_centimes: 0,
      paiements_refuses_30_jours: 0,
      paiements_en_suspens: 0,
      renouvellements_7_jours: 0,
      resiliations_en_attente: 0,
      litiges_ouverts: 0,
      places_attribuees: 0,
      places_total: 0,
      derniers_evenements: [],
    }),
  ),
  http.get('/api/etablissement/places', () =>
    HttpResponse.json({ id_abonnement: 'ab-1', statut: 'ACTIF', nombre_places: 30, attribuees: 0, places: [] }),
  ),
  http.get('/api/droits-rgpd', () => HttpResponse.json([])),
  http.get('/api/consentements/parental/consulter', () => introuvable('Demande parentale')),

  // ---- zone 7 : abonnement, paiement, établissement et administration des finances
  ...abonnementHandlers,
]
