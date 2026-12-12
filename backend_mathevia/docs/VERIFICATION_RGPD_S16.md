# Vérification RGPD — Sprint 16 (T-S16-07)

Vérification au 12/12/2026 de quatre points :
- les données collectées ;
- leurs durées de conservation ;
- l'hébergement ;
- l'effacement.

Ce document ne remplace pas l'avis du délégué à la protection des données (DPO) ni le
registre des traitements. Il relève les **écarts** à trancher avant la mise en production.

Légende :
- ✅ conforme ;
- ⚠️ écart noté, décision attendue ;
- ❌ manquant.

## 1. Collecte (minimisation, base légale)

| Données | Finalité | Base légale | État |
|---|---|---|---|
| Identité du compte (nom, prénom, e-mail, date de naissance, rôle) | Ouvrir et gérer le compte | Contrat ; consentement parental pour les moins de 15 ans | ✅ consentements historisés (ADR-13) |
| Profils par rôle (qualification, niveau, établissement) | Adapter le service | Contrat | ✅ champs facultatifs non exigés |
| Résultats de quiz, progression, parcours | Suivi pédagogique | Contrat ; intérêt légitime de l'enseignant | ✅ visibles seulement par l'apprenant, ses parents liés, ses enseignants et tuteurs |
| Moyens de paiement | Débiter l'abonnement | Contrat | ✅ seuls un jeton du prestataire, la marque, les 4 derniers chiffres et l'expiration sont gardés |
| Factures et avoirs | Obligation comptable | Obligation légale | ✅ immuables |
| Journal d'audit (connexions, échecs, droits, paiements) | Sécurité, preuve | Intérêt légitime, obligation légale | ⚠️ durée non fixée, voir § 2 |
| Adresse IP | Limitation des requêtes | Intérêt légitime (sécurité) | ✅ en mémoire seulement, une minute, jamais écrite en base |
| E-mail d'une connexion échouée sur un compte inconnu | Verrou anti-énumération | Intérêt légitime | ✅ empreinte en mémoire 15 minutes, jamais en base |
| Assistant IA | — | — | ✅ désactivé, aucune donnée envoyée à un tiers (ADR-11) |

## 2. Durées de conservation

| Données | Durée appliquée | Mécanisme | État |
|---|---|---|---|
| Session | 12 h de validité, supprimée 30 jours après expiration ou fermeture | `scripts/purge.py` (nouveau) | ✅ |
| Jeton de réinitialisation | 30 minutes, supprimé à l'expiration | `scripts/purge.py` (nouveau) | ✅ |
| Demande de consentement parental | 7 jours pour répondre | `CONSENTEMENT_PARENTAL_DUREE_JOURS` | ✅ |
| Demande de droit RGPD | Traitement sous 30 jours | `DROITS_RGPD_DELAI_JOURS` | ✅ |
| Factures, avoirs, paiements | Aucune suppression | Déclencheurs d'immuabilité | ⚠️ 10 ans en droit comptable : prévoir l'archivage puis la purge au-delà |
| Journal d'audit | Aucune suppression | Immuable (ADR-14) | ⚠️ **à fixer** : proposition 1 an pour les connexions et échecs, 5 ans pour les droits RGPD et les consentements, durée comptable pour les paiements. Il faudra une purge par lot qui contourne le déclencheur sous un rôle dédié |
| Comptes inactifs | Aucune suppression | — | ❌ **à décider** : proposition d'un avis après 2 ans sans connexion, puis anonymisation 30 jours plus tard |
| Sauvegardes | 14 sauvegardes glissantes | `SAUVEGARDE_CONSERVATION` | ⚠️ une donnée effacée reste dans les sauvegardes jusqu'à leur rotation (14 jours si quotidiennes) : à mentionner dans la politique de confidentialité |

## 3. Hébergement

| Point | État |
|---|---|
| Hébergeur de l'API et de PostgreSQL | ❌ **non choisi** (atelier T-S16-01). Exigence : hébergement dans l'Union européenne, contrat de sous-traitance (article 28) |
| Sauvegardes hors site | ❌ destination à choisir (UE), chiffrement à mettre en place (voir `REVUE_SECURITE_S16.md`, R7) |
| Prestataire de paiement | ⚠️ non choisi (ADR-23) : vérifier la localisation des données et le contrat |
| Envoi des e-mails | ⚠️ en développement, affichage console : choisir un fournisseur UE |
| Transport | ✅ HSTS en production ; TLS à porter par le proxy |

## 4. Droits des personnes et effacement

| Droit | Mise en œuvre | Test | État |
|---|---|---|---|
| Accès et portabilité | Export JSON immédiat de toutes les données du compte, abonnements, paiements, factures et avoirs compris | `test_droits_administration.py`, `test_gestion.py::test_export_rgpd_remboursements_et_avoirs`, `test_systeme.py` | ✅ |
| Rectification | Demande traitée par un administrateur ; profil modifiable par l'utilisateur | `test_droits_administration.py` | ✅ |
| Effacement | Anonymisation sous 30 jours : identité remplacée, profils, liens, groupes, tentatives, sessions et jetons supprimés ; preuves (consentements, audit) rattachées à un compte anonyme | `test_rgpd_audit.py`, `test_systeme.py` | ✅ |
| Effacement et factures | Les factures gardent le nom du client (obligation comptable) | — | ⚠️ à expliquer dans la politique de confidentialité |
| Opposition, limitation | Demande « autre droit » traitée par un administrateur | `test_droits_administration.py` | ✅ |
| Mineurs | Consentement parental avant activation des moins de 15 ans | `test_parcours_consentements.py` | ✅ |

## Synthèse des écarts

| # | Écart | Responsable proposé | Échéance |
|---|---|---|---|
| E1 | Hébergeur UE et contrat article 28 | Chef de projet, DPO | Avant mise en production |
| E2 | Durée de conservation du journal d'audit et purge par lot | DPO, équipe backend | Sprint suivant |
| E3 | Politique pour les comptes inactifs | DPO, Product Owner | Sprint suivant |
| E4 | Archivage puis purge des données comptables après 10 ans | DPO | Avant la première clôture |
| E5 | Sauvegardes chiffrées et hors site (UE) | Exploitation | Avant mise en production |
| E6 | Politique de confidentialité : sauvegardes, factures, durées | DPO | Avant mise en production |
| E7 | Fournisseurs e-mail et paiement (localisation, contrat) | Chef de projet | Avant ouverture des abonnements |
