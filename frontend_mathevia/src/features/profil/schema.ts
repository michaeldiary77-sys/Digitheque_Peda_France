import { z } from 'zod'
import { calculerAge } from '@/shared/lib/niveaux'
import type { Role } from '@/shared/lib/roles'
import { PROFILE_FORMS, type FieldDef } from './config'

const TEL = /^\+\d{6,15}$/
const OBLIGATOIRE = 'Ce champ est obligatoire'
const email = z.string().trim().toLowerCase().email('Adresse e-mail invalide')

function lengthMessage(f: FieldDef) {
  return f.min ? `${f.min} à ${f.max} caractères` : `${f.max} caractères au maximum`
}

function fieldSchema(f: FieldDef): z.ZodTypeAny | null {
  const req = !!f.required
  switch (f.type) {
    case 'text':
    case 'textarea': {
      let s = z.string().trim()
      if (f.max) s = s.max(f.max, lengthMessage(f))
      const filled = f.min ? s.min(f.min, lengthMessage(f)) : s
      return req ? z.string().trim().min(1, OBLIGATOIRE).pipe(filled) : z.union([z.literal(''), filled])
    }
    case 'select':
      return req ? z.string().min(1, OBLIGATOIRE) : z.string()
    case 'date':
      return z.string().min(1, OBLIGATOIRE)
    case 'email':
      return req ? email : z.union([z.literal(''), email])
    case 'tel':
      return z.string().trim().refine((v) => v === '' || TEL.test(v), 'Format international attendu, par exemple +261340000000')
    case 'number':
      return z.string().trim().refine(
        (v) => v === '' || (/^\d+$/.test(v) && Number(v) >= (f.min ?? 0) && Number(v) <= (f.max ?? Infinity)),
        `Entier de ${f.min ?? 0} à ${f.max ?? '∞'}`,
      )
    case 'multi': {
      let s = z.array(z.string())
      if (req) s = s.min(1, 'Choisissez au moins une valeur')
      if (f.max) s = s.max(f.max, `${f.max} choix au maximum`)
      return s
    }
    case 'checkbox':
      return req ? z.boolean().refine((v) => v === true, 'Cette case doit être cochée') : z.boolean()
    case 'emails':
      return z.string().trim().min(1, OBLIGATOIRE).superRefine((v, ctx) => {
        const liste = v.split(/[\n,;]+/).map((s) => s.trim()).filter(Boolean)
        const mauvais = liste.find((s) => !email.safeParse(s).success)
        if (mauvais) ctx.addIssue({ code: 'custom', message: `Adresse invalide : ${mauvais}` })
        else if (new Set(liste).size !== liste.length) ctx.addIssue({ code: 'custom', message: 'Une même adresse est indiquée deux fois' })
      })
    case 'children':
      return z
        .array(
          z.object({
            lien_parente: z.string().min(1, 'Choisissez un lien'),
            email: z.string().trim().min(1, "L'e-mail de l'enfant est obligatoire").pipe(email),
            attestation_autorite_parentale: z.boolean().refine((v) => v === true, "L'attestation est obligatoire"),
          }),
        )
        .min(1, 'Rattachez au moins un enfant')
        .superRefine((enfants, ctx) => {
          const vus = new Set<string>()
          enfants.forEach((e, i) => {
            const m = e.email.trim().toLowerCase()
            if (m && vus.has(m)) ctx.addIssue({ code: 'custom', path: [i, 'email'], message: 'Cet enfant est déjà rattaché' })
            vus.add(m)
          })
        })
    default:
      return null // readonly, cycle, parentEmail : traités à part
  }
}

function poserDansForme(shape: Record<string, unknown>, cle: string, schema: z.ZodTypeAny) {
  const parties = cle.split('.')
  let courant = shape
  for (const partie of parties.slice(0, -1)) {
    if (typeof courant[partie] !== 'object' || courant[partie] === null) courant[partie] = {}
    courant = courant[partie] as Record<string, unknown>
  }
  courant[parties[parties.length - 1]] = schema
}

/** Transforme l'arbre de champs (clés pointées) en objets Zod imbriqués. */
function objetZod(shape: Record<string, unknown>): z.ZodObject<Record<string, z.ZodTypeAny>> {
  const forme: Record<string, z.ZodTypeAny> = {}
  for (const [cle, valeur] of Object.entries(shape)) {
    forme[cle] = valeur instanceof z.ZodType ? valeur : objetZod(valeur as Record<string, unknown>)
  }
  return z.object(forme)
}

/** Génère la validation d'un formulaire de profil à partir de sa définition (config.ts). */
export function buildProfileSchema(role: Role, userEmail?: string): z.ZodTypeAny {
  const shape: Record<string, unknown> = {}
  for (const f of PROFILE_FORMS[role].fields) {
    const s = fieldSchema(f)
    if (s) poserDansForme(shape, f.key, s)
  }
  const base = objetZod({ ...shape, email_parent: z.string().trim().optional() })
  if (role !== 'APPRENANT') return base
  // Règles de l'âge (formulaire 1) : date passée, âge de 5 à 100 ans, e-mail du parent avant 15 ans (C8).
  return base.superRefine((v: Record<string, unknown>, ctx) => {
    const dn = typeof v.date_naissance === 'string' ? v.date_naissance : ''
    if (!dn) return
    const date = new Date(dn)
    if (Number.isNaN(date.getTime()) || date > new Date()) {
      ctx.addIssue({ code: 'custom', path: ['date_naissance'], message: 'Date invalide : elle ne peut pas être dans le futur' })
      return
    }
    const age = calculerAge(date)
    if (age < 5 || age > 100) {
      ctx.addIssue({ code: 'custom', path: ['date_naissance'], message: "L'âge doit être compris entre 5 et 100 ans" })
      return
    }
    if (age >= 15) return
    const pm = typeof v.email_parent === 'string' ? v.email_parent : ''
    if (!pm) ctx.addIssue({ code: 'custom', path: ['email_parent'], message: "L'e-mail du parent est obligatoire avant 15 ans" })
    else if (!email.safeParse(pm).success) ctx.addIssue({ code: 'custom', path: ['email_parent'], message: 'Adresse e-mail invalide' })
    else if (userEmail && pm.toLowerCase() === userEmail.toLowerCase()) ctx.addIssue({ code: 'custom', path: ['email_parent'], message: 'Doit être différent de votre e-mail' })
  })
}

const texte = (v: unknown) => (typeof v === 'string' ? v.trim() : '')
const texteOuNull = (v: unknown) => texte(v) || null
const entierOuNull = (v: unknown) => (typeof v === 'string' && v.trim() !== '' ? Number(v) : null)
const lignes = (v: unknown) => texte(v).split(/[\n,;]+/).map((x) => x.trim()).filter(Boolean)
const objet = (v: unknown) => (typeof v === 'object' && v !== null ? (v as Record<string, unknown>) : {})

/** Transforme les valeurs du formulaire en corps attendu par PUT /profil/{rôle}. */
export function payloadProfil(role: Role, v: Record<string, unknown>): Record<string, unknown> | null {
  switch (role) {
    case 'APPRENANT':
      return {
        date_naissance: texte(v.date_naissance),
        niveau: texte(v.niveau),
        etablissement_frequente: texteOuNull(v.etablissement_frequente),
        objectif: texteOuNull(v.objectif),
        notions_a_renforcer: (v.notions_a_renforcer as string[] | undefined) ?? [],
        email_parent: texteOuNull(v.email_parent),
      }
    case 'PARENT':
      return {
        enfants: ((v.enfants as Record<string, unknown>[] | undefined) ?? []).map((e) => ({
          email: texte(e.email),
          lien_parente: texte(e.lien_parente),
          attestation_autorite_parentale: e.attestation_autorite_parentale === true,
        })),
        telephone: texteOuNull(v.telephone),
      }
    case 'ENSEIGNANT_FORMATEUR':
      return {
        statut_enseignant: texte(v.statut_enseignant),
        niveaux_enseignes: (v.niveaux_enseignes as string[] | undefined) ?? [],
        etablissement_nom: texte(v.etablissement_nom),
        type_etablissement: texte(v.type_etablissement),
        ville: texteOuNull(v.ville),
        pays: texteOuNull(v.pays),
        annees_experience: entierOuNull(v.annees_experience),
        usage_prevu: (v.usage_prevu as string[] | undefined) ?? [],
      }
    case 'TUTEUR':
      return {
        type_accompagnement: texte(v.type_accompagnement),
        structure: texteOuNull(v.structure),
        niveaux_accompagnes: (v.niveaux_accompagnes as string[] | undefined) ?? [],
        apprenants: lignes(v.apprenants),
        attestation_legitimite: v.attestation_legitimite === true,
      }
    case 'CONCEPTEUR':
      return {
        qualification: texte(v.qualification),
        notions_maitrisees: (v.notions_maitrisees as string[] | undefined) ?? [],
        niveaux_vises: (v.niveaux_vises as string[] | undefined) ?? [],
        maitrise_latex: texte(v.maitrise_latex),
        organisation_origine: texteOuNull(v.organisation_origine),
        presentation: texteOuNull(v.presentation),
        engagement_droits_auteur: v.engagement_droits_auteur === true,
      }
    case 'RELECTEUR':
      return {
        qualification: texte(v.qualification),
        domaines_relecture: (v.domaines_relecture as string[] | undefined) ?? [],
        niveaux_relus: (v.niveaux_relus as string[] | undefined) ?? [],
        annees_experience: entierOuNull(v.annees_experience),
        disponibilite_heures_semaine: entierOuNull(v.disponibilite_heures_semaine),
        declaration_conflit_interets: v.declaration_conflit_interets === true,
        engagement_charte: v.engagement_charte === true,
      }
    case 'ADMINISTRATEUR_ETABLISSEMENT': {
      const e = objet(v.etablissement)
      return {
        etablissement: {
          nom: texte(e.nom),
          type_etablissement: texte(e.type_etablissement),
          adresse: texte(e.adresse),
          code_postal: texteOuNull(e.code_postal),
          ville: texte(e.ville),
          pays: texte(e.pays),
          identifiant_officiel: texteOuNull(e.identifiant_officiel),
          nombre_apprenants_estime: entierOuNull(e.nombre_apprenants_estime),
        },
        fonction: texte(v.fonction),
        email_professionnel: texteOuNull(v.email_professionnel),
        telephone: texteOuNull(v.telephone),
        attestation_habilitation: v.attestation_habilitation === true,
      }
    }
    default:
      return null
  }
}

/** Route d'enregistrement du profil selon le rôle (aucune pour l'administrateur). */
export const ROUTE_PROFIL: Partial<Record<Role, string>> = {
  APPRENANT: '/profil/apprenant',
  PARENT: '/profil/parent',
  ENSEIGNANT_FORMATEUR: '/profil/enseignant',
  TUTEUR: '/profil/tuteur',
  CONCEPTEUR: '/profil/concepteur',
  RELECTEUR: '/profil/relecteur',
  ADMINISTRATEUR_ETABLISSEMENT: '/profil/etablissement',
}
