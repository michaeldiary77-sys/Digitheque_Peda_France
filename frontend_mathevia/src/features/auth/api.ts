import { api } from '@/shared/api/client'
import type { CodeEmailEnvoye, EmailVerifie, EtatCompte, EtatConsentements } from '@/shared/api/types'
import type { Role } from '@/shared/lib/roles'

export interface InscriptionPayload {
  email: string
  /** Le formulaire utilise `motDePasse`, l'API attend `mot_de_passe`. */
  motDePasse: string
  nom: string
  prenom: string
  role: Role
  /** C1 : sans accord, la création s'arrête. */
  consentementRgpd: boolean
  /** Jeton obtenu en confirmant le code reçu par e-mail (exigé par le backend en production). */
  jetonVerificationEmail?: string
}

export const authApi = {
  /** État du compte connecté (la session est le cookie HttpOnly, ADR-12). */
  etat: () => api<EtatCompte>('/profil'),

  login: (email: string, motDePasse: string) =>
    api<EtatCompte>('/auth/connexion', { method: 'POST', json: { email, mot_de_passe: motDePasse } }),

  logout: () => api<void>('/auth/deconnexion', { method: 'POST' }),

  register: (p: InscriptionPayload) =>
    api<EtatCompte>('/auth/inscription', {
      method: 'POST',
      json: {
        email: p.email,
        mot_de_passe: p.motDePasse,
        nom: p.nom,
        prenom: p.prenom,
        role: p.role,
        consentement_rgpd: p.consentementRgpd,
        ...(p.jetonVerificationEmail ? { jeton_verification_email: p.jetonVerificationEmail } : {}),
      },
    }),

  /** Étape 1 de l'inscription : envoie un code à 6 chiffres à l'adresse. */
  demanderCodeEmail: (email: string) =>
    api<CodeEmailEnvoye>('/auth/verification-email', { method: 'POST', json: { email } }),

  /** Étape 2 : le code reçu donne le jeton qui autorise l'inscription avec cette adresse. */
  confirmerCodeEmail: (email: string, code: string) =>
    api<EmailVerifie>('/auth/verification-email/confirmer', { method: 'POST', json: { email, code } }),

  /** Mot de passe oublié : un code à 6 chiffres part si un compte existe (réponse identique sinon, C72). */
  demanderReset: (email: string) =>
    api<CodeEmailEnvoye>('/auth/mot-de-passe/demande', { method: 'POST', json: { email } }),

  reinitialiser: (email: string, code: string, nouveauMotDePasse: string) =>
    api<void>('/auth/mot-de-passe/reinitialiser', {
      method: 'POST',
      json: { email, code, nouveau_mot_de_passe: nouveauMotDePasse },
    }),

  // ---- consentements (Sprint 4)
  consentements: () => api<EtatConsentements>('/consentements'),
  redonnerRgpd: () => api<EtatConsentements>('/consentements/rgpd', { method: 'POST' }),
  retirerRgpd: () => api<void>('/consentements/rgpd/retrait', { method: 'POST' }),
  demanderAccordParental: (emailParent: string) =>
    api<EtatConsentements>('/consentements/parental/demande', {
      method: 'POST',
      json: { email_parent: emailParent },
    }),
}
