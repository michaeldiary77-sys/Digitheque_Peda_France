import { z } from 'zod'
import { calculerAge } from '@/shared/lib/niveaux'
import type { Role } from '@/shared/lib/roles'
import { PROFILE_FORMS, type FieldDef } from './config'

const TEL = /^\+\d{6,15}$/
const OBLIGATOIRE = 'Ce champ est obligatoire'
const email = z.string().trim().email('Adresse e-mail invalide')
// Simulation du contrôle « le compte existe » (réalisé par l'API en production).
const compteExiste = (v: string) => !/inconnu/i.test(v)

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
      return z.string().trim().refine((v) => v === '' || TEL.test(v), TEL_MESSAGE)
    case 'number':
      return z.string().trim().refine((v) => v === '' || (/^\d+$/.test(v) && Number(v) >= (f.min ?? 0) && Number(v) <= (f.max ?? Infinity)), `Entier de ${f.min} à ${f.max}`)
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
        const inconnu = liste.find((s) => !compteExiste(s))
        if (mauvais) ctx.addIssue({ code: 'custom', message: `Adresse invalide : ${mauvais}` })
        else if (inconnu) ctx.addIssue({ code: 'custom', message: `Aucun compte apprenant ne correspond à ${inconnu}` })
      })
    case 'children':
      return z
        .array(
          z.object({
            lien: z.string().min(1, 'Choisissez un lien'),
            email: z.string().trim().min(1, "L'e-mail de l'enfant est obligatoire").pipe(email).refine(compteExiste, 'Aucun compte apprenant ne correspond à cette adresse'),
            att: z.boolean().refine((v) => v === true, "L'attestation est obligatoire"),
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
const TEL_MESSAGE = 'Format international attendu, par exemple +261340000000'

/** Génère la validation d'un formulaire de profil à partir de sa définition (config.ts). */
export function buildProfileSchema(role: Role, userEmail?: string): z.ZodTypeAny {
  const shape: Record<string, z.ZodTypeAny> = {}
  for (const f of PROFILE_FORMS[role].fields) {
    const s = fieldSchema(f)
    if (s) shape[f.key] = s
  }
  const base = z.object({ ...shape, pm: z.string().trim().optional() })
  if (role !== 'APPRENANT') return base
  // Règles de l'âge (formulaire 1) : date passée, âge de 5 à 100 ans, e-mail du parent avant 15 ans (C8).
  return base.superRefine((v: Record<string, unknown>, ctx) => {
    const dn = typeof v.dn === 'string' ? v.dn : ''
    if (!dn) return
    const date = new Date(dn)
    if (Number.isNaN(date.getTime()) || date > new Date()) {
      ctx.addIssue({ code: 'custom', path: ['dn'], message: 'Date invalide : elle ne peut pas être dans le futur' })
      return
    }
    const age = calculerAge(date)
    if (age < 5 || age > 100) {
      ctx.addIssue({ code: 'custom', path: ['dn'], message: "L'âge doit être compris entre 5 et 100 ans" })
      return
    }
    if (age >= 15) return
    const pm = typeof v.pm === 'string' ? v.pm : ''
    if (!pm) ctx.addIssue({ code: 'custom', path: ['pm'], message: "L'e-mail du parent est obligatoire avant 15 ans" })
    else if (!email.safeParse(pm).success) ctx.addIssue({ code: 'custom', path: ['pm'], message: 'Adresse e-mail invalide' })
    else if (userEmail && pm.toLowerCase() === userEmail.toLowerCase()) ctx.addIssue({ code: 'custom', path: ['pm'], message: 'Doit être différent de votre e-mail' })
  })
}
