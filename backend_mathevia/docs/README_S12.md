# Sprint 12 — Parcours, lien parent-enfant, tuteur

Objectif (backlog S12) :
- l'enseignant construit des parcours ordonnés et les affecte à ses groupes ;
- le parent ne voit la progression de son enfant qu'avec un lien vérifié ;
- le tuteur accepté suit l'apprenant au strict nécessaire et l'oriente.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S12-01, T-S12-02 | Décisions provisoires (H12, preuve du lien), dictionnaire, contrat d'API | `docs/adr/ADR-21-parcours-liens-tuteur.md`, annexe H du dictionnaire, ce fichier |
| T-S12-03 | Tables `parcours`, `element_parcours`, `orientation` ; vérification de `lien_parent_enfant` et `rattachement_tuteur_apprenant` ; `affectation.id_parcours` (migration réversible) | `migrations/versions/0014_parcours_liens_orientation.py`, `app/models/parcours.py` |
| T-S12-04 | Routes des parcours ordonnés | `app/routers/parcours.py`, `app/services/parcours.py` |
| T-S12-05 | Établir et vérifier le lien parent-enfant ; profil Parent du Sprint 2 complété | `app/services/liens.py`, `app/routers/famille.py`, `app/routers/profil.py` |
| T-S12-06 | Progression d'un enfant pour le parent (403 sans lien) | `GET /parent/enfants/{id}/progression` |
| T-S12-07 | Rattachement du tuteur, suivi minimal et orientation | `app/routers/tuteur.py` |
| T-S12-08 | Tests unitaires des parcours | `tests/test_parcours_unitaires.py` |
| T-S12-09 | Tests d'accès parent, tuteur, enseignant | `tests/test_famille_tuteur.py`, `tests/test_parcours.py` |

## Contrat d'API

**Parcours** (ENSEIGNANT_FORMATEUR actif, ses parcours seulement)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /parcours` | `{"titre", "description"?, "ressources": [id, …]}` dans l'ordre | 409 (titre déjà pris), 422 (non publiée, doublon, plus de 50) |
| `GET /parcours` | Mes parcours (`nombre_etapes`) | |
| `GET /parcours/{id}` | Étapes ordonnées. Apprenant : `statut` par étape et `etape_courante`, si le parcours est affecté à l'un de ses groupes | 403, 404 |
| `PUT /parcours/{id}` | Titre et description | 409 |
| `PUT /parcours/{id}/etapes` | `{"ressources": […]}` remplace la suite | 422 |
| `DELETE /parcours/{id}` | Supprime le parcours et ses affectations | |
| `POST /groupes/{id}/affectations` | `{"id_parcours"}` à la place de `id_ressource` | 404 (pas à vous), 409 (vide, déjà affecté), 422 (les deux) |

**Parent** (PARENT actif)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /parent/enfants` | Enfants déclarés : `statut` (`EN_ATTENTE`, `VERIFIE`), `moyen_verification` | |
| `POST /parent/enfants` | `{"email", "lien_parente", "attestation_autorite_parentale": true}` | 404, 409, 422 |
| `GET /parent/enfants/{id}/progression` | `quiz_termines`, `pourcentage`, `notions`, `affectations` | **403 sans lien vérifié** |
| `GET /parent/enfants/{id}/tuteurs` | Tuteurs qui demandent à suivre l'enfant | 403 |
| `POST /parent/tuteurs/{id}/acceptation`, `/refus` | Décision pour l'enfant de moins de 15 ans | 403 |

**Apprenant** (APPRENANT actif)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /liens` | `parents` et `tuteurs` qui me suivent, avec leur statut | |
| `POST /liens/parents/{id}/confirmation` | Vérifie le lien (15 ans ou plus) | 403 (moins de 15 ans), 409 |
| `POST /liens/parents/{id}/refus` | Supprime le lien | 404 |
| `POST /liens/tuteurs/{id}/acceptation`, `/refus` | Accepter ou refuser un tuteur (15 ans ou plus) | 403, 404, 409 |
| `GET /orientations`, `POST /orientations/{id}/lecture` | Conseils reçus, marqués lus | 404 |

**Tuteur** (TUTEUR actif)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /tuteur/apprenants` | Apprenants déclarés et statut du rattachement | |
| `GET /tuteur/apprenants/{id}/suivi` | `notions` : `code`, `notion`, `pourcentage` seulement | **403 sans acceptation** ou données non partagées |
| `POST /tuteur/apprenants/{id}/orientations` | `{"message", "id_ressource"?}` (ressource publiée) | 403, 404, 422 |
| `GET /tuteur/apprenants/{id}/orientations` | Mes orientations pour cet apprenant | 403 |

## Démonstration

```bash
alembic upgrade head
uvicorn app.main:app --reload
```

1. Un élève de 13 ans s'inscrit et donne l'adresse de sa mère, qui confirme l'accord
   par le lien reçu (Sprint 4).
2. La mère crée son compte Parent et déclare l'enfant : le lien est **vérifié d'office**
   (`ACCORD_PARENTAL`), et elle voit sa progression.
3. Un autre adulte déclare le même enfant : son lien reste `EN_ATTENTE`, l'enfant ne
   peut pas le confirmer, et la progression répond **403**.
4. Un tuteur se rattache à l'élève : l'élève ne peut pas l'accepter, c'est sa mère qui
   l'accepte. Le tuteur voit alors les pourcentages par notion et envoie une
   orientation, que l'élève lit.
5. L'enseignant construit un parcours (quiz → exercice → quiz) et l'affecte à son
   groupe. L'élève voit l'étape courante avancer à mesure qu'il termine les quiz.

## Hypothèses à valider (atelier T-S12-01)

- Preuve du lien : accord parental depuis l'adresse du parent, ou confirmation par
  l'enfant de 15 ans ou plus.
- H12 : le tuteur voit les pourcentages par notion, et son acceptation revient au
  parent avant 15 ans.
- Parcours sans verrouillage des étapes ; un exercice n'est pas suivi.

## Tests

- `tests/test_parcours_unitaires.py` : états des étapes, liste sans doublon, saisies.
- `tests/test_parcours.py` : construction, ordre unique en base, droits, affectation,
  avancement.
- `tests/test_famille_tuteur.py` :
  - lien non vérifié → 403, puis confirmation ;
  - accord parental et mineur ;
  - tuteur accepté par l'apprenant ou par le parent, strict nécessaire, orientations ;
  - accès croisés interdits, effacement RGPD.
- `tests/test_schema.py` : 44 tables, 283 colonnes, tête `0014_parcours_liens_orientation`.
