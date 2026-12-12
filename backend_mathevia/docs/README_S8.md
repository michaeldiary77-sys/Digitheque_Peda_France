# Sprint 8 — Relecture, droits d'auteur et publication

Objectif (backlog S8, US-S8-01 à US-S8-04) : une ressource suit le cycle C31, du brouillon
à la publication. Elle est soumise après une compilation sans erreur, relue (un refus est
toujours motivé), ses droits d'auteur sont vérifiés, puis elle est publiée au catalogue.

## Ce qui est livré

| Tâche | Élément | Fichier |
|---|---|---|
| T-S8-01, T-S8-02 | Décisions provisoires, contrat d'API | `docs/adr/ADR-17-relecture-droits-publication.md`, ce fichier |
| T-S8-03 | Tables `relecture`, `droits_auteur`, `ressource.indexable`, ENUM C31 | `migrations/versions/0010_relecture_publication.py`, `app/models/relecture.py` |
| T-S8-04 | Machine à états de la ressource | `app/services/cycle_ressource.py` |
| T-S8-05 | Soumission (statut COMPILE exigé) et e-mail aux relecteurs | `POST /conception/ressources/{id}/soumission` |
| T-S8-06 | Valider, ou refuser avec un motif | `app/routers/relecture.py` |
| T-S8-07 | Droits d'auteur (Administrateur), tracés au journal | `app/routers/contenus.py` |
| T-S8-08 | Publication : VALIDE et droits renseignés, marqueur indexable | `POST /admin/ressources/{id}/publication` |
| T-S8-09 | Tests unitaires : 42 couples (statut, événement) | `tests/test_cycle_ressource.py` |
| T-S8-10 | Test du cycle complet jusqu'au catalogue | `tests/test_relecture.py` |

Également livré : `PUT /profil/relecteur`, et les droits d'auteur des 9 ressources de
départ (`scripts/ressources_depart.py` les ajoute aussi à une base déjà chargée).

## Cycle de la ressource (C31)

```
BROUILLON ──compilation réussie──▶ COMPILE ──soumission──▶ EN_ATTENTE_RELECTURE
    ▲   nouvelle version, alignement   │                    │ validation   │ refus motivé
    └──────────────────────────────────┘                    ▼              ▼
                                                          VALIDE         REFUSE ──▶ BROUILLON
                                                            │ publication     (nouvelle version)
                                                            ▼
                                                          PUBLIE
```

Toute autre transition répond **409**. Seule la compilation réussie de la **dernière**
version fait passer en `COMPILE`.

## Contrat d'API

| Route | Accès | Effet | Erreurs |
|---|---|---|---|
| `PUT /profil/relecteur` | RELECTEUR | `qualification`, `domaines_relecture`, `niveaux_relus`, `annees_experience`, `disponibilite_heures_semaine`, `declaration_conflit_interets` et `engagement_charte` (obligatoires) ; le compte devient ACTIF | 403, 422 |
| `POST /conception/ressources/{id}/soumission` | CONCEPTEUR auteur | COMPILE → EN_ATTENTE_RELECTURE ; e-mail aux relecteurs du niveau | 409 si pas compilée |
| `GET /relecture/ressources` | RELECTEUR actif | Ressources en attente (sauf les siennes), `dans_mes_niveaux` | 403 |
| `GET /relecture/ressources/{id}` | RELECTEUR actif | Source de la version soumise, `url_pdf`, relectures précédentes | 404 |
| `GET /relecture/ressources/{id}/pdf` | RELECTEUR actif | PDF de la version soumise | 404 |
| `POST /relecture/ressources/{id}/decision` | RELECTEUR actif | `{"decision": "VALIDE"}` ou `{"decision": "REFUSE", "motif": "…"}` ; e-mail au concepteur | 403 (propre ressource), 404, 422 (motif < 10 caractères) |
| `GET /admin/ressources?statut=VALIDE` | Admin `CONTENUS_INDEXATION` | Ressources d'un statut, avec leurs droits | 403 |
| `PUT /admin/ressources/{id}/droits-auteur` | idem | `nature`, `titulaire`, `licence`, `justificatif` ; tracé au journal | 404, 422 |
| `POST /admin/ressources/{id}/publication` | idem | VALIDE → PUBLIE, `indexable` si publique ; tracé, e-mail au concepteur | 409 (pas VALIDE, droits absents) |

`GET /conception/ressources/{id}` renvoie aussi `relectures` (décision, motif, version),
et la compilation renvoie `statut_ressource`. `GET /ressources/{id}` renvoie
`indexable`, et une ressource non indexable porte l'en-tête `X-Robots-Tag: noindex`.

Journal d'audit, type `CONTENU` : `RELECTURE_VALIDEE`, `RELECTURE_REFUSEE` (avec le motif),
`DROITS_AUTEUR_RENSEIGNES`, `PUBLICATION`. Le compte concerné est le concepteur, et
l'auteur de l'événement est le relecteur ou l'administrateur.

## Démonstration

```bash
alembic upgrade head
python scripts/ressources_depart.py       # ajoute les droits des ressources de départ
LATEX_COMPILATEUR=local uvicorn app.main:app --reload
```

1. Un administrateur attribue les rôles CONCEPTEUR et RELECTEUR ; chacun complète son
   profil.
2. Le concepteur crée une fiche méthode publique (niveau `6E`). `POST …/soumission`
   répond **409**, car la fiche n'est pas compilée.
3. Il la compile (statut `COMPILE`) puis la soumet. Le relecteur reçoit un e-mail (affiché
   dans la console en développement).
4. Le relecteur ouvre `GET /relecture/ressources/{id}` et le PDF. Un refus sans motif
   répond **422** ; avec un motif, la ressource passe à `REFUSE` et le concepteur reçoit
   le motif.
5. Le concepteur enregistre une version corrigée, la compile et la soumet ; le relecteur
   la valide.
6. L'administrateur tente de publier : **409**, droits manquants. Il renseigne les droits
   (`PUT …/droits-auteur`), puis publie.
7. `GET /ressources?q=…` sans connexion : la fiche est au catalogue, `indexable: true`.
   `GET /admin/journal?type_evenement=CONTENU` montre les quatre étapes.

## Hypothèses à valider (atelier T-S8-01)

- Statut du Relecteur : pool partagé de relecteurs actifs, notification par niveau,
  aucune affectation nominative.
- Relecture des quiz (H13) : même cycle, au Sprint 9.
- Motif de refus : au moins 10 caractères.
- Indexable = publique ; `PUBLIE` est final (retrait à décider).

## Tests

`tests/test_cycle_ressource.py` (table complète, 42 couples), `tests/test_relecture.py`
(cycle complet jusqu'au catalogue, notification par niveau, accès, conflit d'intérêts,
contraintes de la base, ressources de départ) ; `tests/test_schema.py` (34 tables,
208 colonnes, tête `0010_relecture_publication`) ; `tests/test_rgpd_audit.py`
(10 types d'événement).
