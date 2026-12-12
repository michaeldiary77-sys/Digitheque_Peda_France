# ADR-14 — Journal d'audit non modifiable, effacement par anonymisation, périmètres d'administration

- **Statut** : Proposé (12/12/2026), à valider par l'équipe (PO et juriste pour H2, H16, Q-06)
- **Source** : plan de sprints S5 ; C4, C35, C36, C70, C71 ; H2, H16 ; Q-06 ; annexe A (profil administrateur)

## Contexte
Le Sprint 5 ouvre les droits RGPD (S5-1), la consultation du journal (S5-2) et la
modification des rôles par un administrateur (S5-3). Trois choix structurent ces fonctions :
comment garantir que le journal fait foi, comment effacer un compte alors que les clés
étrangères sont en `RESTRICT`, et qui peut administrer quoi.

## Décision
**Journal non modifiable (H16)** — migration `0007_audit_immuable`
- Un déclencheur PostgreSQL refuse tout `UPDATE` et tout `DELETE` sur `evenement_audit`,
  même en SQL direct. L'API ne fait qu'ajouter des événements et lire le journal.
- La durée de conservation reste à décider (H16). Une purge passera par une migration ou
  une fonction de maintenance explicite, jamais par l'API.

**Effacement = anonymisation partielle (C4, Q-06)**
- Le compte n'est pas supprimé : consentements, demandes de droits et événements d'audit
  restent rattachés à son identifiant (preuves, `RESTRICT`).
- Données effacées : e-mail remplacé par `<id>@anonyme.invalid`, nom et prénom remplacés par
  « Anonyme », date de naissance, toutes les lignes de profil, liens parent-enfant,
  rattachements tuteur, sessions, liens de réinitialisation. L'adresse du parent est aussi
  effacée dans les demandes d'accord parental qui la contiennent.
- Le mot de passe est remplacé par un secret aléatoire inconnu et le compte est `SUSPENDU` :
  plus aucune connexion possible.
- L'utilisateur est prévenu par e-mail avant l'effacement de son adresse.
- Le droit d'accès est servi immédiatement (export JSON, sans empreinte ni secret) ;
  effacement, rectification et autre droit sont traités par un administrateur. Délai de
  30 jours (H2), échéance calculée et signalée `en_retard`.

**Administration par périmètre**
- Rôle `ADMINISTRATEUR` + compte `ACTIF` + périmètre dans `profil_administrateur.perimetre` :
  `COMPTES_ROLES`, `JOURNAL_AUDIT`, `DROITS_RGPD`.
- Le rôle `ADMINISTRATEUR` ne s'attribue pas par l'API et un compte administrateur ne s'y
  modifie pas : création par `scripts/creer_admin.py`, sur le serveur.
- Changement de rôle : ancien et nouveau rôle (et motif) dans `details` (C71), auteur =
  administrateur, sessions du compte fermées, profil du nouveau rôle à compléter. La date de
  naissance est effacée quand le compte quitte le rôle Apprenant (CHECK du Sprint 1).
- Suspension et réactivation tracées de la même façon ; la suspension ferme les sessions.

## Alternatives écartées
- **Droits SQL (REVOKE UPDATE, DELETE)** : dépend du rôle PostgreSQL utilisé au déploiement ;
  le déclencheur protège quel que soit le compte de connexion.
- **Suppression physique** avec `ON DELETE CASCADE` : ferait disparaître les preuves de
  consentement et le journal (H16).
- **Tout administrateur peut tout faire** : le profil prévoit déjà un périmètre ; l'ignorer
  donnerait l'accès au journal à qui ne gère que les comptes.

## Conséquences
- Le `downgrade` de `0007` retire le déclencheur.
- Les profils des rôles attribués (concepteur, relecteur, administrateur d'établissement)
  restent à compléter par une route dédiée (hors backlog S5).
- La consultation du journal n'est pas elle-même tracée ; à ajouter si le juriste le demande.
