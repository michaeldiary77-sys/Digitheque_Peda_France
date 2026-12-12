# Procès-verbal de recette — backend AutoPed (Sprint 16, T-S16-11)

> **Statut : à signer.**
> Ce PV est préparé à partir des résultats automatiques de la branche
> `sprint16/durcissement-recette`. La recette fonctionnelle par le Product Owner, les
> décisions de l'atelier T-S16-01 et les signatures restent à faire. Les cases « Décision »
> sont à remplir en séance.

## 1. Objet et périmètre

| Élément | Valeur |
|---|---|
| Produit | AutoPed, backend (API FastAPI, PostgreSQL 18) |
| Version recettée | `main` après fusion du Sprint 16 (révision de schéma `0017_remboursements_places`) |
| Périmètre | F1 à F6 (découpage provisoire, voir `MATRICE_EXIGENCES.md`), S1 à S16 |
| Hors périmètre | Frontend ; prestataire de paiement réel (simulateur seulement) ; assistant IA (désactivé) |
| Environnement | ☐ Recette sur l'hébergement retenu ☐ Poste de développement (provisoire) |
| Date de la séance | ____ / ____ / ______ |

## 2. Résultats des contrôles automatiques

| Contrôle | Attendu | Résultat | Preuve |
|---|---|---|---|
| Tests automatiques (CI) | 100 % verts, LaTeX et sauvegarde obligatoires | À reporter depuis la CI de la PR du Sprint 16 | GitHub Actions |
| Matrice exigences → tests | Chaque exigence a un test | 40 sur 40 | `MATRICE_EXIGENCES.md` |
| Parcours de bout en bout F1 → F6 | Sans anomalie | Conforme | `tests/test_systeme.py` |
| Revue de sécurité | Points critiques corrigés | 7 corrigés, 0 critique ouvert, 7 risques suivis | `REVUE_SECURITE_S16.md` |
| Sauvegarde et restauration | Restauration identique | Conforme (données, révision, déclencheurs) | `tests/test_sauvegarde.py` |
| Vérification RGPD | Écarts notés | 7 écarts (E1 à E7) | `VERIFICATION_RGPD_S16.md` |
| Temps de réponse | Seuils comparés | Conformes sur le poste de développement ; à refaire en recette | `MESURES_PERFORMANCES.md` |
| Contrat d'API | Publié et à jour | 147 opérations | `openapi.json`, `API_ROUTES.md` |

## 3. Anomalies

Classement :
- **bloquante** : empêche la mise en service ;
- **majeure** : contournable, à corriger avant ouverture au public ;
- **mineure**.

| # | Description | Classe | Statut |
|---|---|---|---|
| A1 | Pas de limite de débit sur la connexion ni sur le paiement | Bloquante | Corrigée (S16) |
| A2 | Le verrou de compte révélait les adresses inscrites | Majeure | Corrigée (S16) |
| A3 | Réponses 429 et 413 sans en-têtes de sécurité | Mineure | Corrigée (S16) |
| A4 | Sessions et jetons expirés jamais supprimés | Mineure | Corrigée (S16, `scripts/purge.py`) |
| A5 | Hébergeur UE non choisi, sauvegardes non chiffrées ni hors site | Bloquante **pour la production** | Ouverte : E1, E5, R7 |
| A6 | Durées de conservation de l'audit et des comptes inactifs non fixées | Majeure | Ouverte : E2, E3 |
| A7 | Seuils de performance non mesurés sur l'environnement cible | Majeure | Ouverte |
| … | Anomalies relevées en séance | | |

## 4. Recette fonctionnelle (à dérouler en séance)

| Scénario | Rôle | Résultat |
|---|---|---|
| S-1 Inscription d'un apprenant de 12 ans, accord parental, activation | Apprenant, parent | ☐ OK ☐ KO |
| S-2 Recherche au catalogue, consultation d'une ressource publique, refus d'une ressource « abonnés » | Visiteur, apprenant | ☐ OK ☐ KO |
| S-3 Conception, relecture et publication d'un quiz | Concepteur, relecteur, administrateur | ☐ OK ☐ KO |
| S-4 Groupe, affectation, passage du quiz, suivi par l'enseignant | Enseignant, apprenant | ☐ OK ☐ KO |
| S-5 Souscription, paiement, facture PDF, accès « abonnés » (si ouverts) | Parent, établissement | ☐ OK ☐ KO ☐ Sans objet |
| S-6 Rétractation sous 14 jours, avoir (si ouverts) | Parent | ☐ OK ☐ KO ☐ Sans objet |
| S-7 Export RGPD puis effacement traité par l'administrateur | Apprenant, administrateur | ☐ OK ☐ KO |
| S-8 Sauvegarde puis restauration vérifiée | Exploitation | ☐ OK ☐ KO |

## 5. Décision

☐ **Recette prononcée sans réserve**
☐ **Recette prononcée avec réserves** (anomalies ouvertes listées ci-dessus, avec échéance)
☐ **Recette refusée** (motif : ______________________________)

Réserves et échéances : ____________________________________________________________

## 6. Signatures

| Rôle | Nom | Date | Signature |
|---|---|---|---|
| Product Owner | | | |
| Chef de projet | | | |
| Responsable technique backend | | | |
| Délégué à la protection des données | | | |
