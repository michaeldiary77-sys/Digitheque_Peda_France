# ADR-23 — Paiement, délai de grâce, factures et renouvellement (conditionnel)

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de
  l'atelier T-S14-01 (prestataire H22, délai de grâce, mentions de facture et TVA), qui
  reste à tenir.
- **Source** : backlog S14 (T-S14-01 à T-S14-13), marqué **conditionnel** ; aucune saisie
  de carte dans l'application (C48, C50) ; ADR-14 (journal), ADR-22 (abonnements).

## Décision
**Prestataire remplaçable** (`app/services/prestataire.py`)
- Le backend ne connaît que l'interface `PrestatairePaiement`. Elle a trois méthodes :
  - `enregistrer_moyen(jeton_client)` ;
  - `debiter(reference, montant, jeton)`, **idempotent par référence** ;
  - `consulter(reference)`.
- Si le prestataire ne répond pas, il lève `PrestataireInjoignable`.
- `PAIEMENT_PRESTATAIRE` vaut `aucun` par défaut : toute demande de paiement répond 503.
- Avec `simulateur`, on utilise un **simulateur hors ligne** pour le développement, les
  tests et la démonstration. Il est refusé en production.
  - Le jeton client choisit le comportement : `sim_ok_4242`, `sim_refus_…`,
    `sim_fonds_…`, `sim_injoignable_…`, `sim_perdu_…` (débit fait, réponse perdue).
  - Le drapeau `panne` simule une panne générale.
- Le prestataire réel n'est pas choisi (H22). Une fois choisi, il suffit d'ajouter une
  classe et de l'enregistrer dans `PRESTATAIRES`, en commençant par son bac à sable.

**Aucun numéro de carte** (table `moyen_paiement`)
- Le frontend confie la carte au prestataire, qui lui rend un jeton. Le backend ne
  reçoit que ce jeton.
- Le backend garde le jeton réutilisable du prestataire, la marque, les 4 derniers
  chiffres et l'échéance de la carte.
- Un numéro de carte est refusé à deux niveaux :
  - à la saisie : erreur 422 ;
  - en base : contrainte `ck_moyen_paiement_jeton_pas_un_numero`.
- Le jeton ne sort jamais de l'API, pas même dans l'export RGPD.

**Pas de double débit** (table `paiement`, `app/services/paiements.py`)
1. Le paiement est enregistré `EN_COURS` avec une **référence unique**. Il est **validé en
   base avant** l'appel au prestataire : il n'y a jamais de débit sans trace.
2. Il ne peut y avoir qu'un paiement `EN_COURS` par abonnement (index unique partiel). Si
   deux demandes arrivent en même temps, la seconde reçoit 409.
3. Si la réponse se perd, le paiement reste `EN_COURS` et l'API répond 503 avec
   `Retry-After`. La tentative suivante **consulte d'abord** le prestataire sur cette
   référence :
   - si le débit est trouvé, il est confirmé sans nouveau débit ;
   - si rien n'est trouvé, le paiement devient `NON_ABOUTI` et une nouvelle tentative est
     faite.
4. Il ne peut y avoir qu'un paiement `REUSSI` par période (index unique partiel).
- Une annulation est refusée tant qu'un paiement est `EN_COURS`.

**Statuts de l'abonnement** (fonction pure `etat_suivant`, testée cas par cas)

| Statut              | Paiement réussi | Paiement échoué        | Fin de grâce | Échéance sans renouvellement |
|---------------------|-----------------|------------------------|--------------|------------------------------|
| EN_ATTENTE_PAIEMENT | ACTIF           | EN_ATTENTE_PAIEMENT    | —            | —                            |
| ACTIF               | ACTIF           | ACTIF (délai de grâce) | SUSPENDU     | RESILIE                      |
| SUSPENDU            | ACTIF           | SUSPENDU               | —            | RESILIE                      |

- `EN_ATTENTE_PAIEMENT` peut aussi devenir `ANNULE` par annulation. `RESILIE` et `ANNULE`
  sont terminaux. Toute autre transition répond 409.
- La période payée est enregistrée dans `fin_periode` :
  - à la première période ou à une reprise, elle part du moment du paiement ;
  - à un renouvellement, elle **suit la précédente sans trou**.
- Une période dure 1 mois ou 1 an, au même jour. Si ce jour n'existe pas dans le mois,
  on prend le dernier jour : 31 janvier + 1 mois donne le 28 ou le 29 février.

**Échec et délai de grâce** (`DELAI_GRACE_JOURS`, 7 jours provisoirement)
- Un renouvellement refusé, ou une carte absente, désactivée ou expirée, laisse
  l'abonnement `ACTIF`, avec `date_fin_grace` égale à l'échéance plus le délai. L'accès
  reste ouvert pendant ce délai.
- Chaque passage du traitement des échéances réessaie le paiement, mais **le délai ne
  repart pas**.
- Pendant le délai, l'abonné peut régulariser avec une autre carte : la période payée
  suit l'échéance.
- À la fin du délai, l'abonnement passe en `SUSPENDU`. Le paiement suivant le réactive
  (motif `REPRISE`), avec une nouvelle période qui part de ce paiement.
- Si le prestataire est injoignable, rien ne change et on réessaie au passage suivant.
  Le délai de grâce ne commence pas, car l'abonné n'y est pour rien.

**Renouvellement automatique** (`scripts/echeances.py` ou `POST /admin/echeances`)
- Il est à planifier une fois par jour. Pour chaque abonnement `ACTIF` arrivé à
  échéance :
  - il renouvelle **seulement si l'abonnement n'est pas résilié**
    (`renouvellement_auto`) ;
  - sinon, il le passe en `RESILIE`, avec `date_fin` égale à la fin de la période payée.
- Le traitement est **idempotent** : un abonnement renouvelé n'est plus à échéance.
- La demande de résiliation par l'abonné arrive au Sprint 15. En attendant, seul
  l'effacement RGPD met `renouvellement_auto` à faux.

**Factures** (table `facture`, `app/services/facture_pdf.py`)
- Une facture est émise pour **chaque paiement réussi**, dans la même transaction.
- Son numéro est `F-AAAA-NNNNNN`, **sans trou** par année. Il est pris sous un verrou de
  transaction (`pg_advisory_xact_lock`), et `uq_facture_annee_rang` sert de filet.
- Le contenu est **figé** à l'émission : émetteur, client, désignation et période,
  montants HT, TVA et TTC (`ck_facture_montants` : HT + TVA = TTC), mentions.
- Le déclencheur `facture_immuable` **refuse toute modification et toute suppression**.
- Le PDF (une page A4, sans dépendance externe) est recalculé à chaque demande depuis ces
  colonnes. Il est identique octet pour octet.
- Les mentions **provisoires**, à valider en atelier, sont les suivantes :
  - toujours : facture acquittée (date, carte), taux de TVA, absence d'escompte ;
  - pour un établissement, en plus : pénalités de retard et indemnité forfaitaire de 40 €
    (art. L441-10 et D441-5 du Code de commerce).
- Les coordonnées de l'émetteur viennent de `FACTURE_*` (`.env`). Elles valent « à
  compléter » tant que l'atelier n'a pas eu lieu.

**Journal** (ADR-14)
- Type `PAIEMENT` : `PAIEMENT_REUSSI`.
- Type `ECHEC_PAIEMENT` : `PAIEMENT_REFUSE`, `PRESTATAIRE_INJOIGNABLE`,
  `RENOUVELLEMENT_SANS_MOYEN`, `ABONNEMENT_SUSPENDU`.
- Type `RESILIATION` : `ABONNEMENT_TERMINE`.

**RGPD**
- L'export inclut les cartes (sans le jeton), les paiements et les factures.
- À l'effacement :
  - les cartes sont désactivées et les abonnements souscrits ne se renouvellent plus :
    plus aucun débit n'a lieu ;
  - les paiements et les factures sont **conservés**, car la conservation comptable dure
    10 ans. Le nom figé dans les factures reste.

## Alternatives écartées
- **Saisie de la carte dans l'application** : elle exigerait la conformité PCI-DSS
  complète, et elle est contraire à C48 et C50.
- **Appeler le prestataire avant d'enregistrer le paiement** : si la réponse se perd,
  aucune trace ne permettrait de savoir s'il a débité, ce qui mène au double débit.
- **PDF stocké en base** : il serait redondant avec les colonnes figées. Le recalcul
  déterministe suffit, et l'immuabilité porte sur les données.
- **Séquence PostgreSQL pour la numérotation** : elle laisse des trous en cas
  d'annulation de transaction.
- **Statut `EN_GRACE` en plus** : il changerait les index « en cours » et l'accès.
  L'abonnement reste `ACTIF`, avec `date_fin_grace`.

## Conséquences
- Le Sprint 15 apporte :
  - le changement d'offre et la résiliation (`renouvellement_auto`) ;
  - les remboursements ;
  - l'attribution des places ;
  - l'accès aux ressources « abonnés » pour un abonnement `ACTIF`, délai de grâce compris.
- Le jour du choix du prestataire (H22), il faut :
  - ajouter une classe de prestataire et la tester d'abord dans son bac à sable ;
  - ajouter le webhook de notification du prestataire, qui pourra lever le doute à la
    place de la consultation.
