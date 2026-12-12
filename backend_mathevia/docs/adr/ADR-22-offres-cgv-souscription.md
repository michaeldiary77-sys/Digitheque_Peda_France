# ADR-22 — Offres, CGV et souscription (conditionnel)

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de
  l'atelier T-S13-01 (paiement en version 1 ou 2, offres et prix H19, CGV validées par un
  juriste), qui reste à tenir.
- **Source** : backlog S13 (T-S13-01 à T-S13-11), marqué **conditionnel** ; rappels du
  frontend : zone 7 derrière le drapeau `VITE_FLAG_ABONNEMENT` (H17 à H25), aucune saisie
  de carte dans l'application (C48, C50) ; ADR-14, ADR-15, ADR-21.

## Décision
**Conditionnel : drapeau `ABONNEMENTS_OUVERTS`** (faux par défaut, comme le frontend)
- Les offres (`GET /offres`) et les CGV (`GET /cgv`) se consultent toujours, sans
  connexion. Le catalogue indique `souscription_ouverte`.
- `POST /souscriptions` répond **503** tant que le drapeau est faux.

**Offres** (table `offre`)
- Code unique en majuscules, libellé, titulaire (`PARTICULIER` ou `ETABLISSEMENT`),
  périodicité (mensuelle ou annuelle), places (1 pour un particulier, 1 à 10 000 pour un
  établissement).
- **Prix en centimes hors taxes et taux de TVA**. Le prix **TTC est calculé et affiché**
  (« 7,99 € TTC / mois ») : HT × (1 + TVA / 100), arrondi au centime, demi vers le haut.
  Aucun flottant.
- Gérées par un administrateur du périmètre `OFFRES_ABONNEMENTS`. Chaque création,
  modification, activation ou désactivation est **journalisée** (type OFFRE, prix avant et
  après). Le code ne change pas.
- Une modification de prix ne touche pas les abonnements existants : le prix y est
  **figé** à la souscription.
- Prix de départ **provisoires** (`scripts/offres_depart.py`, TVA 20 %) : à fixer à
  l'atelier (H19).

**CGV** (tables `cgv`, `acceptation_cgv`)
- Chaque version est publiée par un administrateur avec le nom du juriste et la date de
  sa validation (pas dans le futur ; publication postérieure, contrainte en base). Une
  version ne se modifie pas, et la plus récente publiée est en vigueur.
- **Aucune CGV n'est livrée** : le texte doit venir du juriste.
- La souscription exige `cgv_acceptees: true` et la **version exacte** en vigueur.
  L'acceptation enregistre l'abonnement, la version, le compte et la date.
- **Refus ou version périmée : rien n'est créé** (422 ou 409, vérifié avant toute
  écriture).

**Éligibilité (proposition)**
- Offre particulier :
  - un **apprenant majeur** (18 ans : capacité à contracter, distincte du seuil RGPD de
    15 ans) pour lui-même ;
  - ou un **parent au lien vérifié** (ADR-21) pour son enfant.
  - Un **mineur seul est refusé** : 403, `X-Code-Eligibilite: MINEUR_SEUL`. Un âge
    inconnu vaut mineur.
- Offre établissement : l'**administrateur d'établissement** (rôle attribué) au profil
  complet. Le profil `PUT /profil/etablissement` crée ou met à jour l'établissement.
- Les autres rôles sont refusés (`ROLE_NON_ELIGIBLE`), de même qu'un compte inactif.
  Les codes sont donnés dans l'en-tête `X-Code-Eligibilite`.

**Abonnement** (tables `abonnement`, `place`)
- **Titulaire unique** : un apprenant **ou** un établissement
  (`ck_abonnement_titulaire_unique`). Le souscripteur est enregistré à part.
- Un seul abonnement en cours (en attente, actif ou suspendu) par titulaire : index
  uniques partiels, et 409 même en cas de requêtes simultanées.
- Statut à la souscription : **`EN_ATTENTE_PAIEMENT`**. Le souscripteur peut l'annuler
  (`ANNULE`). Les statuts `ACTIF`, `SUSPENDU` et `RESILIE` viendront avec le paiement
  (Sprint 14).
- Places : une place attribuée au bénéficiaire (particulier), ou N places libres
  (établissement), attribuées au Sprint 15 (C24).
- **Aucun accès « abonnés »** n'est ouvert : la vérification des droits (ADR-15) sera
  complétée au Sprint 15, une fois le paiement en place.
- Souscription et annulation sont journalisées (type SOUSCRIPTION).

**RGPD** : l'export inclut les abonnements et les acceptations. À l'effacement, ils sont
**conservés** (preuves du contrat, `RESTRICT`), rattachés au compte anonymisé, comme les
consentements (ADR-14). La durée de conservation légale reste à fixer.

## Alternatives écartées
- **Prix TTC saisi et TVA déduite** : arrondis incohérents d'une période à l'autre. On
  saisit le HT et on calcule le TTC.
- **Acceptation des CGV implicite (case précochée)** : non valable. Le booléen et la
  version sont exigés.
- **Souscription par un mineur de 15 à 17 ans** : la capacité à contracter reste à
  confirmer par le juriste ; refus par prudence.
- **Abonnement à plusieurs titulaires** : la facturation et les places seraient ambiguës.

## Conséquences
- Le Sprint 14 branchera le prestataire de paiement sur les abonnements
  `EN_ATTENTE_PAIEMENT`, sans saisie de carte dans l'application.
- Le Sprint 15 attribuera les places et ouvrira les ressources « abonnés ».
