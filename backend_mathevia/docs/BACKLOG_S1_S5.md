# Backlog estimé — Sprints 1 à 5 (zone 1 : accès, compte, conformité RGPD)

Proposition issue du plan de sprints (B4, B5, B6) et des cas d'utilisation listés pour chaque sprint.
**Estimations en points Fibonacci à confirmer lors de l'atelier de planning poker du Sprint 0.**
Les noms de tables et d'endpoints sont des propositions à valider en S1.

## Sprint 1 — Socle de données de la zone 1

| ID | User story | Réf. | Points |
|---|---|---|---|
| S1-1 | En tant que développeur, je veux les tables comptes, sessions et consentements du diagramme 1/10 afin de stocker les données de la zone 1. | Diagramme 1/10 | 5 |
| S1-2 | En tant que responsable technique, je veux les contraintes SQL `UNIQUE`, `NOT NULL` et les clés étrangères afin de garantir les règles même hors de l'API. | B3, H3 | 3 |
| S1-3 | En tant que développeur, je veux une première migration Alembic afin de reproduire le schéma sur chaque poste. | B3 | 3 |
| S1-4 | En tant que testeur, je veux un test d'intégration sur une base vide afin de vérifier que la migration s'applique. | B6 | 3 |

**Total S1 : 14 points.** Démonstration : tables visibles dans pgAdmin.

## Sprint 2 — Inscription et profil par rôle

| ID | User story | Réf. | Points |
|---|---|---|---|
| S2-1 | En tant que visiteur, je veux créer un compte avec mon e-mail afin d'accéder à la plateforme. | DS_01, C63 | 8 |
| S2-2 | En tant qu'utilisateur, je veux compléter mon profil selon mon rôle afin d'être reconnu par la plateforme. | C64, C65, H26 | 5 |

**Total S2 : 13 points.** Démonstration : inscription et profil dans `/docs`.
*Hypothèse H26 : les champs exacts des formulaires par rôle restent à valider.*

## Sprint 3 — Connexion et routes protégées

| ID | User story | Réf. | Points |
|---|---|---|---|
| S3-1 | En tant qu'utilisateur, je veux me connecter afin d'accéder à mon espace. | DS_04, C2 | 5 |
| S3-2 | En tant qu'utilisateur, je veux me déconnecter afin de sécuriser ma session. | DS_06, C3 | 3 |
| S3-3 | En tant qu'utilisateur, je veux réinitialiser mon mot de passe oublié afin de retrouver mon accès. | B5 S3 | 5 |
| S3-4 | En tant que développeur, je veux des routes protégées avec réponses 401/403 afin d'interdire les accès anonymes. | B5 S3 | 5 |

**Total S3 : 18 points.** Démonstration : connexion et accès refusé (401, 403).

## Sprint 4 — Consentements RGPD et parental

| ID | User story | Réf. | Points |
|---|---|---|---|
| S4-1 | En tant qu'utilisateur, je veux donner et retirer mes consentements afin de respecter le RGPD. | DS_02, C1 | 5 |
| S4-2 | En tant que parent, je veux valider le consentement pour mon enfant de moins de 15 ans afin de respecter la loi. | DS_03, C8, H4 | 8 |
| S4-3 | En tant que responsable, je veux tracer les consentements avec leur date afin de prouver l'accord. | B5 S4 | 5 |
| S4-4 | En tant qu'élève mineur, je veux un parcours d'inscription adapté afin de passer par le consentement parental. | B5 S4 | 5 |

**Total S4 : 23 points.** Démonstration : parcours complet d'un élève de moins de 15 ans.
*Hypothèse H4 : moyen de vérification du parent et seuil d'âge exact à valider.*

## Sprint 5 — Droits RGPD, audit et gestion des comptes

| ID | User story | Réf. | Points |
|---|---|---|---|
| S5-1 | En tant qu'utilisateur, je veux exercer mes droits d'accès et de suppression afin de respecter le RGPD. | C4, H2 | 5 |
| S5-2 | En tant qu'administrateur, je veux consulter le journal d'audit afin de retracer les modifications. | C35, H16 | 5 |
| S5-3 | En tant qu'administrateur, je veux modifier le rôle d'un compte et le voir dans le journal afin de garder une trace. | C36 | 8 |

**Total S5 : 18 points.** Démonstration : modification de rôle visible au journal.
*Hypothèses H2 (délai de traitement) et H16 (immutabilité et durée de conservation du journal) à trancher.*

## Récapitulatif

| Sprint | Points | Objectif |
|---|---:|---|
| S1 | 14 | Schéma SQL zone 1 versionné |
| S2 | 13 | Inscription et profil par rôle |
| S3 | 18 | Connexion et routes protégées |
| S4 | 23 | Consentements RGPD et parental |
| S5 | 18 | Droits RGPD, audit, gestion des comptes |
| **Total** | **86** | **À confirmer après planning poker** |

Décisions à longue échéance à lancer en parallèle (section C2 du PDF) : paiement en version 1 ou 2,
prestataire de paiement, offres et prix, champs exacts du profil, vérification parentale,
délais RGPD, journal d'audit, taille de l'équipe.
