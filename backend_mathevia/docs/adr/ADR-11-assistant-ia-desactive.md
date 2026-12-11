# ADR-11 — Assistant IA : routes prêtes, IA désactivée par défaut

- **Statut** : Proposé (11/12/2026), à valider par l'équipe
- **Source** : plan de sprints, section B8 « Préparer l'arrivée de l'IA plus tard » ;
  diagramme de classes 2 (QuestionIA, ReponseIA, CitationSource, EvaluationReponseIA, QuotaIA) ;
  frontend `features/assistant-ia`

## Contexte
Le plan de sprints du backend est « sans IA » : l'assistant, l'indexation RAG, le quota IA
et le signalement sont hors plan. Le frontend affiche pourtant déjà un écran d'assistant.
Le backend doit pouvoir répondre à cet écran sans engager le choix du modèle d'IA, qui reste
une décision ouverte (service externe via API ou modèle hébergé, base de recherche, budget).

## Décision
- Un service `app/services/ia.py` définit l'interface `FournisseurIA.repondre(question, niveau)`.
  Le reste du backend ne dépend que de cette interface.
- Fournisseurs disponibles, choisis par la variable `IA_FOURNISSEUR` :
  - `aucun` (défaut) : l'assistant est désactivé ; toute question reçoit **503** avec
    `{"code": "IA_DESACTIVEE"}` ;
  - `simule` : réponses fictives pour le développement et les démonstrations ; **refusé en
    production** (`ENVIRONNEMENT=production` force `aucun`).
- Routes : `GET /assistant/statut` (état, quota provisoire, motifs de signalement) et
  `POST /assistant/questions`.
- Règle C15/C16 portée par le service : une réponse `REPONDUE` cite au moins une source,
  sinon le statut est `INFORMATION_ABSENTE`.
- Aucune table n'est créée maintenant : les tables de la zone 2 dépendent des ressources (S6)
  et des tentatives de quiz (S10).

## Conséquences
- Intégrer l'IA = ajouter une classe qui implémente `repondre` et l'enregistrer dans
  `FOURNISSEURS`. Les routes, les schémas et les tests restent valables.
- Restent à faire avec les sprints IA : authentification et contrôle d'accès (après S3),
  refus pendant une évaluation (C60, C62), quota par offre (C18, S13), enregistrement des
  questions et signalements (C13), indexation des ressources « indexables » (S8).
- Les noms de routes et de champs devront être alignés avec le frontend (contrat d'API).
