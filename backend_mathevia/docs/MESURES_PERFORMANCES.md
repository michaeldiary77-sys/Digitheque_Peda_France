# Mesures des temps de réponse — Sprint 16 (T-S16-08)

## Méthode
- Script : `python -m scripts.mesure_temps --url <serveur> --repetitions 100`.
- Le script envoie des requêtes séquentielles, sans concurrence, et mesure le temps vu par
  le client.
- Centiles par la méthode du rang le plus proche. Une requête d'échauffement précède les
  mesures.
- La connexion n'est mesurée que 5 fois, pour ne pas déclencher le verrou de compte.
- La limitation des requêtes doit être relâchée (`LIMITATION_REQUETES=non`) sur le
  serveur mesuré.
- Seuils provisoires (p95), à valider en atelier T-S16-01 :

| Catégorie | Seuil p95 | Raison |
|---|---|---|
| lecture | 300 ms | Navigation fluide |
| recherche | 500 ms | Recherche plein texte PostgreSQL |
| connexion | 1 000 ms | Argon2id est volontairement coûteux |

## Mesure du 12/12/2026 — poste de développement

Environnement :
- Uvicorn 0.54 en un seul processus ;
- Python 3.14.4, FastAPI 0.163 ;
- PostgreSQL 18 local ;
- 4 cœurs, 14 Go de mémoire ;
- base `autoped_dev` : 9 ressources de départ, 1 compte de mesure (enseignant actif).

| Route | Catégorie | n | p50 (ms) | p95 (ms) | max (ms) | Seuil p95 | Erreurs | Verdict |
|---|---|---|---|---|---|---|---|---|
| `/sante` | lecture | 100 | 2.2 | 9.1 | 13.0 | 300 | 0 | conforme |
| `/referentiel` | lecture | 100 | 14.7 | 35.4 | 212.3 | 300 | 0 | conforme |
| `/offres` | lecture | 100 | 8.2 | 24.6 | 265.4 | 300 | 0 | conforme |
| `/ressources` | lecture | 100 | 12.1 | 48.3 | 75.9 | 300 | 0 | conforme |
| `/ressources?q=fraction` | recherche | 100 | 10.4 | 25.5 | 40.8 | 500 | 0 | conforme |
| `/auth/connexion` | connexion | 5 | 54.5 | 66.0 | 66.0 | 1000 | 0 | conforme |
| `/profil` | lecture | 100 | 7.8 | 25.8 | 46.4 | 300 | 0 | conforme |
| `/souscriptions` | lecture | 100 | 9.2 | 29.3 | 40.9 | 300 | 0 | conforme |
| `/factures` | lecture | 100 | 13.6 | 27.1 | 53.3 | 300 | 0 | conforme |

**Comparaison aux seuils.**
- Toutes les routes mesurées respectent leur seuil, avec une marge d'au moins un facteur 6
  sur p95.
- `/referentiel` et `/offres` ont chacun un pic isolé au-dessus de 200 ms, qui ne pèse pas
  sur p95. Il n'est pas expliqué à ce stade. Hypothèses : première exécution d'une requête
  côté PostgreSQL, ou charge du poste. À surveiller lors de la mesure sur l'environnement de
  recette.

## Limites et suite
- **Volumétrie** : 9 ressources seulement. La recherche plein texte et le catalogue sont à
  remesurer sur un jeu proche de la cible (à fixer en atelier, par exemple 5 000
  ressources et 10 000 comptes).
- **Charge** : mesure séquentielle. Un test de charge (plusieurs clients simultanés, par
  exemple avec `locust`) reste à faire sur l'environnement de recette, avec le nombre de
  processus prévu en production.
- **Environnement** : à refaire sur l'hébergement retenu. C'est cette mesure qui sera
  reportée au PV de recette.
- En CI, `tests/test_performances.py` vérifie seulement que le script fonctionne et que
  chaque route répond sans erreur.
