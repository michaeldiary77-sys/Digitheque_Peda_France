# Guide de formation — exploitation et administration d'AutoPed (Sprint 16, T-S16-10)

Public :
- les administrateurs de la plateforme ;
- l'équipe qui reprend le backend.

Durée conseillée : une demi-journée, sur un poste de recette avec la base de démonstration
(`python scripts/seed_dev.py`, comptes fictifs en `.invalid`).

## Module 1 — Comprendre la plateforme (30 min)

| Fonction | Ce qu'elle fait | Qui |
|---|---|---|
| F1 Comptes | Inscription, connexion, consentements, profils, accord parental avant 15 ans | Tous |
| F2 RGPD et administration | Export immédiat, demandes traitées sous 30 jours, journal d'audit | Administrateur (périmètre `DROITS_RGPD`, `JOURNAL_AUDIT`…) |
| F3 Catalogue | Ressources, compilation LaTeX isolée, relecture, droits d'auteur, publication | Concepteur, relecteur, administrateur des contenus |
| F4 Quiz | QCM et questions numériques, correction automatique, reprise | Concepteur, apprenant |
| F5 Suivi | Groupes, affectations, progression, parcours, parents et tuteurs | Enseignant, parent, tuteur |
| F6 Abonnements (conditionnel) | Offres, CGV, paiement, factures, places, remboursements | Administrateur des offres, établissement |

Exercice : suivre `tests/test_systeme.py` et nommer, à chaque étape, le rôle qui agit.

## Module 2 — Tâches d'administration courantes (1 h)

1. **Créer un administrateur** : seul le script le peut
   (`python scripts/creer_admin.py EMAIL NOM PRENOM --perimetre …`). Le rôle ne s'attribue
   jamais par l'API.
2. **Traiter une demande RGPD** : `GET /admin/droits-rgpd`, puis traiter la demande avant
   l'échéance. L'effacement est une anonymisation : les factures gardent le nom du client,
   par obligation comptable.
3. **Publier une ressource** : la relecture la valide, puis l'administrateur des contenus
   renseigne les droits d'auteur et publie.
4. **Consulter le journal d'audit** : il est non modifiable, même par un administrateur.
   On y lit les connexions, les échecs, les verrous (`CONNEXION_BLOQUEE`), les droits, les
   paiements et les remboursements.
5. **Abonnements** (si ouverts) :
   - tableau de bord `GET /admin/tableau-de-bord` ;
   - échéances ;
   - remboursement : il crée un avoir, la facture d'origine n'est jamais modifiée ;
   - litiges.

Exercice : effacer un compte de démonstration, puis vérifier dans l'audit et dans l'export
qu'il ne reste aucune donnée identifiante.

## Module 3 — Exploitation (1 h)

| Tâche | Commande | Fréquence |
|---|---|---|
| Échéances des abonnements | `python -m scripts.echeances` | Quotidienne |
| Purge des sessions et jetons échus | `python -m scripts.purge` | Quotidienne |
| Sauvegarde | `python -m scripts.sauvegarde sauvegarder` | Quotidienne |
| Essai de restauration | `restaurer` puis `verifier` dans une base jetable | Mensuelle |
| Mesure des temps de réponse | `python -m scripts.mesure_temps --url …` | À chaque version |
| Mise à jour du schéma | `alembic upgrade head` (après sauvegarde) | À chaque version |

Exercice : sauvegarder la base de démonstration, la restaurer dans `autoped_restauration`,
puis lancer `verifier`. Résultat attendu : « Restauration conforme ».

**Incidents fréquents**

| Symptôme | Cause probable | Action |
|---|---|---|
| 429 en rafale pour tout un établissement | Tous les postes sortent par la même IP | Relever `LIMITE_GENERALE_PAR_MINUTE`, ou passer `PROXY_DE_CONFIANCE=oui` derrière le proxy |
| « Trop de tentatives sur ce compte » | 10 échecs en 15 minutes | Attendre 15 minutes ou réinitialiser le mot de passe ; regarder l'audit (attaque ?) |
| 503 sur les paiements | Prestataire absent ou injoignable | Vérifier `PAIEMENT_PRESTATAIRE` ; les paiements en doute sont levés automatiquement |
| `pg_restore` refuse le fichier | Client PostgreSQL plus ancien que le serveur | Installer `postgresql-client-18`, définir `PG_BIN` |
| Compilation LaTeX en 503 | Compilateur désactivé ou bubblewrap absent | Voir ADR-16, `LATEX_COMPILATEUR` et `LATEX_BAC_A_SABLE` |

## Module 4 — Pour l'équipe de développement (1 h)

- Les règles du dépôt :
  - une branche par sprint ;
  - CI verte avant fusion ;
  - ruff (100 colonnes) ;
  - noms de contraintes explicites (ADR-07) ;
  - migrations écrites à la main et chaînées (ADR-08) ;
  - données de test fictives en `.invalid` (ADR-10).
- Toute nouvelle route demande :
  - un résumé (`summary`) ;
  - un test ;
  - la régénération du contrat (`python -m scripts.export_openapi`), que la CI vérifie.
- Toute nouvelle table demande :
  - sa migration ;
  - la mise à jour de `tests/test_schema.py` ;
  - une annexe dans le dictionnaire de données ;
  - son traitement dans l'export et l'effacement RGPD (`app/services/droits.py`).
- La traçabilité des exigences se trouve dans `MATRICE_EXIGENCES.md` : ajouter une ligne
  par exigence nouvelle.

## Évaluation
À l'issue de la formation, chaque participant doit savoir, sans aide :
- [ ] traiter une demande d'effacement ;
- [ ] retrouver un événement dans le journal d'audit ;
- [ ] faire une sauvegarde puis une restauration vérifiée ;
- [ ] expliquer un 429 à un utilisateur ;
- [ ] mesurer les temps de réponse et les comparer aux seuils.
