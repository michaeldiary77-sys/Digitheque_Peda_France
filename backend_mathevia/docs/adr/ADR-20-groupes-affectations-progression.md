# ADR-20 — Groupes, affectations et progression

- **Statut** : Proposé (12/12/2026). Il tient lieu de compte rendu provisoire de l'atelier
  T-S11-01 (données visibles par l'enseignant, effet d'un effacement RGPD sur les
  résultats), qui reste à tenir.
- **Source** : backlog S11 (T-S11-01 à T-S11-12) ; rappels du frontend : une seule
  progression par apprenant (C22), refus d'un mineur sans accord (C23), groupes
  classe ou cohorte (H10), échéance facultative (H11) ; ADR-13, ADR-14, ADR-19.

## Décision
**Groupes** (tables `groupe`, `appartenance_groupe`)
- Un groupe appartient à un seul enseignant ou formateur (rôle `ENSEIGNANT_FORMATEUR`,
  compte actif). Il ne voit que ses groupes : 403 pour ceux d'un autre. Nom unique par
  enseignant, niveau facultatif.
- L'enseignant ajoute un apprenant **par son adresse**. Les réponses sont :
  - 404 si l'adresse ne correspond à aucun apprenant ;
  - **403 avec l'en-tête `X-Code-Acces: CONSENTEMENT_PARENTAL_REQUIS`** pour un
    apprenant de moins de 15 ans sans accord parental confirmé (**C23**) ;
  - 409 si le compte n'est pas encore actif, ou si l'apprenant est déjà membre.
- L'enseignant ne voit que le nom et le prénom ; l'adresse n'est jamais renvoyée.
  L'adresse permet de savoir si un apprenant est inscrit : c'est accepté pour un
  enseignant au compte actif, et une invitation par code pourra remplacer ce mode.

**Données visibles par l'enseignant (proposition)**
- Pour chaque apprenant du groupe : nombre de quiz terminés, pourcentage global,
  pourcentage par notion, et état de chaque affectation.
- Pas de réponses détaillées ni de dates de connexion.
- Ces données sont **masquées** (`donnees_visibles: false`) tant que le compte n'est pas
  actif, que le consentement RGPD est retiré ou que l'accord parental manque.

**Affectations** (table `affectation`)
- Seuls un quiz ou un exercice **publiés** s'affectent ; un autre type répond 422, une
  ressource non publiée 404. Une ressource n'est affectée qu'une fois au même groupe.
- L'échéance est **facultative** (H11) et doit être dans le futur.
- **Sans destinataire, rien n'est affecté** : un groupe vide répond 409.
- État pour chaque apprenant :
  - `FAIT` : quiz terminé après l'affectation ;
  - `A_FAIRE` ;
  - `EN_RETARD` : échéance dépassée sans tentative terminée ;
  - `NON_SUIVI` : exercice, dont aucune tentative n'est enregistrée à ce jour.

**Progression (C22)** : requêtes SQL (`app/services/groupes.py`), identiques pour
l'apprenant (`GET /progression`) et pour l'enseignant (`GET /groupes/{id}/suivi`).
- Pour chaque quiz, seule la **dernière tentative terminée** compte, en entraînement
  comme en évaluation (fonction de fenêtre `row_number`).
- Une notion vaut Σ score / Σ score maximal des quiz qui la couvrent, arrondi à l'unité
  (demi vers le haut). Le pourcentage global compte chaque quiz une fois.
- Pour le groupe, une notion vaut Σ des scores des apprenants / Σ des maximums,
  pondéré par les points et non par la moyenne des pourcentages. Le suivi indique
  aussi le nombre d'apprenants concernés.
- Une tentative en cours ne compte pas.

**Effacement RGPD (proposition, complète ADR-14)**
- **Apprenant** : il quitte ses groupes, et ses tentatives et réponses sont supprimées.
  Ce sont des données personnelles sans valeur de preuve. Les agrégats du groupe sont
  donc recalculés sans lui.
- **Enseignant** : ses groupes sont supprimés, avec leurs appartenances et affectations.
- L'export du droit d'accès inclut les groupes gérés, les appartenances et les tentatives.

## Alternatives écartées
- **Meilleure tentative plutôt que dernière** : elle masquerait une baisse de niveau.
- **Moyenne des pourcentages des apprenants** : un apprenant ayant passé un seul quiz
  de 1 point pèserait autant qu'un apprenant ayant passé dix quiz.
- **Progression stockée et mise à jour à chaque tentative** : elle risque de diverger
  des tentatives, alors qu'un calcul en SQL reste rapide aux volumes visés.
- **Garder les résultats anonymisés après effacement** : cela demanderait de prouver
  qu'aucun croisement ne permet de retrouver l'apprenant dans un petit groupe.

## Conséquences
- Les exercices n'ont pas encore de suivi : leur affectation est seulement indicative.
- Le suivi par le tuteur (H12) et par le parent (C19) réutilisera les mêmes requêtes.
- Reste à faire : invitation par code, parcours ordonnés (C27, C28), et archivage des
  groupes en fin d'année.
