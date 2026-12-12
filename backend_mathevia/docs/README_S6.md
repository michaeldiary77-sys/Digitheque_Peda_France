# Sprint 6 — Référentiel, catalogue et consultation

Objectif (backlog S6, US-S6-01 à US-S6-04) : un référentiel pédagogique et un catalogue de
ressources consultable, avec une première vérification des droits d'accès (public ou
connexion requise).

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S6-01, T-S6-02 | Décisions provisoires, contrat d'API | `docs/adr/ADR-15-referentiel-ressources-acces.md`, ce fichier |
| T-S6-03, T-S6-04 | Référentiel : 5 cycles, 13 niveaux, 1 discipline, 39 notions, 7 types de raisonnement | `migrations/versions/0008_referentiel_ressources.py`, `app/models/referentiel.py` |
| T-S6-05 | `profil_apprenant.niveau` → `niveau.code` (clé étrangère, aucune reprise de données) | migration `0008` |
| T-S6-06 | Tables `ressource`, `ressource_notion`, `livre`, `fiche_methode`, `quiz`, `exercice` | `app/models/ressource.py` |
| T-S6-07 | Service de vérification des droits d'accès | `app/services/acces.py` |
| T-S6-08 | `GET /ressources` : filtres, plein texte, mention | `app/routers/ressources.py`, `app/services/catalogue.py` |
| T-S6-09 | `GET /ressources/{id}` | `app/routers/ressources.py` |
| T-S6-10 | 9 ressources de départ originales (CC BY-SA 4.0) | `scripts/ressources_depart.py` |
| T-S6-11 | Tests unitaires de la décision d'accès | `tests/test_acces_unitaires.py` |
| T-S6-12 | Tests d'intégration | `tests/test_catalogue.py` |

## Contrat d'API

| Route | Accès | Réponse |
|---|---|---|
| `GET /referentiel` | public | `source`, `cycles[].niveaux[]`, `disciplines`, `notions` (code, libellé, thème, cycle), `types_raisonnement` |
| `GET /ressources` | public, session facultative | `total`, `ressources[]`, `message` (si aucun résultat) |
| `GET /ressources/{id}` | selon `acces` | résumé + `licence`, `source`, `detail` propre au type |

Paramètres de `GET /ressources` : `q` (plein texte), `type_ressource`, `niveau` (`CP` …
`POST_BAC`), `cycle` (`CYCLE_2` … `SUPERIEUR`), `notion` (code), `discipline`, `mention`
(`GRATUIT` ou `ABONNES`), `limite` (1–100, 20 par défaut), `decalage`. Classement : pertinence
si `q`, sinon date de publication décroissante.

Chaque ressource du catalogue porte `acces`, `mention` (`GRATUIT` ou `ABONNES`) et
`accessible` pour l'utilisateur courant.

## Droits d'accès

| `acces` | Visiteur | Connecté, compte non actif | Connecté, compte actif |
|---|---|---|---|
| `PUBLIC` | 200 | 200 | 200 |
| `CONNECTE` | 401 `CONNEXION_REQUISE` | 403 `COMPTE_NON_ACTIF` | 200 |
| `ABONNE` | 401 `CONNEXION_REQUISE` | 403 `COMPTE_NON_ACTIF` | 403 `ABONNEMENT_REQUIS` |

Le code figure dans l'en-tête `X-Code-Acces` et le message dans `detail`. Un visiteur ne voit
que les ressources `PUBLIC` au catalogue. Une ressource non publiée répond 404.

## Démonstration

```bash
alembic upgrade head
python scripts/ressources_depart.py        # 9 ressources, idempotent
uvicorn app.main:app --reload
```

1. `GET /referentiel` : cycles, niveaux et notions, avec la source.
2. Sans connexion, `GET /ressources` : 6 ressources publiques ; `?q=Pythagore` ; `?q=xylophone`
   donne une liste vide et un message.
3. Sans connexion, `GET /ressources/{id}` d'une ressource `CONNECTE` : **401**.
4. Connecté avec un compte actif : le catalogue montre aussi le quiz « Fractions » (gratuit)
   et le livre de Terminale (abonnés, `accessible: false`, **403** en consultation).

## Hypothèses à valider (atelier T-S6-01)

- Liste des notions : provisoire, à vérifier par l'équipe pédagogique avec les programmes.
- Statuts de ressource : proposition, confirmée au Sprint 8.
- `CONNECTE` exige un compte actif : l'élève qui attend l'accord parental ne consulte que le
  public.
- Une ressource a un seul niveau principal.

## Tests

`tests/test_acces_unitaires.py`, `tests/test_catalogue.py` ; `tests/test_schema.py`
(30 tables, 176 colonnes, tête `0008_referentiel_ressources`).
`tests/test_utilisateur.py::test_11` lit désormais la ligne qu'il a insérée (il dépendait de
l'ordre des tests).
