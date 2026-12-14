import { z } from 'zod'
import { ROLES_LIBRES } from '@/shared/lib/roles'

// C63 : seuls email, mot de passe, nom, prénom et rôle sont demandés à l'inscription.
/** Adresse saisie à l'étape 1 de l'inscription (C69 : minuscules). */
export const emailSchema = z.string().trim().toLowerCase().email('Adresse e-mail invalide')

export const inscriptionSchema = z.object({
  email: emailSchema,
  motDePasse: z.string().min(10, 'Au moins 10 caractères').max(128, '128 caractères au maximum'),
  nom: z.string().trim().min(1, 'Le nom est obligatoire').max(100, '100 caractères au maximum'),
  prenom: z.string().trim().min(1, 'Le prénom est obligatoire').max(100, '100 caractères au maximum'),
  role: z.enum(ROLES_LIBRES as [string, ...string[]], { errorMap: () => ({ message: 'Choisissez un rôle' }) }),
  consentementRgpd: z.literal(true, { errorMap: () => ({ message: 'Votre accord est nécessaire pour créer le compte' }) }),
})
export type InscriptionValues = z.infer<typeof inscriptionSchema>

export const connexionSchema = z.object({
  email: z.string().trim().toLowerCase().email('Adresse e-mail invalide'),
  motDePasse: z.string().min(1, 'Saisissez votre mot de passe'),
})
export type ConnexionValues = z.infer<typeof connexionSchema>

export const reinitialisationSchema = z
  .object({
    motDePasse: z.string().min(10, 'Au moins 10 caractères').max(128, '128 caractères au maximum'),
    confirmation: z.string().min(1, 'Confirmez le mot de passe'),
  })
  .refine((v) => v.motDePasse === v.confirmation, { path: ['confirmation'], message: 'Les deux mots de passe diffèrent' })
export type ReinitialisationValues = z.infer<typeof reinitialisationSchema>
