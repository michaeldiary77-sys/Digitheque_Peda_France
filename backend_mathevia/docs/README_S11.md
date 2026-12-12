# Sprint 11 — Progression, groupes et affectations

Objectif (backlog S11) : l'enseignant crée ses groupes, y ajoute des apprenants (jamais
un mineur sans accord parental, C23), leur affecte un quiz ou un exercice, et suit la
classe par apprenant et par notion. L'apprenant voit sa progression et le travail donné.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S11-01, T-S11-02 | Décisions provisoires (données visibles, effacement), dictionnaire, contrat d'API | `docs/adr/ADR-20-groupes-affectations-progression.md`, annexe G du dictionnaire, ce fichier |
| T-S11-03 | Tables `groupe`, `appartenance_groupe`, `affectation` (migration réversible) | `migrations/versions/0013_groupes_affectations.py`, `app/models/groupe.py` |
| T-S11-04 | Progression par requêtes SQL (C22) | `app/services/groupes.py` |
| T-S11-05 | Routes des groupes, refus d'un mineur sans accord (C23) | `app/routers/groupes.py` |
| T-S11-06 | Affectation d'un quiz ou d'un exercice, échéance facultative | idem |
| T-S11-07 | Suivi de la classe par apprenant et par notion | `GET /groupes/{id}/suivi` |
| T-S11-08 | Tests unitaires des agrégats | `tests/test_progression_unitaires.py` |
| T-S11-09 | Tests d'intégration : droits, mineur, affectation | `tests/test_groupes.py` |

Effacement RGPD : `app/services/droits.py` retire l'apprenant de ses groupes et supprime
ses tentatives. Pour un enseignant, il supprime ses groupes. L'export inclut ces données.

## Contrat d'API

**Enseignant** (ENSEIGNANT_FORMATEUR actif ; 401, 403 pour le groupe d'un autre)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /groupes` | `{"nom", "niveau"?}` | 409 (nom déjà pris), 422 |
| `GET /groupes` | Mes groupes : nombre d'apprenants et d'affectations | |
| `GET /groupes/{id}` | Apprenants (nom, prénom, date d'ajout) et affectations (`faits`, `destinataires`) | 404 |
| `DELETE /groupes/{id}` | Supprime le groupe et ses affectations | |
| `POST /groupes/{id}/apprenants` | `{"email"}` | 404 (aucun apprenant), **403 + `X-Code-Acces: CONSENTEMENT_PARENTAL_REQUIS`** (moins de 15 ans sans accord), 409 (compte non actif, déjà membre) |
| `DELETE /groupes/{id}/apprenants/{id_apprenant}` | Retire l'apprenant | 404 |
| `POST /groupes/{id}/affectations` | `{"id_ressource", "date_echeance"?, "consigne"?}` : quiz ou exercice publié | 409 (groupe vide : non assigné, déjà affectée), 404 (non publiée), 422 (autre type, échéance passée) |
| `DELETE /groupes/{id}/affectations/{id_affectation}` | Retire l'affectation | 404 |
| `GET /groupes/{id}/suivi` | Par apprenant : `donnees_visibles`, `quiz_termines`, `pourcentage`, `notions`, état des affectations ; par notion : agrégat du groupe et nombre d'apprenants | |

**Apprenant** (APPRENANT actif)

| Route | Effet |
|---|---|
| `GET /progression` | `[{code, notion, pourcentage, score, score_max, quiz}]`, la forme attendue par le frontend |
| `GET /affectations` | Travail donné : groupe, ressource, consigne, échéance, `statut` (`FAIT`, `A_FAIRE`, `EN_RETARD`, `NON_SUIVI`) |

Règle de calcul : dernière tentative terminée de chaque quiz ; Σ score / Σ maximum,
arrondi à l'unité (ADR-20).

## Démonstration

```bash
alembic upgrade head
python scripts/ressources_depart.py
uvicorn app.main:app --reload
```

1. Un enseignant complète son profil, puis crée « 6e B » (`POST /groupes`).
2. Il ajoute deux apprenants actifs. Un élève de 13 ans dont le parent n'a pas confirmé
   est refusé (**403**, `CONSENTEMENT_PARENTAL_REQUIS`) ; une fois l'accord confirmé, il
   entre dans le groupe.
3. Il affecte « Fractions : premiers pas » avec une échéance, et l'exercice de Pythagore
   sans échéance. Affecter à un groupe vide répond **409**.
4. Les apprenants voient `GET /affectations` (À faire), passent le quiz (Fait) et
   consultent `GET /progression`.
5. `GET /groupes/{id}/suivi` donne les pourcentages par apprenant et par notion. Ce
   sont les mêmes que ceux que voit l'apprenant (C22).

## Hypothèses à valider (atelier T-S11-01)

- Données visibles : résultats agrégés seulement, masqués sans compte actif ni
  consentement.
- Dernière tentative, entraînement et évaluation confondus.
- Effacement : tentatives supprimées, apprenant retiré des groupes.
- Ajout par adresse (invitation par code plus tard).

## Tests

- `tests/test_progression_unitaires.py` : arrondis, agrégat pondéré du groupe, états
  des affectations, saisies.
- `tests/test_groupes.py` : droits, mineur refusé puis accepté, affectations,
  progression et suivi calculés à la main, consentement retiré, effacement RGPD.
- `tests/test_schema.py` : 41 tables, 260 colonnes, tête `0013_groupes_affectations`.
