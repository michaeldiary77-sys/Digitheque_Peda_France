import { z } from 'zod'
import { ROLES_LIBRES } from '@/shared/lib/roles'

// C63 : seuls email, mot de passe, nom, prénom et rôle sont demandés à l'inscription.
export const inscriptionSchema = z.object({
  email: z.string().trim().toLowerCase().email('Adresse e-mail invalide'), // C69 : minuscules
  motDePasse: z.string().min(10, 'Au moins 10 caractères'),
  nom: z.string().trim().min(1, 'Le nom est obligatoire'),
  prenom: z.string().trim().min(1, 'Le prénom est obligatoire'),
  role: z.enum(ROLES_LIBRES as [string, ...string[]], { errorMap: () => ({ message: 'Choisissez un rôle' }) }),
  consentementRgpd: z.literal(true, { errorMap: () => ({ message: 'Votre accord est nécessaire pour créer le compte' }) }),
})
export type InscriptionValues = z.infer<typeof inscriptionSchema>

export const connexionSchema = z.object({
  email: z.string().trim().toLowerCase().email('Adresse e-mail invalide'),
  motDePasse: z.string().min(1, 'Saisissez votre mot de passe'),
})
export type ConnexionValues = z.infer<typeof connexionSchema>
