# Sprint 10 — Quiz : corrections, reprise, modes entraînement et évaluation

Objectif (backlog S10) : l'apprenant reprend un quiz interrompu, choisit le mode
entraînement ou évaluation, et consulte une correction détaillée une fois le quiz
terminé. Pour le texte libre, il s'auto-évalue (C61).

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S10-01, T-S10-02 | Décisions provisoires (C61, H6), dictionnaire, contrat d'API | `docs/adr/ADR-19-corrections-reprise-modes.md`, annexe F du dictionnaire, ce fichier |
| T-S10-03 | Table `correction`, colonnes `tentative_quiz.mode` et `reponse_apprenant.auto_evaluation` (migration réversible) | `migrations/versions/0012_corrections_modes.py`, `app/models/quiz.py` |
| T-S10-04 | Correction détaillée, seulement après la fin | `GET /quiz/tentatives/{id}/correction` |
| T-S10-05 | Reprise d'une tentative en cours, réponses conservées, délai de 7 jours | `app/services/quiz.py`, `app/routers/quiz.py` |
| T-S10-06 | Modes ENTRAINEMENT et EVALUATION, enregistrés avec la tentative | idem |
| T-S10-07 | Auto-évaluation du texte libre | `POST /quiz/tentatives/{id}/auto-evaluation` |
| T-S10-08 | Corrections LaTeX du quiz de test (à valider par un mathématicien) | `scripts/ressources_depart.py` |
| T-S10-09 | Tests unitaires | `tests/test_quiz_modes_unitaires.py` |
| T-S10-10 | Parcours complet : interruption, reprise, correction | `tests/test_quiz_reprise.py` |

## Contrat d'API

**Conception** : une question accepte `correction_latex` (1 à 10 000 caractères, texte et
formules `$…$`) et affiche `correction_validee`. Le relecteur voit les corrections ;
valider le quiz les valide.

**Passation** (APPRENANT actif ; nouveautés du Sprint 10)

| Route | Effet | Erreurs |
|---|---|---|
| `POST /quiz/{id}/tentatives` | Corps facultatif `{"mode": "ENTRAINEMENT" \| "EVALUATION"}` (entraînement par défaut) | 409 si une tentative est en cours, avec l'en-tête `X-Tentative-En-Cours` |
| `GET /quiz/{id}/tentative-en-cours` | Reprend la tentative : question courante, `repondues`, `mode`, `date_debut` | 404 s'il n'y en a pas (ou si elle a expiré) |
| `GET /quiz/tentatives?statut=` | Mes tentatives, les plus récentes d'abord (mode, statut, score) | |
| `POST /quiz/tentatives/{id}/reponses` | En entraînement, `retour` : `ordre`, `est_correcte`, `bonne_reponse`, `explication` ; en évaluation, `retour` est null | comme au Sprint 9 |
| `GET /quiz/tentatives/{id}/correction` | Par question : `votre_reponse`, `bonne_reponse`, `explication`, `correction_latex`, `correction_validee`, points, `auto_evaluation`, `peut_s_auto_evaluer` ; `auto_evaluation_comptee` | 409 avant la fin, 403 (tentative d'un autre) |
| `POST /quiz/tentatives/{id}/auto-evaluation` | `{"id_question", "juste"}` : une fois par réponse à texte libre ; compte dans le score en entraînement seulement ; renvoie la correction | 409 (avant la fin, déjà jugée), 422 (pas une réponse à texte libre) |

`TentativeEtat` et `Resultat` indiquent aussi `mode` (et `date_debut`).

## Démonstration

```bash
alembic upgrade head
python scripts/ressources_depart.py   # ajoute les corrections du quiz de test
uvicorn app.main:app --reload
```

1. Un apprenant démarre « Fractions : premiers pas » en évaluation, répond à deux
   questions et ferme son navigateur.
2. Il se reconnecte : `POST /quiz/{id}/tentatives` répond **409** avec
   `X-Tentative-En-Cours` ; `GET /quiz/{id}/tentative-en-cours` le ramène à la 3e
   question.
3. Avant la fin, `GET …/correction` répond **409**. Après la dernière réponse, la
   correction détaillée s'affiche, avec les formules LaTeX.
4. Il s'auto-évalue sur le texte libre : en évaluation, le score ne change pas. Il
   recommence en entraînement : chaque réponse donne un retour immédiat, et
   l'auto-évaluation ajoute le point.

## Hypothèses à valider (atelier T-S10-01)

- C61 : auto-évaluation, comptée en entraînement seulement ; correction par l'enseignant
  plus tard.
- H6 : reprise pendant 7 jours (`QUIZ_REPRISE_JOURS`), puis tentative terminée d'office.
- Valider le quiz à la relecture valide ses corrections.
- Corrections du quiz de test : à relire par un mathématicien de l'équipe (T-S10-08).

## Tests

`tests/test_quiz_modes_unitaires.py` (affichage des nombres et des bonnes réponses, délai
de reprise, saisies), `tests/test_quiz_reprise.py` (évaluation interrompue puis reprise
et corrigée, entraînement avec retour et auto-évaluation comptée, expiration,
validation des corrections à la relecture, corrections du quiz de test) ;
`tests/test_schema.py` (38 tables, 246 colonnes, tête `0012_corrections_modes`).
