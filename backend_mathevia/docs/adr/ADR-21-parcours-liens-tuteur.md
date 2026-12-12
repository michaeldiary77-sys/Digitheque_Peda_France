# ADR-21 — Parcours ordonnés, lien parent-enfant vérifié, tuteur et orientation

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S12-01 (périmètre du tuteur H12, preuve du lien parent-enfant), qui reste à tenir.
- **Source** : backlog S12 (T-S12-01 à T-S12-12) ; rappels du frontend : parcours
  ordonnés (C27, C28), progression des enfants liés uniquement (C19), périmètre du
  tuteur non défini (H12) ; ADR-13, ADR-14, ADR-20.

## Décision
**Lien parent-enfant : aucun accès sans vérification (T-S12-05)**
- Le parent déclare ses enfants dans son profil (Sprint 2) ou par
  `POST /parent/enfants`, avec l'attestation d'autorité parentale. Le lien est créé
  `EN_ATTENTE`.
- Il passe `VERIFIE` par l'un de ces moyens :
  - `ACCORD_PARENTAL` : l'enfant a un accord parental **confirmé** donné depuis l'adresse
    de ce parent (Sprint 4). C'est contrôlé à la déclaration et à chaque lecture, donc un
    accord donné plus tard vérifie le lien ;
  - `CONFIRMATION_APPRENANT` : l'enfant **de 15 ans ou plus** confirme le lien lui-même.
- **Avant 15 ans, seule la première voie existe** : un adulte inconnu ne peut pas se
  faire confirmer par un enfant.
- Un refus de l'enfant supprime le lien et il est journalisé. Les liens créés avant ce
  sprint (migration 0014) passent `EN_ATTENTE`.
- Soumettre à nouveau le profil du parent garde la vérification des enfants toujours
  déclarés et retire les autres.
- Le parent voit la progression d'un enfant (`GET /parent/enfants/{id}/progression`) :
  le même calcul que pour l'apprenant (C22, ADR-20), avec l'état de ses affectations.
  Sans lien vérifié, la réponse est **403**.

**Tuteur (H12, proposition)**
- Le tuteur déclare ses apprenants dans son profil. Le rattachement reste `EN_ATTENTE`
  jusqu'à son acceptation :
  - par l'apprenant de 15 ans ou plus (`CONFIRMATION_APPRENANT`) ;
  - avant 15 ans, par **son parent au lien vérifié** (`CONFIRMATION_PARENT`).
- **Strict nécessaire** : le pourcentage par notion, et rien d'autre (ni scores, ni
  dates, ni affectations, ni groupes). Ces données ne sont plus visibles si le compte
  n'est pas actif ou si le consentement est retiré (même règle qu'ADR-20).
- **Orientation** (table `orientation`) : le tuteur au rattachement accepté adresse un
  message (1 000 caractères au plus) et, s'il le veut, une ressource publiée.
  L'apprenant le lit (`GET /orientations`) et le marque lu.

**Parcours ordonnés (C27, C28)** (tables `parcours`, `element_parcours`)
- L'enseignant construit une suite ordonnée de ressources **publiées**, de tout type,
  chacune une fois, 50 au plus.
- L'ordre est unique par parcours (`uq_element_parcours_parcours_ordre`, différée).
  Réordonner remplace la liste entière.
- Un parcours s'affecte à un groupe comme une ressource : `affectation.id_parcours`,
  avec `ck_affectation_une_cible` (une ressource **ou** un parcours). Un parcours vide
  n'est pas affecté.
- Pour l'apprenant d'un groupe concerné, `GET /parcours/{id}` donne l'état de chaque
  étape :
  - un quiz est `FAIT` quand il est terminé depuis l'affectation ;
  - une autre ressource est `NON_SUIVI` ;
  - l'**étape courante** est le premier quiz non fait.
  Les étapes suivantes ne sont pas verrouillées (proposition).
- L'affectation d'un parcours est `FAIT` quand tous ses quiz le sont.

**Effacement RGPD (complète ADR-14 et ADR-20)** : les parcours d'un enseignant effacé
et les orientations données ou reçues sont supprimés. Les liens et les rattachements
l'étaient déjà. L'export inclut les parcours et les orientations.

## Alternatives écartées
- **Pièce justificative (livret de famille)** : donnée sensible à stocker et à
  contrôler à la main. L'accord parental par e-mail (Sprint 4) apporte déjà une preuve.
- **Confirmation par l'enfant de moins de 15 ans** : il pourrait accepter un adulte qu'il
  ne connaît pas.
- **Tuteur avec la même vue que l'enseignant** : plus que le strict nécessaire pour
  orienter.
- **Étapes verrouillées tant que la précédente n'est pas faite** : cela bloquerait sur
  un exercice non suivi ; à rouvrir avec les enseignants.

## Conséquences
- Le profil Parent du Sprint 2 reste valide, mais il ne donne plus accès à rien sans
  vérification.
- Les liens et rattachements vérifiés servent aussi au suivi des affectations par le
  parent.
- Reste à faire : retrait d'un lien vérifié par le parent ou par l'enfant majeur,
  notification par e-mail des demandes en attente, et suivi des exercices.
