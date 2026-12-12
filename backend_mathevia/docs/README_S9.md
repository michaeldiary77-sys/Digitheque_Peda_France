# Sprint 9 — Quiz : création, tentatives, correction automatique

Objectif (backlog S9, US-S9-01 à US-S9-04) : le concepteur crée des quiz (QCM, numérique,
texte libre) qui suivent le cycle C31. L'apprenant les passe question par question et
obtient un score, calculé automatiquement pour le QCM et le numérique.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S9-01, T-S9-02 | Décisions provisoires (H13, barème, tolérance), contrat d'API | `docs/adr/ADR-18-quiz-correction-automatique.md`, ce fichier |
| T-S9-03 | Tables `question`, `tentative_quiz`, `reponse_apprenant` | `migrations/versions/0011_quiz_tentatives.py`, `app/models/quiz.py` |
| T-S9-04 | Création du quiz et des questions (rôle CONCEPTEUR) | `app/routers/conception_quiz.py`, `app/services/quiz.py` |
| T-S9-05 | Correction QCM et numérique avec tolérance, score | `app/services/correction.py` |
| T-S9-06 | Démarrer, répondre, terminer, avec contrôle d'accès | `app/routers/quiz.py` |
| T-S9-07 | Quiz de test de 5 questions | `scripts/ressources_depart.py` (« Fractions : premiers pas ») |
| T-S9-08 | Tests unitaires : tolérance, score, ordre | `tests/test_correction.py` |
| T-S9-09 | Tentatives complètes, score exact | `tests/test_quiz.py` |

## Contrat d'API

**Conception** (CONCEPTEUR actif, auteur du quiz ; 403 sinon)

| Route | Effet |
|---|---|
| `POST /conception/quiz` | Quiz BROUILLON : `titre`, `resume`, `niveau`, `notions` (≥ 1), `acces`, `licence`, `source`, `duree_minutes` |
| `GET /conception/quiz/{id}` | Quiz, questions avec leurs réponses, `points_total`, relectures |
| `POST /conception/quiz/{id}/questions` | Ajoute une question à la fin |
| `PUT /conception/quiz/{id}/questions/{id_question}` | Modifie une question |
| `DELETE /conception/quiz/{id}/questions/{id_question}` | Supprime ; les suivantes remontent |
| `PUT /conception/quiz/{id}/ordre` | `{"questions": [id, …]}`, chaque question une fois |
| `POST /conception/quiz/{id}/verification` | Au moins une question → COMPILE (tient lieu de compilation) |
| `POST /conception/quiz/{id}/soumission` | COMPILE → EN_ATTENTE_RELECTURE ; relecture et publication du Sprint 8 |

Une question : `type_question`, `enonce`, `points` (1 par défaut), `explication`, et
selon le type :
- `QCM` : `options` (2 à 10) et `bonnes_reponses` (numéros à partir de 1) ;
- `NUMERIQUE` : `valeur_attendue` et `tolerance` (0 par défaut) ;
- `TEXTE_LIBRE` : `reponse_modele`.

Une question incohérente répond 422, et toute modification ramène le quiz à BROUILLON.

**Passation** (APPRENANT actif ; quiz publié et accessible : 401, 403 avec `X-Code-Acces`, 404)

| Route | Effet | Erreurs |
|---|---|---|
| `GET /quiz` | Quiz publiés ayant des questions, avec `accessible` et `mention` | |
| `POST /quiz/{id}/tentatives` | Démarre la tentative et renvoie la 1re question | 409 si une tentative est déjà en cours ou si le quiz n'a pas de questions |
| `GET /quiz/tentatives/{id}` | Question courante, `repondues`, `total` | 403 (tentative d'un autre) |
| `POST /quiz/tentatives/{id}/reponses` | `id_question` et une forme de réponse : `choix` (QCM), `valeur` (numérique, « 3,5 », « 3/4 ») ou `texte` ; renvoie la question suivante, et la dernière réponse termine la tentative | 409 (hors ordre, tentative terminée), 422 (forme, saisie illisible) |
| `POST /quiz/tentatives/{id}/terminer` | Termine : les questions sans réponse valent 0 | 409 |
| `GET /quiz/tentatives/{id}/resultat` | `score`, `score_max`, `a_corriger`, juste ou faux par question | 409 avant la fin |

La bonne réponse n'est jamais renvoyée pendant la tentative ; la correction détaillée
arrive au Sprint 10.

## Démonstration

```bash
alembic upgrade head
python scripts/ressources_depart.py   # ajoute les 5 questions du quiz de test
uvicorn app.main:app --reload
```

1. Un apprenant actif : `GET /quiz` liste « Fractions : premiers pas » (5 questions).
2. `POST /quiz/{id}/tentatives`, puis les réponses `choix [2]`, `valeur "0,67"`,
   `choix [1, 2]`, `valeur "12"` et un texte : score **3 / 6**, une question à corriger.
3. Répondre à une autre question que celle affichée : **409**. Saisir « un quart » :
   **422**, et la question reste à répondre.
4. Le concepteur crée un quiz, ajoute trois questions, les réordonne, le vérifie et le
   soumet ; le relecteur voit les questions et leurs réponses ; l'administrateur publie.

## Hypothèses à valider (atelier T-S9-01)

- H13 : le concepteur crée les quiz ; les enseignants pourront en assigner plus tard.
- Barème : points par question, aucun point partiel au QCM.
- Tolérance absolue par question, bornes incluses.
- Réponses du quiz de test : à faire relire par un mathématicien de l'équipe (T-S9-07).

## Tests

`tests/test_correction.py` (lecture des nombres, tolérance aux bornes, QCM, score,
saisie des questions), `tests/test_quiz.py` (rôles, ordre et réordonnancement, cycle
jusqu'à la publication, tentatives complètes avec score exact, accès, quiz de test) ;
`tests/test_schema.py` (37 tables, 237 colonnes, tête `0011_quiz_tentatives`).
