# ADR-24 — Gestion des abonnements, places, remboursements et accès « abonnés » (conditionnel)

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de
  l'atelier T-S15-01 (date d'effet du changement d'offre, remboursement, rétractation,
  H24), qui reste à tenir.
- **Source** : backlog S15 (T-S15-01 à T-S15-12), marqué **conditionnel** ; C24 (places
  et groupes) ; ADR-15 (droits d'accès), ADR-20 (groupes), ADR-22 et ADR-23.

## Décision
**Accès « abonnés »** (`app/services/acces.py`, T-S15-06)
- Une ressource `ABONNE` est ouverte à qui **tient une place** sur un abonnement en
  vigueur. Le souscripteur n'a pas d'accès s'il n'a pas de place : un parent qui paie
  pour son enfant n'en a pas, alors que l'enfant en a une.
- La décision reste une fonction pure, `verifier_droits_acces(acces, utilisateur,
  état)`. Ses 27 combinaisons sont testées.

| État de l'abonnement | Ressource `ABONNE` |
|---|---|
| `ACTIF` (y compris pendant le délai de grâce, ou résilié avant l'échéance) | autorisée |
| `SUSPENDU` (impayé après le délai de grâce, ou litige perdu) | 403 `ABONNEMENT_SUSPENDU` |
| `AUCUN` (pas de place, en attente de paiement, résilié, annulé) | 403 `ABONNEMENT_REQUIS` |

- L'état est lu **sans attendre le traitement quotidien** des échéances : une résiliation
  échue coupe l'accès tout de suite, et un délai de grâce écoulé vaut suspension.

**Résiliation** (T-S15-03)
- Un abonnement `ACTIF` ne se renouvelle plus (`renouvellement_auto` passe à faux), mais
  **l'accès reste ouvert jusqu'à l'échéance**. Le traitement des échéances le passe
  ensuite en `RESILIE`.
- La résiliation s'annule tant que l'échéance n'est pas passée.
- Un abonnement `SUSPENDU` est résilié tout de suite (nouvelle transition `RESILIATION`).

**Changement d'offre** (proposition H24)
- Il prend **effet à la prochaine échéance**, sans prorata ni remboursement. Le paiement du
  renouvellement se fait au nouveau prix (`id_offre_suivante`).
- La nouvelle offre doit être active et destinée au même type de titulaire.
- Pour un établissement, elle doit compter au moins autant de places que celles
  attribuées, sinon le changement est refusé (dépassement). Le même contrôle est refait à
  l'échéance : si l'offre a été désactivée ou si les places manquent, le changement est
  abandonné et journalisé.
- Le changement d'offre peut être retiré avant l'échéance. La résiliation l'efface.

**Carte des renouvellements** : le souscripteur choisit une autre de ses cartes valides
(`PUT /souscriptions/{id}/moyen-paiement`).

**Places de l'établissement** (`app/services/places.py`, T-S15-04, C24)
- L'administrateur de l'établissement attribue une place à un apprenant actif, par son
  adresse, et peut libérer une place.
- Il peut aussi **rattacher un groupe**, en indiquant l'identifiant que l'enseignant lui a
  communiqué :
  - chaque membre reçoit une place ;
  - les membres ajoutés ensuite en reçoivent une s'il en reste ;
  - retirer un membre libère sa place, et détacher ou supprimer le groupe libère toutes
    les siennes.
- L'enseignant voit `rattache_abonnement` sur son groupe.
- **Dépassement refusé** :
  - une attribution sans place libre répond 409 ;
  - le rattachement d'un groupe trop grand est refusé en entier, sans rien attribuer ;
  - un membre ajouté au-delà des places reste membre, mais n'a pas de place.
- Une place libre est prise sous verrou (`FOR UPDATE SKIP LOCKED`).

**Remboursements et avoirs** (`app/services/remboursements.py`, T-S15-05)
- Un remboursement suit les mêmes règles que le paiement (ADR-23) :
  - il est enregistré `EN_COURS`, avec une référence unique, avant l'appel au
    prestataire ;
  - il ne peut y avoir qu'un remboursement `EN_COURS` par paiement ;
  - si la réponse se perd, on consulte le prestataire avant de réessayer ;
  - le total remboursé ne dépasse jamais le montant payé (contrôle sous verrou).
- Le prestataire gagne une méthode `rembourser`, idempotente ; le simulateur la fournit.
- Chaque remboursement réussi donne un **avoir** `A-AAAA-NNNNNN` :
  - il est numéroté sans trou et il est immuable (déclencheur `avoir_immuable`) ;
  - le hors-taxes est calculé au prorata de la facture ;
  - il référence la facture d'origine, qui **reste inchangée**.
- Les remboursements sont faits par un administrateur. Les motifs sont geste commercial,
  erreur, rétractation et litige.

**Rétractation** (proposition H24, à valider par le juriste)
- Un particulier peut se rétracter si son abonnement n'a connu que son premier paiement,
  dans un délai de `DELAI_RETRACTATION_JOURS` (14 jours) après ce paiement.
- Il est remboursé en entier et l'abonnement passe tout de suite en `RESILIE`
  (transition `RETRACTATION`).

**Litiges**
- Un litige est saisi par un administrateur à partir de l'avis du prestataire.
- S'il est **perdu**, la banque a déjà rendu l'argent. On enregistre alors, sans appel au
  prestataire :
  - un remboursement `REUSSI` (motif `LITIGE`) ;
  - un avoir ;
  - le passage d'un abonnement `ACTIF` en `SUSPENDU` (transition `LITIGE_PERDU`).

**Tableau de bord** (`GET /admin/tableau-de-bord`, T-S15-07)
- Il est réservé au périmètre `OFFRES_ABONNEMENTS`.
- Il affiche :
  - les abonnements par statut ;
  - les encaissements et remboursements du mois et au total ;
  - les refus des 30 derniers jours ;
  - les paiements en suspens ;
  - les renouvellements à 7 jours et les résiliations en attente ;
  - les litiges ouverts ;
  - les places ;
  - les 20 derniers événements d'audit (souscription, paiement, échec, résiliation,
    remboursement).

**Journal** : chaque écriture est journalisée :
- types `RESILIATION`, `SOUSCRIPTION` (changement d'offre, carte) et `REMBOURSEMENT`
  (remboursement, litige) ;
- l'auteur est l'abonné, l'administrateur ou le système.

**RGPD**
- L'export inclut les remboursements, les avoirs et les places tenues.
- L'effacement libère les places. Remboursements et avoirs sont conservés, comme les
  factures (10 ans).

## Alternatives écartées
- **Changement d'offre immédiat avec prorata** : il faudrait des factures et avoirs
  partiels à chaque changement, avec des arrondis délicats. L'effet à l'échéance est plus
  simple et plus lisible.
- **Modifier la facture lors d'un remboursement** : c'est interdit, une facture émise est
  définitive. L'avoir la corrige.
- **Accès donné au souscripteur** : un parent ou un directeur n'est pas l'apprenant. Seule
  la place compte.
- **Rattacher un groupe sans limite** : les places sont payées ; le dépassement est refusé.

## Conséquences
- À valider en atelier et avec le juriste :
  - la rétractation (renonciation possible pour un contenu numérique) ;
  - la date d'effet du changement d'offre ;
  - le partage de l'identifiant d'un groupe.
- Le webhook du prestataire réel (H22) pourra créer les litiges automatiquement.
- Les ressources `ABONNE` deviennent accessibles dès qu'un abonnement est payé : il faut
  ouvrir les drapeaux `ABONNEMENTS_OUVERTS` et `PAIEMENT_PRESTATAIRE` seulement après la
  validation des CGV.
