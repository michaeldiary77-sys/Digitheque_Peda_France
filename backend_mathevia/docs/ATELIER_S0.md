# Atelier Sprint 0 — 2 heures

Public : toute l'équipe. Objectif : connaître le vocabulaire et estimer le backlog S1–S5.

## 0:00 — 0:20 · Vocabulaire Scrum et cycle en V

- **Produit** : AutoPed, plateforme pédagogique de mathématiques.
- **Product Owner / chef de projet** : arbitre le backlog et valide la Definition of Done.
- **Scrum Master** : veille au déroulé des cérémonies et lève les bloquants.
- **Sprint** : itération de 2 semaines ; 17 sprints prévus (S0 à S16), environ 34 semaines.
- **Backlog produit** : liste ordonnée de stories ; **backlog de sprint** : ce qui est engagé.
- **User story** : « En tant que ..., je veux ..., afin de ... ».
- **Point** : estimation relative, suite de Fibonacci 1, 2, 3, 5, 8, 13.
- **DoD** : voir le fichier DEFINITION_OF_DONE.md.
- **Cycle en V et Scrum** : spécification, conception, code, tests, recette ; à chaque sprint, démonstration et rétrospective.

## 0:20 — 0:50 · Écrire des user stories

Exemple tiré du Sprint 0 :

> En tant que développeur, je veux un environnement identique pour tous afin d'éviter « chez moi ça marche ».

Exercice en binôme : reformuler les trois stories suivantes (réponses dans BACKLOG_S1_S5.md) :

1. Inscription d'un visiteur (S2).
2. Connexion et accès refusé 401/403 (S3).
3. Consentement parental pour un élève de moins de 15 ans (S4).

## 0:50 — 1:20 · Planning poker

1. Lire la story ensemble.
2. Chacun choisit une carte (1, 2, 3, 5, 8, 13) sans la montrer.
3. Révéler en même temps, discuter les écarts, re-voter.
4. Noter l'estimation retenue dans BACKLOG_S1_S5.md.

Objectif : backlog S1 à S5 estimé avant la fin du Sprint 0.

## 1:20 — 1:50 · SQL de base, avec des exemples du projet

Les noms de tables ci-dessous sont des propositions à valider en Sprint 1.

SELECT : lire les comptes actifs.

    SELECT id, email, role FROM utilisateur WHERE actif = TRUE;

INSERT : ajouter un compte (la clé primaire est générée par la base).

    INSERT INTO utilisateur (email, role) VALUES ('eleve@example.fr', 'ELEVE');

Clé primaire et clé étrangère : un consentement appartient à un utilisateur.

    CREATE TABLE consentement (
        id INTEGER PRIMARY KEY,
        utilisateur_id INTEGER NOT NULL REFERENCES utilisateur(id),
        type_consentement VARCHAR(50) NOT NULL,
        donne_le TIMESTAMP NOT NULL
    );

Jointure : retrouver les consentements d'un compte.

    SELECT u.email, c.type_consentement
    FROM utilisateur AS u
    JOIN consentement AS c ON c.utilisateur_id = u.id
    WHERE u.email = 'eleve@example.fr';

À retenir : `NOT NULL`, `UNIQUE` et les clés étrangères portent les règles métier dans la base,
pas seulement dans l'interface React.

## 1:50 — 2:00 · Tableau de sprint et cérémonies

- Colonnes : **À faire / En cours / Terminé** (LibreOffice Calc, papier ou GitHub Projects).
- Cérémonies : daily court, revue de sprint (démo), rétrospective, refinement du backlog.
- Rythme : 2 semaines par sprint ; S0 se termine quand les stories S1–S5 sont estimées et la DoD signée.
