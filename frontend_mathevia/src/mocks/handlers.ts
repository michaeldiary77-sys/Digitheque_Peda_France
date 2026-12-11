import { http, HttpResponse } from 'msw'
import { ROLES, type Role } from '@/shared/lib/roles'
import type { AttemptState, ModeQuiz, Utilisateur } from '@/shared/api/types'
import { calculerAge } from '@/shared/lib/niveaux'
import { flags } from '@/shared/lib/featureFlags'
import { PROGRESSION_INITIALE, QUIZ_EQUATIONS, QUOTA_TOTAL, RESSOURCES } from './data'

// Base de données en mémoire : remise à zéro à chaque rechargement de la page.
// Astuce : l'e-mail choisit le rôle à la connexion (« concepteur@… », « relecteur@… », « administrateur@… », « etablissement@… »).
interface AttemptRec { id: string; mode: ModeQuiz; index: number; answers: number[]; done: boolean }
/** Utilisateur de test, connecté d'office quand l'authentification est désactivée (VITE_DISABLE_AUTH). */
function demoUser(role: Role): Utilisateur {
  return { id: 'u-dev', email: 'camille@test.fr', nom: 'Test', prenom: 'Camille', role, statutCompte: 'ACTIF', profilComplet: true, niveau: role === 'APPRENANT' ? '4e' : undefined }
}
const roleParDefaut = (ROLES as readonly string[]).includes(import.meta.env.VITE_DEV_ROLE ?? '') ? (import.meta.env.VITE_DEV_ROLE as Role) : 'APPRENANT'

const db = {
  user: (flags.authDisabled ? demoUser(roleParDefaut) : null) as Utilisateur | null,
  quota: 7,
  progression: PROGRESSION_INITIALE.map((n) => ({ ...n })),
  attempts: [] as AttemptRec[],
}

const refus = (motifRefus: string, message: string) => HttpResponse.json({ detail: { autorise: false, motifRefus, message } }, { status: 403 })
const nonConnecte = () => HttpResponse.json({ detail: 'Non connecté' }, { status: 401 })
const quiz = QUIZ_EQUATIONS

function state(a: AttemptRec): AttemptState {
  const q = quiz.questions[a.index]
  return { id: a.id, quizId: quiz.id, titre: quiz.titre, mode: a.mode, index: a.index, total: quiz.questions.length, question: { enonce: q.enonce, options: q.options } }
}
const enCours = () => db.attempts.find((a) => !a.done)

function roleAttribueDepuis(email: string): Role | null {
  const e = email.toLowerCase()
  if (e.includes('etablissement')) return 'ADMINISTRATEUR_ETABLISSEMENT'
  if (e.includes('administrateur')) return 'ADMINISTRATEUR'
  if (e.includes('concepteur')) return 'CONCEPTEUR'
  if (e.includes('relecteur')) return 'RELECTEUR'
  return null
}

function reponseAssistant(q: string): { reponse: string; sources: string[] } {
  const l = q.toLowerCase()
  if (/pythagor|hypot|triangle/.test(l)) return { reponse: "Dans un triangle rectangle, le carré de l'hypoténuse est égal à la somme des carrés des deux autres côtés : a² + b² = c².", sources: ['Théorème de Pythagore', 'Fiche méthode 4e'] }
  if (/équation|equation|2x|isol|soustrai|inconnue|x\s*=/.test(l)) return { reponse: "Pour isoler x, on annule chaque opération par son inverse, des deux côtés, afin de garder l'égalité. Ici : 2x + 3 = 11 donne 2x = 8, puis x = 4.", sources: ['Équations du 1er degré, p. 12', 'Fiche méthode 4e'] }
  return { reponse: "Je n'ai pas trouvé cette information dans les ressources disponibles. Reformulez votre question ou consultez les ressources.", sources: [] }
}

export const handlers = [
  // ---- authentification et profil
  http.get('/api/auth/me', () => (db.user ? HttpResponse.json(db.user) : nonConnecte())),

  http.post('/api/auth/login', async ({ request }) => {
    const { email } = (await request.json()) as { email: string }
    if (/suspendu/i.test(email)) return HttpResponse.json({ detail: 'Compte suspendu' }, { status: 403 })
    const attribue = roleAttribueDepuis(email)
    db.user = { id: 'u-1', email, nom: 'Test', prenom: 'Camille', role: attribue ?? 'APPRENANT', statutCompte: 'ACTIF', profilComplet: !attribue, niveau: attribue ? undefined : '4e' }
    return HttpResponse.json(db.user)
  }),

  http.post('/api/auth/register', async ({ request }) => {
    const b = (await request.json()) as { email: string; nom: string; prenom: string; role: Role }
    if (b.email.startsWith('existe@')) return HttpResponse.json({ detail: 'Compte déjà existant' }, { status: 409 })
    db.user = { id: 'u-2', email: b.email, nom: b.nom, prenom: b.prenom, role: ROLES.includes(b.role) ? b.role : 'APPRENANT', statutCompte: 'EN_ATTENTE_ACTIVATION', profilComplet: false }
    return HttpResponse.json(db.user, { status: 201 })
  }),

  http.put('/api/profil', async ({ request }) => {
    if (!db.user) return nonConnecte()
    const { values } = (await request.json()) as { role: Role; values: Record<string, string> }
    // Apprenant de moins de 15 ans : le compte reste en attente de l'accord parental (C7, C8).
    const mineur = db.user.role === 'APPRENANT' && values.dn && calculerAge(new Date(values.dn)) < 15
    db.user = { ...db.user, profilComplet: true, statutCompte: mineur ? 'EN_ATTENTE_ACTIVATION' : 'ACTIF', niveau: values.nv ?? db.user.niveau }
    return HttpResponse.json({ ok: true })
  }),

  http.post('/api/dev/confirm-parent', () => {
    if (db.user) db.user = { ...db.user, statutCompte: 'ACTIF' }
    return new HttpResponse(null, { status: 204 })
  }),

  // Mode test : changer de rôle sans se connecter (voir DevToolbar).
  http.post('/api/dev/role', async ({ request }) => {
    const { role } = (await request.json()) as { role: Role }
    db.user = demoUser(role)
    db.attempts = []
    return new HttpResponse(null, { status: 204 })
  }),

  http.post('/api/auth/logout', () => {
    db.user = flags.authDisabled ? demoUser(db.user?.role ?? roleParDefaut) : null
    db.attempts = []
    return new HttpResponse(null, { status: 204 })
  }),
  http.post('/api/auth/password-reset', () => new HttpResponse(null, { status: 204 })),

  // ---- quiz
  http.get('/api/quizzes', () =>
    HttpResponse.json([
      { id: quiz.id, titre: quiz.titre, niveau: quiz.niveau, nbQuestions: quiz.questions.length, disponible: true },
      { id: 'q-fractions', titre: 'Fractions et proportions', niveau: '4e', nbQuestions: 10, disponible: false },
    ]),
  ),
  http.get('/api/attempts/current', () => {
    const a = enCours()
    return HttpResponse.json(a ? state(a) : null)
  }),
  http.post('/api/quizzes/:id/attempts', async ({ request }) => {
    const { mode } = (await request.json()) as { mode: ModeQuiz }
    db.attempts.forEach((a) => (a.done = true)) // une seule tentative en cours à la fois
    const a: AttemptRec = { id: `t-${db.attempts.length + 1}`, mode, index: 0, answers: [], done: false }
    db.attempts.push(a)
    return HttpResponse.json(state(a), { status: 201 })
  }),
  http.post('/api/attempts/:id/answers', async ({ request, params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return HttpResponse.json({ detail: 'Introuvable' }, { status: 404 })
    const { choix } = (await request.json()) as { choix: number }
    a.answers[a.index] = choix
    if (a.index === quiz.questions.length - 1) {
      a.done = true
      const score = a.answers.filter((c, i) => c === quiz.questions[i].bonne).length
      const notion = db.progression.find((n) => n.notion === 'Équations')
      if (notion) notion.pourcentage = Math.round((notion.pourcentage + (score / quiz.questions.length) * 100) / 2)
      return HttpResponse.json({ done: true, attemptId: a.id })
    }
    a.index += 1
    return HttpResponse.json({ done: false, attemptId: a.id })
  }),
  http.get('/api/attempts/:id/result', ({ params }) => {
    const a = db.attempts.find((t) => t.id === params.id)
    if (!a) return HttpResponse.json({ detail: 'Introuvable' }, { status: 404 })
    if (!a.done) return refus('EVALUATION_EN_COURS', "La correction sera disponible à la fin du quiz.")
    const items = quiz.questions.map((q, i) => ({
      enonce: q.enonce,
      votre: a.answers[i] === undefined ? null : q.options[a.answers[i]],
      bonne: q.options[q.bonne],
      explication: q.explication,
      juste: a.answers[i] === q.bonne,
    }))
    return HttpResponse.json({ titre: quiz.titre, score: items.filter((i) => i.juste).length, total: items.length, items })
  }),

  // ---- assistant IA
  http.get('/api/assistant/quota', () => HttpResponse.json({ restant: db.quota, total: QUOTA_TOTAL })),
  http.post('/api/assistant/questions', async ({ request }) => {
    const a = enCours()
    if (a?.mode === 'EVALUATION') return refus('EVALUATION_EN_COURS', "L'assistant est désactivé pendant une évaluation.") // C60, C62 : avant tout décompte de quota
    if (db.quota <= 0) return refus('QUOTA_ATTEINT', "Vous avez utilisé toutes vos questions pour aujourd'hui.")
    const { question } = (await request.json()) as { question: string }
    db.quota -= 1
    return HttpResponse.json({ id: `r-${Date.now()}`, ...reponseAssistant(question), restant: db.quota })
  }),
  http.post('/api/assistant/signalements', () => new HttpResponse(null, { status: 204 })),

  // ---- progression
  http.get('/api/progression', () => HttpResponse.json(db.progression)),

  // ---- ressources (C30 : le visiteur ne voit que les ressources publiques)
  http.get('/api/ressources', ({ request }) => {
    const u = new URL(request.url)
    const niveau = u.searchParams.get('niveau')
    const q = (u.searchParams.get('q') ?? '').toLowerCase()
    const liste = RESSOURCES.filter((r) => (db.user || r.gratuit) && (!niveau || r.niveau === niveau) && (!q || r.titre.toLowerCase().includes(q)))
    return HttpResponse.json(liste.map((r) => ({ id: r.id, titre: r.titre, niveau: r.niveau, type: r.type, gratuit: r.gratuit })))
  }),
  http.get('/api/ressources/:id', ({ params }) => {
    const r = RESSOURCES.find((x) => x.id === params.id)
    if (!r) return HttpResponse.json({ detail: 'Introuvable' }, { status: 404 })
    if (!r.gratuit && !db.user) return refus('CONNEXION_REQUISE', 'Connectez-vous pour consulter cette ressource.')
    if (!r.gratuit) return refus('ABONNEMENT_REQUIS', 'Cette ressource est réservée aux abonnés.')
    return HttpResponse.json(r)
  }),
]
